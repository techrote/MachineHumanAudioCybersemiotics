#include "live_state.hpp"
#include <cassert>
#include <thread>
#include <iostream>
#include <vector>
#include <cstdlib>
#include <new>
using namespace mhac::spectral;
thread_local bool no_alloc=false;
void* operator new(std::size_t n){if(no_alloc)std::abort();if(auto p=std::malloc(n?n:1))return p;throw std::bad_alloc();}
void* operator new[](std::size_t n){return ::operator new(n);}
void operator delete(void* p) noexcept{std::free(p);}
void operator delete[](void* p) noexcept{std::free(p);}
void operator delete(void* p,std::size_t) noexcept{std::free(p);}
void operator delete[](void* p,std::size_t) noexcept{std::free(p);}
void flush(Processor& p,Values v){std::array<Point,count> pts{};std::array<Queue,count> q{};for(unsigned i=0;i<count;++i){pts[i]={0,v[i]};q[i]={i,&pts[i],1};}Meter m{};assert(p.process(nullptr,nullptr,nullptr,nullptr,0,q.data(),count,m));}
void audio(Processor& p,const std::array<float,127>& in,std::array<float,127>& l,std::array<float,127>& r){Meter m{};assert(p.process(in.data(),in.data(),l.data(),r.data(),in.size(),nullptr,0,m));}
int main(){
    for(double rate:{16000.,44100.,48000.,96000.,192000.}){
        Processor a,b;LiveState s;assert(a.prepare(rate)&&b.prepare(rate));
        const Values v{0.,.2,.8,.5},w{0.,.9,.6,.75};
        assert(s.request(encode(v)));Wire got{};assert(s.snapshot(got)&&got==encode(v));
        assert(s.apply(a,true));assert(b.restore(encode(v)));
        std::array<float,127> in{},al{},ar{},bl{},br{};for(unsigned i=0;i<in.size();++i)in[i]=float(.2*std::sin(i*.13));
        for(int block=0;block<32;++block){audio(a,in,al,ar);audio(b,in,bl,br);assert(al==bl&&ar==br);}
        assert(s.request(encode(defaults)));assert(s.request(encode(w)));assert(s.snapshot(got)&&got==encode(w));
        no_alloc=true;assert(s.apply(a));flush(b,w);
        for(int block=0;block<32;++block){audio(a,in,al,ar);audio(b,in,bl,br);s.publish(a);assert(al==bl&&ar==br);}
        no_alloc=false;
        auto bad=encode(w);bad[0]=0;assert(!s.request(bad));assert(s.snapshot(got)&&got==encode(w));
        flush(a,v);s.publish(a);assert(s.snapshot(got)&&got==encode(v));
    }
    Processor p;LiveState s;assert(p.prepare(48000));
    const Values init{0.,0.,0.,0.};assert(s.request(encode(init)));assert(s.apply(p,true));
    std::atomic<bool> done{false};std::atomic<unsigned> checked{0};
    std::thread writer([&]{for(unsigned i=1;i<=100000;++i){double x=double(i%1024)/1024.;assert(s.request(encode({0.,x,x,x})));}done.store(true);});
    std::thread reader([&]{while(!done.load()){Wire w{};Values v{};if(s.snapshot(w)){assert(decode(w,v)&&v[0]==0&&v[1]==v[2]&&v[2]==v[3]);++checked;}}});
    std::array<float,127> in{},l{},r{};unsigned blocks=0;
    while(!done.load()){no_alloc=true;assert(s.apply(p));audio(p,in,l,r);s.publish(p);no_alloc=false;const auto v=p.values();assert(v[0]==0&&v[1]==v[2]&&v[2]==v[3]);++blocks;}
    writer.join();reader.join();assert(s.apply(p));s.publish(p);Wire w{};assert(s.snapshot(w));double x=double(100000%1024)/1024.;assert(w==encode({0.,x,x,x})&&p.values()==Values({0.,x,x,x}));
    std::cout<<"PASS: 5 rates, exact warm-recall audio parity, last-write-wins, invalid state, zero-frame control, 100000 concurrent recalls; blocks="<<blocks<<" snapshots="<<checked<<'\n';
}
