// SPDX-License-Identifier: GPL-3.0-or-later
#include "native_x11.hpp"
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <dlfcn.h>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <memory>
#include <vector>
namespace mhac_x11 {
namespace {
using DisplayPtr=std::unique_ptr<Display,decltype(&XCloseDisplay)>;
DisplayPtr open() {
    const char* display=std::getenv("DISPLAY");
    // The runner supplies an isolated local Xvfb; never address remote displays.
    return DisplayPtr(display && display[0]==':' ? XOpenDisplay(nullptr):nullptr, XCloseDisplay);
}
bool children(Display* d,Window w,std::vector<Window>& out) {
    Window root,parent,*ids=nullptr; unsigned count=0;
    if(!XQueryTree(d,w,&root,&parent,&ids,&count))return false;
    if(count>256){if(ids)XFree(ids);return false;}
    if(count)out.assign(ids,ids+count);
    if(ids)XFree(ids);
    return true;
}
bool walk(Display* d,Window w,int width,int height,int depth,unsigned& budget,std::vector<Target>& hits) {
    if(depth>12 || !budget)return false;
    --budget;
    XWindowAttributes a{};
    if(!XGetWindowAttributes(d,w,&a))return false;
    std::vector<Window> kids;
    if(!children(d,w,kids))return false;
    const auto before=hits.size();
    for(auto c:kids)if(!walk(d,c,width,height,depth+1,budget,hits))return false;
    // Prefer the deepest mapped exact-size InputOutput child, not the JUCE peer.
    if(depth>0 && before==hits.size() && a.c_class==InputOutput && a.map_state==IsViewable &&
       a.width==width && a.height==height) {
        Window child=0;int x=0,y=0;
        if(!XTranslateCoordinates(d,w,a.root,0,0,&x,&y,&child))return false;
        if(x<0||y<0||x+width>DisplayWidth(d,DefaultScreen(d))||y+height>DisplayHeight(d,DefaultScreen(d)))return false;
        hits.push_back({w,a.root,x,y,width,height});
    }
    return true;
}
bool stable(Display* d,const Target& t) {
    XWindowAttributes a{};Window child=0;int x=0,y=0;
    return t.window && XGetWindowAttributes(d,t.window,&a) && a.map_state==IsViewable &&
        a.root==t.root && a.width==t.width && a.height==t.height &&
        XTranslateCoordinates(d,t.window,t.root,0,0,&x,&y,&child) && x==t.x && y==t.y;
}
bool pointerInside(Display* d,const Target& t,int x,int y) {
    Window current=t.root;
    for(int i=0;i<16;++i) {
        Window root=0,child=0;int rx=0,ry=0,wx=0,wy=0;unsigned mask=0;
        if(!XQueryPointer(d,current,&root,&child,&rx,&ry,&wx,&wy,&mask)||
           rx!=t.x+x||ry!=t.y+y)return false;
        if(current==t.window)return true;
        if(!child||child==current)return false;
        current=child;
    }
    return false;
}
unsigned char channel(unsigned long p,unsigned long mask) {
    if(!mask)return 0;
    unsigned shift=0;while(!(mask&1)){mask>>=1;++shift;}
    return static_cast<unsigned char>(((p>>shift)&mask)*255/mask);
}
}
Target discover(unsigned long peer,int width,int height) {
    auto d=open();if(!d||!peer||width!=1040||height!=745)return {};
    unsigned budget=256;std::vector<Target> hits;
    if(!walk(d.get(),peer,width,height,0,budget,hits)||hits.size()!=1)return {};
    const auto t=hits.front();
    std::cerr<<"[mhac-native-input] peer="<<peer<<" child="<<t.window<<" root="<<t.root
             <<" geometry="<<t.x<<","<<t.y<<","<<t.width<<","<<t.height<<"\n";
    return t;
}
bool capture(const Target& t,const std::string& path) {
    auto d=open();if(!d||!stable(d.get(),t))return false;
    // Capture displayed root pixels, not a JUCE component snapshot.
    XImage* image=XGetImage(d.get(),t.root,t.x,t.y,t.width,t.height,AllPlanes,ZPixmap);
    if(!image)return false;
    std::ofstream out(path,std::ios::binary);
    out<<"P6\n"<<t.width<<" "<<t.height<<"\n255\n";
    const auto first=XGetPixel(image,0,0);bool varied=false;
    for(int y=0;y<t.height;++y)for(int x=0;x<t.width;++x) {
        const auto p=XGetPixel(image,x,y);varied|=p!=first;
        const unsigned char rgb[]={channel(p,image->red_mask),channel(p,image->green_mask),channel(p,image->blue_mask)};
        out.write(reinterpret_cast<const char*>(rgb),3);
    }
    XDestroyImage(image);out.close();
    return varied && bool(out);
}
bool click(const Target& t,int x,int y,const std::function<void(int)>& pump) {
    // Keep libXtst loaded until after XCloseDisplay (extension close hooks).
    static void* const lib=dlopen("libXtst.so.6",RTLD_NOW|RTLD_LOCAL);
    if(!lib)return false;
    auto d=open();if(!d||!stable(d.get(),t)||x<0||y<0||x>=t.width||y>=t.height)return false;
    using Query=Bool(*)(Display*,int*,int*,int*,int*);
    using Motion=Bool(*)(Display*,int,int,int,unsigned long);
    using Button=Bool(*)(Display*,unsigned int,Bool,unsigned long);
    const auto query=reinterpret_cast<Query>(dlsym(lib,"XTestQueryExtension"));
    const auto motion=reinterpret_cast<Motion>(dlsym(lib,"XTestFakeMotionEvent"));
    const auto button=reinterpret_cast<Button>(dlsym(lib,"XTestFakeButtonEvent"));
    int e=0,er=0,major=0,minor=0;
    if(!query||!motion||!button||!query(d.get(),&e,&er,&major,&minor))return false;
    if(!motion(d.get(),DefaultScreen(d.get()),t.x+x,t.y+y,CurrentTime))return false;
    XSync(d.get(),False);pump(40);
    if(!stable(d.get(),t)||!pointerInside(d.get(),t,x,y))return false;
    if(!button(d.get(),1,True,CurrentTime))return false;
    XSync(d.get(),False);pump(40);
    const bool released=button(d.get(),1,False,CurrentTime);
    XSync(d.get(),False);pump(40);
    std::cerr<<"[mhac-native-input] XTEST button child="<<t.window<<" local="<<x<<","<<y<<" released="<<released<<"\n";
    return released;
}
}
