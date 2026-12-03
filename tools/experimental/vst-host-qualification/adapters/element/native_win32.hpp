// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstdint>
#include <functional>
#include <string>
namespace mhac_win32 {
struct Target { std::uintptr_t window=0, peer=0; int x=0,y=0,width=0,height=0; };
Target discover(std::uintptr_t peer,int width,int height,bool detail=false);
bool capture(const Target&,const std::string& path);
bool hover(const Target&,int x,int y,const std::function<void(int)>& pump);
bool click(const Target&,int x,int y,const std::function<void(int)>& pump,const std::string& tracePrefix);
}
