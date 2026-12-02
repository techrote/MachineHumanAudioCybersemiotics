// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <string>
#include <functional>
#include <cstdint>
namespace mhac_x11 {
// Only the isolated qualification display and descendants of the real host peer.
struct Target { unsigned long window=0, root=0; int x=0,y=0,width=0,height=0; };
Target discover(unsigned long peer, int width, int height);
bool capture(const Target&, const std::string& path);
bool click(const Target&, int x, int y, const std::function<void(int)>& pump);
}
