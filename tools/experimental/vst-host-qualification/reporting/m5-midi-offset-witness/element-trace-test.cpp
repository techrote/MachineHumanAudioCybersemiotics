#include "midi_input_trace.hpp"
#include <cassert>
#include <iostream>
int main() {
    mhac::MidiTrace t; unsigned char bytes[]{144,60,95}; int n=0;
    t.begin(0); assert(t.finish(0,256).complete); ++n;
    t.begin(256); t.observe(768,256,0,bytes,3); t.observe(48128,256,128,bytes,3);
    auto v=t.finish(2,96000); assert(v.complete && v.events[0].frame==512 && v.events[1].frame==48000 && v.events[0].bytes[2]==95); ++n;
    t.begin(0); for(int i=0;i<256;++i)t.observe(0,256,i,bytes,3); assert(t.finish(256,256).complete); ++n;
    t.observe(256,256,0,bytes,3); assert(!t.finish(257,512).complete && t.finish(257,512).overflow); ++n;
    t.begin(0); t.observe(0,256,0,bytes,17); assert(!t.finish(1,256).complete); ++n;
    t.begin(0); t.observe(0,256,256,bytes,3); assert(!t.finish(1,256).complete); ++n;
    t.begin(0); t.observe(0,256,-1,bytes,3); assert(!t.finish(1,256).complete); ++n;
    t.begin(256); t.observe(0,256,0,bytes,3); assert(!t.finish(1,256).complete); ++n;
    t.begin(0); t.observe(0,256,0,nullptr,3); assert(!t.finish(1,256).complete); ++n;
    t.begin(0); t.observe(0,256,2,bytes,3); t.observe(0,256,1,bytes,3); assert(!t.finish(2,256).complete); ++n;
    t.begin(0); t.observe(0,256,0,bytes,3); assert(!t.finish(2,256).complete); ++n;
    t.begin(0); t.observe(256,256,0,bytes,3); assert(!t.finish(1,256).complete); ++n;
    t.begin(0); t.observe(UINT64_MAX,256,1,bytes,3); assert(!t.finish(1,256).complete); ++n;
    t.begin(0); assert(t.finish(0,256).complete); ++n;
    std::cout<<n<<"/"<<n<<" standalone controls PASS\n";
}
