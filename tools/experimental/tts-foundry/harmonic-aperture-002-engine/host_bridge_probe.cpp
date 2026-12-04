#include "host_bridge.hpp"
#include <iostream>
#include <cstdlib>
#include <cstring>
#include <thread>
using namespace mhac::tts::aperture_engine;
using namespace mhac::tts::foundry3;
void check(bool ok){if(!ok){std::cerr<<"FAIL host bridge\n";std::exit(1);}}
SpectralState state(double c,double o){SpectralState s;check(encode_spectral({c,o},s));return s;}
void saved(const HostBridge& h,double c,double o){SpectralState b;check(h.save_state(b)&&b==state(c,o));}
template<class T> unsigned trial(double sr){
    HostBridge h;Performance ref;auto init=state(.8,.2);check(h.request_state(init.data(),init.size()));saved(h,.8,.2);
    check(h.prepare(sr,512)&&ref.adopt_stopped(audition_score(1),sr));
    check(recall_spectral(ref,init.data(),init.size()));
    std::array<T,512> l{},r{},a{},b{};std::array<Event,8> e{};
    for(int i=0;i<8;++i)check(translate_note(e[i],i,EventKind::On,i,i,48+i,.7,17*i));
    check(h.process(l.data(),r.data(),512,{},{},{e.data(),8})&&ref.render_planar(a.data(),b.data(),512,{},{},{e.data(),8}));check(std::memcmp(l.data(),a.data(),sizeof(l))==0&&std::memcmp(r.data(),b.data(),sizeof(r))==0);
    auto recall=state(.3,.9);check(h.request_state(recall.data(),recall.size()));saved(h,.3,.9);
    Point invalid{512,.1};check(!h.process(l.data(),r.data(),512,{&invalid,1}));saved(h,.3,.9);
    Point opening{0,.7},colour{0,.3};check(h.process(l.data(),r.data(),512,{},{&opening,1})&&ref.render_planar(a.data(),b.data(),512,{&colour,1},{&opening,1}));check(std::memcmp(l.data(),a.data(),sizeof(l))==0&&std::memcmp(r.data(),b.data(),sizeof(r))==0);saved(h,.3,.7);
    Event off{};check(translate_note(off,1,EventKind::On,0,0,48,0)&&off.kind==EventKind::Off);
    check(!translate_note(off,0,EventKind::On,1,16,60,.5));
    check(h.process(l.data(),r.data(),512,{},{},{&off,1})&&ref.render_planar(a.data(),b.data(),512,{},{},{&off,1}));check(std::memcmp(l.data(),a.data(),sizeof(l))==0&&std::memcmp(r.data(),b.data(),sizeof(r))==0);
    Point flush{0,.6};check(h.process<T>(nullptr,nullptr,0,{&flush,1}));saved(h,.6,.7);
    h.deactivate();check(!h.process(l.data(),r.data(),512));saved(h,.6,.7);
    check(h.prepare(sr,512));std::uint64_t flags=0;check(h.process(l.data(),r.data(),512,{},{},{},nullptr,&flags)&&flags==3);saved(h,.6,.7);
    return 1536;
}
int main(){unsigned n=0;for(double r:{8000.,16000.,44100.,48000.,96000.,192000.}){n+=trial<float>(r);n+=trial<double>(r);}
    HostBridge h;check(h.prepare(48000,64));auto x=state(.2,.8),y=state(.8,.2);std::atomic<bool> done{false};std::atomic<unsigned> reads{0};
    std::thread t([&]{for(unsigned i=0;i<20000;++i){auto& p=i%2?x:y;check(h.request_state(p.data(),p.size()));}done=true;});
    std::array<float,64> l{},r{};while(!done){check(h.process(l.data(),r.data(),64));SpectralState s;if(h.save_state(s)){check(s==x||s==y||s==state(0,.5));++reads;}}
    t.join();check(h.process(l.data(),r.data(),64));saved(h,.2,.8);
    std::cout<<"exact_frames "<<n<<"\nconcurrent_recalls 20000\ncoherent_reads "<<reads<<"\nPASS\n";
}
