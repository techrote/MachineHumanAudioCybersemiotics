// SPDX-License-Identifier: GPL-3.0-or-later
#include "native_win32.hpp"
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <vector>
#include <array>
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
bool exposed(const Target& t,int x,int y,HWND* observed=nullptr) {
    POINT pt{t.x+x,t.y+y};
    // Refuse an obscured target. No global input or desktop changes.
    const auto hit=WindowFromPoint(pt);
    if(observed)*observed=hit;
    return hit==hwnd(t.window);
}
// Observational only: no window activation, resize, DPI change or extra input.
// Do not log foreign window text, titles or class names.
void describe(HWND h) {
    RECT rc{},wr{}; POINT p{0,0};
    const bool own=owned(h);
    const bool client=GetClientRect(h,&rc)!=0;
    const bool origin=ClientToScreen(h,&p)!=0;
    const bool outer=GetWindowRect(h,&wr)!=0;
    const auto user32=GetModuleHandleW(L"user32.dll");
    using DpiFn=UINT(WINAPI*)(HWND);
    using WindowContextFn=HANDLE(WINAPI*)(HWND);
    using ThreadContextFn=HANDLE(WINAPI*)();
    using AwarenessFn=int(WINAPI*)(HANDLE);
    const auto dpi=user32?reinterpret_cast<DpiFn>(GetProcAddress(user32,"GetDpiForWindow")):nullptr;
    const auto windowContext=user32?reinterpret_cast<WindowContextFn>(GetProcAddress(user32,"GetWindowDpiAwarenessContext")):nullptr;
    const auto threadContext=user32?reinterpret_cast<ThreadContextFn>(GetProcAddress(user32,"GetThreadDpiAwarenessContext")):nullptr;
    const auto awareness=user32?reinterpret_cast<AwarenessFn>(GetProcAddress(user32,"GetAwarenessFromDpiAwarenessContext")):nullptr;
    std::cerr<<"[mhac-win32-diag] window="<<ident(h)<<" parent="<<ident(GetParent(h))
             <<" owned="<<own<<" visible="<<(IsWindowVisible(h)!=0)
             <<" child_style="<<((GetWindowLongPtrW(h,GWL_STYLE)&WS_CHILD)!=0)
             <<" client_ok="<<client<<" client="<<rc.left<<","<<rc.top<<","<<rc.right<<","<<rc.bottom
             <<" origin_ok="<<origin<<" origin="<<p.x<<","<<p.y
             <<" outer_ok="<<outer<<" outer="<<wr.left<<","<<wr.top<<","<<wr.right<<","<<wr.bottom
             <<" dpi="<<(dpi?dpi(h):0)
             <<" window_awareness="<<(awareness&&windowContext?awareness(windowContext(h)):-1)
             <<" thread_awareness="<<(awareness&&threadContext?awareness(threadContext()):-1)<<"\n";
}
Target refuseDiscovery(const char* reason) {
    std::cerr<<"[mhac-win32-diag] discovery_refused="<<reason<<"\n";
    return {};
}
bool refuseCapture(const char* reason) {
    std::cerr<<"[mhac-win32-diag] capture_refused="<<reason<<"\n";
    return false;
}
struct Search { int width,height; unsigned count=0; bool overflow=false; bool detail=false; std::vector<HWND> matches; };
BOOL CALLBACK visit(HWND h,LPARAM arg) {
    auto& s=*reinterpret_cast<Search*>(arg);
    if(++s.count>256) {s.overflow=true;return FALSE;}
    if(s.detail)describe(h);
    POINT p{};
    if(geometry(h,s.width,s.height,p) && (GetWindowLongPtrW(h,GWL_STYLE)&WS_CHILD))
        s.matches.push_back(h);
    return TRUE;
}
// Bounded, same-GUI-thread observation, only for the exact owned child.
struct PressEvent { ULONGLONG ms; UINT code; WPARAM w; LPARAM l; bool queued, ownSend; };
struct PressTrace {
    HWND target;
    std::array<PressEvent,512> events{};
    size_t used=0; unsigned dropped=0;
    HHOOK callHook=nullptr, queueHook=nullptr;
    static thread_local PressTrace* active;
    static void record(HWND h,UINT m,WPARAM w,LPARAM l,bool queued,bool ownSend) {
        auto* s=active;
        if(!s || h!=s->target) return;
        if(!((m>=WM_MOUSEFIRST && m<=WM_MOUSELAST) || m==WM_MOUSELEAVE ||
            m==WM_MOUSEHOVER || m==WM_NCMOUSEMOVE || m==WM_NCMOUSELEAVE ||
            m==WM_CAPTURECHANGED || m==WM_CANCELMODE || m==WM_SETFOCUS ||
            m==WM_KILLFOCUS || m==WM_ACTIVATE || m==WM_ENABLE || m==WM_SETCURSOR))return;
        if(s->used==s->events.size()){++s->dropped;return;}
        s->events[s->used++]={GetTickCount64(),m,w,l,queued,ownSend};
    }
    static LRESULT CALLBACK call(int c,WPARAM w,LPARAM l) {
        if(c>=0 && l) {
            const auto& m=*reinterpret_cast<const CWPSTRUCT*>(l);
            record(m.hwnd,m.message,m.wParam,m.lParam,false,w!=0);
        }
        return CallNextHookEx(nullptr,c,w,l);
    }
    static LRESULT CALLBACK queue(int c,WPARAM w,LPARAM l) {
        if(c>=0 && w==PM_REMOVE && l) {
            const auto& m=*reinterpret_cast<const MSG*>(l);
            record(m.hwnd,m.message,m.wParam,m.lParam,true,false);
        }
        return CallNextHookEx(nullptr,c,w,l);
    }
    explicit PressTrace(HWND h):target(h) {
        if(active || !owned(h) || GetWindowThreadProcessId(h,nullptr)!=GetCurrentThreadId())return;
        active=this;
        callHook=SetWindowsHookExW(WH_CALLWNDPROC,call,nullptr,GetCurrentThreadId());
        queueHook=SetWindowsHookExW(WH_GETMESSAGE,queue,nullptr,GetCurrentThreadId());
    }
    bool ready() const {return callHook && queueHook;}
    PressTrace(const PressTrace&)=delete;
    PressTrace& operator=(const PressTrace&)=delete;
    ~PressTrace() {
        if(callHook)UnhookWindowsHookEx(callHook);
        if(queueHook)UnhookWindowsHookEx(queueHook);
        if(active==this)active=nullptr;
        if(!ready())return;
        std::cerr<<"[mhac-win32-press] end child="<<ident(target)<<" events="<<used<<" dropped="<<dropped<<"\n";
        for(size_t i=0;i<used;++i) {
            const auto& e=events[i];
            // Dequeued is not proof of delivery; xy only client coordinates
            // for client mouse move/button messages. Other lParams are raw.
            std::cerr<<"[mhac-win32-press] event="<<i<<" ms="<<e.ms
                     <<" stream="<<(e.queued?"dequeued":"callwnd")<<" own_send="<<e.ownSend
                     <<" code="<<e.code<<" wparam="<<e.w<<" lparam="<<e.l
                     <<" xy="<<static_cast<short>(LOWORD(e.l))<<","<<static_cast<short>(HIWORD(e.l))<<"\n";
        }
    }
};
thread_local PressTrace* PressTrace::active=nullptr;
void pointerContext(HWND h,const char* phase) {
    POINT pt{}; const bool valid=GetCursorPos(&pt) && ScreenToClient(h,&pt);
    std::cerr<<"[mhac-win32-press] phase="<<phase<<" ms="<<GetTickCount64()
             <<" cursor_local_valid="<<valid<<" cursor_local="<<pt.x<<","<<pt.y
             <<" actual_left_down="<<((GetAsyncKeyState(VK_LBUTTON)&0x8000)!=0)
             <<" capture_owned="<<(GetCapture()==h)<<" focus_owned="<<(GetFocus()==h)<<"\n";
}
struct MessageReceipt {
    UINT code; ULONGLONG begin, end; bool sent, captureOwned, focusOwned;
};
// Capture return-time facts in memory; defer output until the paired release.
MessageReceipt sendMessage(HWND h,UINT code,WPARAM w,LPARAM l) {
    DWORD_PTR ignored=0;
    const auto start=GetTickCount64();
    const bool sent=SendMessageTimeoutW(h,code,w,l,SMTO_ABORTIFHUNG|SMTO_BLOCK,500,&ignored)!=0;
    return {code,start,GetTickCount64(),sent,GetCapture()==h,GetFocus()==h};
}
void reportMessage(HWND h,const MessageReceipt& m) {
    std::cerr<<"[mhac-win32-diag] message="<<m.code<<" child="<<ident(h)
             <<" begin_ms="<<m.begin<<" end_ms="<<m.end<<" sent="<<m.sent
             <<" capture_owned="<<m.captureOwned<<" focus_owned="<<m.focusOwned<<"\n";
}
bool message(HWND h,UINT code,WPARAM w,LPARAM l) {
    const auto receipt=sendMessage(h,code,w,l);
    reportMessage(h,receipt);
    return receipt.sent;
}
}
Target discover(std::uintptr_t peer,int width,int height,bool detail) {
    if(!owned(hwnd(peer)) || width!=1040 || height!=745)return refuseDiscovery("peer_or_expected_size");
    if(detail) {
        std::cerr<<"[mhac-win32-diag] begin peer="<<peer<<" expected="<<width<<","<<height
                 <<" virtual_screen="<<GetSystemMetrics(SM_XVIRTUALSCREEN)<<","<<GetSystemMetrics(SM_YVIRTUALSCREEN)
                 <<","<<GetSystemMetrics(SM_CXVIRTUALSCREEN)<<","<<GetSystemMetrics(SM_CYVIRTUALSCREEN)<<"\n";
        describe(hwnd(peer));
    }
    Search s{width,height,0,false,detail,{}};s.matches.reserve(256);
    EnumChildWindows(hwnd(peer),visit,reinterpret_cast<LPARAM>(&s));
    std::cerr<<"[mhac-win32-diag] enumerated="<<s.count<<" exact_matches="<<s.matches.size()<<" overflow="<<s.overflow<<"\n";
    if(s.overflow)return refuseDiscovery("child_enumeration_limit");
    HWND candidate=nullptr;
    for(auto h:s.matches) {
        bool deeper=false;
        for(auto other:s.matches)if(other!=h && IsChild(h,other)){deeper=true;break;}
        if(!deeper){if(candidate)return refuseDiscovery("multiple_deepest_matches");candidate=h;}
    }
    POINT pt{};
    if(!candidate)return refuseDiscovery("no_exact_match");
    if(!geometry(candidate,width,height,pt))return refuseDiscovery("candidate_geometry_changed");
    const int left=GetSystemMetrics(SM_XVIRTUALSCREEN),top=GetSystemMetrics(SM_YVIRTUALSCREEN);
    if(pt.x<left || pt.y<top || pt.x+width>left+GetSystemMetrics(SM_CXVIRTUALSCREEN) ||
       pt.y+height>top+GetSystemMetrics(SM_CYVIRTUALSCREEN)) {
        if(detail)describe(candidate);
        return refuseDiscovery("outside_virtual_screen");
    }
    std::vector<std::uintptr_t> parents;
    for(HWND h=candidate;h && parents.size()<32;h=GetParent(h)) {
        if(!owned(h))return refuseDiscovery("foreign_ancestor");
        parents.push_back(ident(h));
        if(h==hwnd(peer))break;
    }
    if(parents.empty() || parents.back()!=peer)return refuseDiscovery("peer_ancestry");
    Target t{ident(candidate),peer,pt.x,pt.y,width,height};
    std::cerr<<"[mhac-win32-diag] candidate="<<t.window<<" ancestry=";
    for(size_t i=0;i<parents.size();++i)std::cerr<<(i?",":"")<<parents[i];
    std::cerr<<" geometry="<<t.x<<","<<t.y<<","<<t.width<<","<<t.height<<"\n";
    return t;
}
bool capture(const Target& t,const std::string& path) {
    if(!stable(t))return refuseCapture("unstable_before_capture");
    for(int y:{1,t.height/2,t.height-2})for(int x:{1,t.width/2,t.width-2}) {
        HWND hit=nullptr;
        if(!exposed(t,x,y,&hit)) {
            std::cerr<<"[mhac-win32-diag] exposure local="<<x<<","<<y<<" hit="<<ident(hit)
                     <<" target="<<t.window<<" hit_owned="<<owned(hit)
                     <<" hit_descendant="<<(IsChild(hwnd(t.window),hit)!=0)<<"\n";
            return refuseCapture("occluded_or_different_hit");
        }
    }
    std::vector<unsigned char> pixels(static_cast<size_t>(t.width)*t.height*4);
    HDC screen=GetDC(nullptr);
    if(!screen)return refuseCapture("screen_dc");
    HDC dc=CreateCompatibleDC(screen);
    HBITMAP bmp=dc?CreateCompatibleBitmap(screen,t.width,t.height):nullptr;
    if(!dc||!bmp){if(bmp)DeleteObject(bmp);if(dc)DeleteDC(dc);ReleaseDC(nullptr,screen);return refuseCapture("compatible_dc_or_bitmap");}
    HGDIOBJ old=SelectObject(dc,bmp);
    const bool copied=old && old!=HGDI_ERROR && BitBlt(dc,0,0,t.width,t.height,screen,t.x,t.y,SRCCOPY|CAPTUREBLT);
    if(old&&old!=HGDI_ERROR)SelectObject(dc,old);
    BITMAPINFO info{};info.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);
    info.bmiHeader.biWidth=t.width;info.bmiHeader.biHeight=-t.height;
    info.bmiHeader.biPlanes=1;info.bmiHeader.biBitCount=32;info.bmiHeader.biCompression=BI_RGB;
    const bool read=copied && GetDIBits(screen,bmp,0,t.height,pixels.data(),&info,DIB_RGB_COLORS)==t.height;
    DeleteObject(bmp);DeleteDC(dc);ReleaseDC(nullptr,screen);
    if(!copied)return refuseCapture("select_or_bitblt");
    if(!read)return refuseCapture("dib_readback");
    if(!stable(t))return refuseCapture("unstable_after_capture");
    std::ofstream out(std::filesystem::u8path(path),std::ios::binary);
    out<<"P6\n"<<t.width<<" "<<t.height<<"\n255\n";
    bool varied=false;
    for(size_t i=0;i<pixels.size();i+=4) {
        varied|=pixels[i]!=pixels[0]||pixels[i+1]!=pixels[1]||pixels[i+2]!=pixels[2];
        const unsigned char rgb[]={pixels[i+2],pixels[i+1],pixels[i]};
        out.write(reinterpret_cast<const char*>(rgb),3);
    }
    out.close();
    if(!out)return refuseCapture("ppm_write");
    if(!varied)return refuseCapture("uniform_pixels");
    // Emit exactly once, for the successful initial capture.
    if(std::filesystem::u8path(path).filename()=="native-before.ppm") {
        std::vector<std::uintptr_t> parents;
        for(HWND h=hwnd(t.window);h&&parents.size()<32;h=GetParent(h)) {
            if(!owned(h))return refuseCapture("foreign_ancestor_after_capture");
            parents.push_back(ident(h));
            if(ident(h)==t.peer)break;
        }
        if(parents.empty()||parents.back()!=t.peer)return refuseCapture("peer_ancestry_after_capture");
        std::cerr<<"[mhac-native-input] peer="<<t.peer<<" child="<<t.window<<" ancestors=";
        for(size_t i=0;i<parents.size();++i)std::cerr<<(i?",":"")<<parents[i];
        std::cerr<<" geometry="<<t.x<<","<<t.y<<","<<t.width<<","<<t.height<<"\n";
    }
    return true;
}
bool hover(const Target& t,int x,int y,const std::function<void(int)>& pump) {
    if(!stable(t)||x<0||y<0||x>=t.width||y>=t.height||!exposed(t,x,y))return false;
    const HWND h=hwnd(t.window);
    if(!message(h,WM_MOUSEMOVE,0,MAKELPARAM(x,y)))return false;
    // Permit the native view's timer and event loop to establish hover before
    // any button down. No focus, pointer movement or author-state injection.
    pump(400);
    return stable(t) && exposed(t,x,y) && GetCapture()!=h;
}
bool click(const Target& t,int x,int y,const std::function<void(int)>& pump) {
    if(!stable(t)||x<0||y<0||x>=t.width||y>=t.height||!exposed(t,x,y))return false;
    const HWND h=hwnd(t.window);
    const LPARAM pos=MAKELPARAM(x,y);
    PressTrace trace(h);
    if(!trace.ready()) {
        std::cerr<<"[mhac-win32-press] hook_install_refused child="<<t.window<<"\n";
        return false;
    }
    std::cerr<<"[mhac-win32-press] begin child="<<t.window<<" requested_local="<<x<<","<<y<<"\n";
    pointerContext(h,"before_move");
    if(!message(h,WM_MOUSEMOVE,0,pos))return false;
    pump(40);
    if(!stable(t)||!exposed(t,x,y))return false;
    pointerContext(h,"before_down");
    // C29 observed an outside-button WM_MOUSEMOVE dequeued during the
    // explicit mid-press pump. Keep the pair contiguous: no explicit pump,
    // screenshot, stream output, queue filtering or cursor movement here.
    const auto down=sendMessage(h,WM_LBUTTONDOWN,MK_LBUTTON,pos);
    const bool canRelease=(down.sent || down.captureOwned) && owned(h) &&
        IsChild(hwnd(t.peer),h) && GetWindowThreadProcessId(h,nullptr)==GetCurrentThreadId();
    MessageReceipt up{};
    if(canRelease)up=sendMessage(h,WM_LBUTTONUP,0,pos);
    const bool released=canRelease && up.sent;
    reportMessage(h,down);
    if(canRelease)reportMessage(h,up);
    std::cerr<<"[mhac-win32-press] paired_no_explicit_pump=1 release_attempted="<<canRelease
             <<" down_sent="<<down.sent<<"\n";
    pointerContext(h,"after_up");
    pump(40);
    std::cerr<<"[mhac-native-input] WINMSG button child="<<t.window<<" local="<<x<<","<<y<<" released="<<released<<"\n";
    return down.sent && released && stable(t) && GetCapture()!=h;
}
}
