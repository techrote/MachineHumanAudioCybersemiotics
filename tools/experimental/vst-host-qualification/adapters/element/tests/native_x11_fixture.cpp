// SPDX-License-Identifier: GPL-3.0-or-later
#include "native_x11.hpp"
#include <X11/Xlib.h>
#include <cassert>
#include <chrono>
#include <thread>
#include <iostream>
int main(){
  Display* d=XOpenDisplay(nullptr);assert(d);
  auto root=DefaultRootWindow(d); auto peer=XCreateSimpleWindow(d,root,30,30,1080,800,0,0,0);
  auto child=XCreateSimpleWindow(d,peer,10,10,1040,745,0,0,0);
  XSelectInput(d,child,ButtonPressMask|ButtonReleaseMask);XMapWindow(d,peer);XMapWindow(d,child);XSync(d,False);
  auto gc=XCreateGC(d,child,0,nullptr);XSetForeground(d,gc,0xffffff);XFillRectangle(d,child,gc,30,40,100,200);XSync(d,False);
  auto target=mhac_x11::discover(peer,1040,745);assert(target.window==child&&target.x==40&&target.y==40);std::cout<<"mapped unique child PASS\n";
  assert(mhac_x11::capture(target,"fixture.ppm"));std::cout<<"nonuniform root pixel capture PASS\n";
  int presses=0,releases=0;auto pump=[&](int ms){std::this_thread::sleep_for(std::chrono::milliseconds(ms));while(XPending(d)){XEvent e;XNextEvent(d,&e);if(e.type==ButtonPress){assert(e.xbutton.window==child&&e.xbutton.x==392&&e.xbutton.y==709);++presses;}if(e.type==ButtonRelease)++releases;}};
  assert(mhac_x11::click(target,392,709,pump));pump(20);assert(presses==1&&releases==1);std::cout<<"actual XTEST press/release delivered PASS\n";
  assert(!mhac_x11::click(target,-1,709,pump));assert(presses==1&&releases==1);std::cout<<"out-of-bounds click refusal PASS\n";
  auto cover=XCreateSimpleWindow(d,root,400,700,150,150,0,0,0);XMapRaised(d,cover);XSync(d,False);
  assert(!mhac_x11::click(target,392,709,pump));assert(presses==1&&releases==1);std::cout<<"occluded click refusal PASS\n";
  XDestroyWindow(d,cover);auto duplicate=XCreateSimpleWindow(d,peer,15,15,1040,745,0,0,0);XMapWindow(d,duplicate);XSync(d,False);
  assert(!mhac_x11::discover(peer,1040,745).window);std::cout<<"ambiguous native target refusal PASS\n";
  XDestroyWindow(d,duplicate);XUnmapWindow(d,child);XSync(d,False);assert(!mhac_x11::discover(peer,1040,745).window);std::cout<<"unmapped native target refusal PASS\n";
  XFreeGC(d,gc);XDestroyWindow(d,peer);XCloseDisplay(d);
}
