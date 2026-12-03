// SPDX-License-Identifier: GPL-3.0-or-later
#include "native_win32.hpp"
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <vector>
namespace mhac_win32 {
namespace {
HWND hwnd(std::uintptr_t p) { return reinterpret_cast<HWND>(p); }
std::uintptr_t ident(HWND h) { return reinterpret_cast<std::uintptr_t>(h); }
bool owned(HWND h) {
    DWORD pid=0;
    return h && IsWindow(h) && GetWindowThreadProcessId(h,&pid) && pid==GetCurrentProcessId();
}
bool geometry(HWND h,int width,int height,POINT& pt) {
    RECT rc{}; pt={0,0};
    return owned(h) && IsWindowVisible(h) && GetClientRect(h,&rc) &&
        rc.right-rc.left==width && rc.bottom-rc.top==height && ClientToScreen(h,&pt);
}
bool stable(const Target& t) {
    POINT p{};
    return owned(hwnd(t.peer)) && IsChild(hwnd(t.peer),hwnd(t.window)) &&
        geometry(hwnd(t.window),t.width,t.height,p) && p.x==t.x && p.y==t.y;
}
bool exposed(const Target& t,int x,int y) {
    POINT pt{t.x+x,t.y+y};
    // Refuse an obscured target. No global input or desktop changes.
    return WindowFromPoint(pt)==hwnd(t.window);
}
struct Search { int width,height; unsigned count=0; bool overflow=false; std::vector<HWND> matches; };
BOOL CALLBACK visit(HWND h,LPARAM arg) {
    auto& s=*reinterpret_cast<Search*>(arg);
    if(++s.count>256) {s.overflow=true;return FALSE;}
    POINT p{};
    if(geometry(h,s.width,s.height,p) && (GetWindowLongPtrW(h,GWL_STYLE)&WS_CHILD))
        s.matches.push_back(h);
    return TRUE;
}
bool message(HWND h,UINT code,WPARAM w,LPARAM l) {
    DWORD_PTR ignored=0;
    return SendMessageTimeoutW(h,code,w,l,SMTO_ABORTIFHUNG|SMTO_BLOCK,500,&ignored)!=0;
}
}
Target discover(std::uintptr_t peer,int width,int height) {
    if(!owned(hwnd(peer)) || width!=1040 || height!=745)return {};
    Search s{width,height,0,false,{}};s.matches.reserve(256);
    EnumChildWindows(hwnd(peer),visit,reinterpret_cast<LPARAM>(&s));
    if(s.overflow)return {};
    HWND candidate=nullptr;
    for(auto h:s.matches) {
        bool deeper=false;
        for(auto other:s.matches)if(other!=h && IsChild(h,other)){deeper=true;break;}
        if(!deeper){if(candidate)return {};candidate=h;}
    }
    POINT pt{};
    if(!candidate || !geometry(candidate,width,height,pt))return {};
    const int left=GetSystemMetrics(SM_XVIRTUALSCREEN),top=GetSystemMetrics(SM_YVIRTUALSCREEN);
    if(pt.x<left || pt.y<top || pt.x+width>left+GetSystemMetrics(SM_CXVIRTUALSCREEN) ||
       pt.y+height>top+GetSystemMetrics(SM_CYVIRTUALSCREEN))return {};
    std::vector<std::uintptr_t> parents;
    for(HWND h=candidate;h && parents.size()<32;h=GetParent(h)) {
        if(!owned(h))return {};
        parents.push_back(ident(h));
        if(h==hwnd(peer))break;
    }
    if(parents.empty() || parents.back()!=peer)return {};
    Target t{ident(candidate),peer,pt.x,pt.y,width,height};
    // The existing discovery loop retries on failed captures. Only log the
    // geometry when capture succeeds, in nativeAuthoredInput, not here.
    return t;
}
bool capture(const Target& t,const std::string& path) {
    if(!stable(t))return false;
    for(int y:{1,t.height/2,t.height-2})for(int x:{1,t.width/2,t.width-2})
        if(!exposed(t,x,y))return false;
    std::vector<unsigned char> pixels(static_cast<size_t>(t.width)*t.height*4);
    HDC screen=GetDC(nullptr);
    if(!screen)return false;
    HDC dc=CreateCompatibleDC(screen);
    HBITMAP bmp=dc?CreateCompatibleBitmap(screen,t.width,t.height):nullptr;
    if(!dc||!bmp){if(bmp)DeleteObject(bmp);if(dc)DeleteDC(dc);ReleaseDC(nullptr,screen);return false;}
    HGDIOBJ old=SelectObject(dc,bmp);
    const bool copied=old && old!=HGDI_ERROR && BitBlt(dc,0,0,t.width,t.height,screen,t.x,t.y,SRCCOPY|CAPTUREBLT);
    if(old&&old!=HGDI_ERROR)SelectObject(dc,old);
    BITMAPINFO info{};info.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);
    info.bmiHeader.biWidth=t.width;info.bmiHeader.biHeight=-t.height;
    info.bmiHeader.biPlanes=1;info.bmiHeader.biBitCount=32;info.bmiHeader.biCompression=BI_RGB;
    const bool read=copied && GetDIBits(screen,bmp,0,t.height,pixels.data(),&info,DIB_RGB_COLORS)==t.height;
    DeleteObject(bmp);DeleteDC(dc);ReleaseDC(nullptr,screen);
    if(!read || !stable(t))return false;
    std::ofstream out(std::filesystem::u8path(path),std::ios::binary);
    out<<"P6\n"<<t.width<<" "<<t.height<<"\n255\n";
    bool varied=false;
    for(size_t i=0;i<pixels.size();i+=4) {
        varied|=pixels[i]!=pixels[0]||pixels[i+1]!=pixels[1]||pixels[i+2]!=pixels[2];
        const unsigned char rgb[]={pixels[i+2],pixels[i+1],pixels[i]};
        out.write(reinterpret_cast<const char*>(rgb),3);
    }
    out.close();
    if(!varied || !out)return false;
    // Emit exactly once, for the successful initial capture.
    if(std::filesystem::u8path(path).filename()=="native-before.ppm") {
        std::vector<std::uintptr_t> parents;
        for(HWND h=hwnd(t.window);h&&parents.size()<32;h=GetParent(h)) {
            if(!owned(h))return false;
            parents.push_back(ident(h));
            if(ident(h)==t.peer)break;
        }
        if(parents.empty()||parents.back()!=t.peer)return false;
        std::cerr<<"[mhac-native-input] peer="<<t.peer<<" child="<<t.window<<" ancestors=";
        for(size_t i=0;i<parents.size();++i)std::cerr<<(i?",":"")<<parents[i];
        std::cerr<<" geometry="<<t.x<<","<<t.y<<","<<t.width<<","<<t.height<<"\n";
    }
    return true;
}
bool click(const Target& t,int x,int y,const std::function<void(int)>& pump) {
    if(!stable(t)||x<0||y<0||x>=t.width||y>=t.height||!exposed(t,x,y))return false;
    const HWND h=hwnd(t.window);
    const LPARAM pos=MAKELPARAM(x,y);
    if(!message(h,WM_MOUSEMOVE,0,pos))return false;
    pump(40);
    if(!stable(t)||!exposed(t,x,y)||!message(h,WM_LBUTTONDOWN,MK_LBUTTON,pos))return false;
    pump(40);
    const bool released=owned(h)&&IsChild(hwnd(t.peer),h)&&message(h,WM_LBUTTONUP,0,pos);
    pump(40);
    std::cerr<<"[mhac-native-input] WINMSG button child="<<t.window<<" local="<<x<<","<<y<<" released="<<released<<"\n";
    return released && stable(t) && GetCapture()!=h;
}
}
