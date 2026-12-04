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

// A processing stop is a new note-ownership epoch; ordinary NoteOff remains a release.
void check(bool x,const char* m){if(!x){std::cerr<<"FAIL "<<m<<'\n';std::exit(1);}}
SpectralState st(double c,double o){SpectralState b;check(encode_spectral({c,o},b),"encode");return b;}
template<typename T> struct Block {std::array<T,256> l{},r{};bool exact(const Block& a)const{return l==a.l&&r==a.r;}unsigned nonzero()const{unsigned n=0;for(unsigned i=0;i<256;++i)n+=l[i]!=T(0)||r[i]!=T(0);return n;}};
template<class T> std::uint64_t hash(const Block<T>& b){std::uint64_t h=14695981039346656037ull;for(auto* a:{&b.l,&b.r})for(auto value:*a){unsigned char v[sizeof(T)];std::memcpy(v,&value,sizeof(T));for(unsigned char x:v){h^=x;h*=1099511628211ull;}}return h;}
template<typename T> void stop_trial(double rate){HostBridge h,ref,tail;auto s=st(.65,.3);for(auto* p:{&h,&ref,&tail}){check(p->request_state(s.data(),s.size())&&p->prepare(rate,256),"prepare");}
    Event e{};check(translate_note(e,0,EventKind::On,5,0,52,.8),"note");Block<T> a,b,c;check(h.process(a.l.data(),a.r.data(),256,{},{},{&e,1})&&tail.process(c.l.data(),c.r.data(),256,{},{},{&e,1})&&ref.process(b.l.data(),b.r.data(),256),"warm");
    // Warm past the 10 ms control ramp. Reference has identical controls and no notes.
    for(unsigned k=0;k<12;++k)check(h.process(a.l.data(),a.r.data(),256)&&tail.process(c.l.data(),c.r.data(),256)&&ref.process(b.l.data(),b.r.data(),256),"warm continuation");
    check(a.nonzero()>0&&a.exact(c)&&b.nonzero()==0,"audible reference");
    // Normal musical release must retain its ordinary tail.
    Event off{};check(translate_note(off,0,EventKind::Off,5,0,52,0),"off");check(tail.process(c.l.data(),c.r.data(),256,{},{},{&off,1})&&c.nonzero()>0,"normal release preserved");
    auto pending=st(.2,.8);check(h.request_state(pending.data(),pending.size())&&ref.request_state(pending.data(),pending.size()),"pending recall");
    h.stop_processing();
    SpectralState bstate{};check(h.save_state(bstate)&&bstate==pending,"pending recall survives stop");
    std::uint64_t flags=0;check(h.process(a.l.data(),a.r.data(),256,{},{},{},nullptr,&flags)&&ref.process(b.l.data(),b.r.data(),256),"restart");
    std::cout<<rate<<" "<<sizeof(T)*8<<" restart_nonzero="<<a.nonzero()<<" flags="<<flags<<" noteoff_hash="<<std::hex<<hash(c)<<std::dec<<"\n";
    check(a.nonzero()==0&&flags==3&&a.exact(b),"restart silence");
    // Repeated stop with no intervening processing must be harmless.
    h.stop_processing();h.stop_processing();
    check(h.process(a.l.data(),a.r.data(),256,{},{},{&e,1})&&ref.process(b.l.data(),b.r.data(),256,{},{},{&e,1})&&a.exact(b),"fresh note parity");
    check(h.save_state(bstate)&&bstate==pending,"restored spectral state");
}
template<class T> void stop_steal(double rate){HostBridge h,ref;auto s=st(.4,.6);for(auto* p:{&h,&ref})check(p->request_state(s.data(),s.size())&&p->prepare(rate,256),"steal prepare");
    Block<T> a,b;std::array<Event,8> events{};for(int i=0;i<8;++i)check(translate_note(events[i],0,EventKind::On,i,i,48+i,.8),"steal note");
    check(h.process(a.l.data(),a.r.data(),256,{},{},{events.data(),8})&&ref.process(b.l.data(),b.r.data(),256),"steal warm");
    for(int i=0;i<5;++i)check(h.process(a.l.data(),a.r.data(),256)&&ref.process(b.l.data(),b.r.data(),256),"steal continuation");
    Event e{};check(translate_note(e,0,EventKind::On,9,0,70,.9),"ninth voice");check(h.process(a.l.data(),a.r.data(),1,{},{},{&e,1})&&ref.process(b.l.data(),b.r.data(),1),"steal at boundary");
    h.stop_processing();
    std::uint64_t flags=0;check(h.process(a.l.data(),a.r.data(),256,{},{},{},nullptr,&flags)&&ref.process(b.l.data(),b.r.data(),256),"steal restart");
    std::cout<<rate<<" "<<sizeof(T)*8<<" steal_restart_nonzero="<<a.nonzero()<<" flags="<<flags<<"\n";
    check(a.nonzero()==0&&flags==3&&a.exact(b),"steal restart silence");check(h.process(a.l.data(),a.r.data(),256,{},{},{&e,1})&&ref.process(b.l.data(),b.r.data(),256,{},{},{&e,1})&&a.exact(b),"steal fresh note parity");
}
int main(){for(double r:{8000.,16000.,44100.,48000.,96000.,192000.}){stop_trial<float>(r);stop_trial<double>(r);stop_steal<float>(r);stop_steal<double>(r);}
unsigned n=0;for(double r:{8000.,16000.,44100.,48000.,96000.,192000.}){n+=trial<float>(r);n+=trial<double>(r);}
    HostBridge h;check(h.prepare(48000,64));auto x=state(.2,.8),y=state(.8,.2);std::atomic<bool> done{false};std::atomic<unsigned> reads{0};
    std::thread t([&]{for(unsigned i=0;i<20000;++i){auto& p=i%2?x:y;check(h.request_state(p.data(),p.size()));}done=true;});
    std::array<float,64> l{},r{};while(!done){check(h.process(l.data(),r.data(),64));SpectralState s;if(h.save_state(s)){check(s==x||s==y||s==state(0,.5));++reads;}}
    t.join();check(h.process(l.data(),r.data(),64));saved(h,.2,.8);
    std::cout<<"exact_frames "<<n<<"\nconcurrent_recalls 20000\ncoherent_reads "<<reads<<"\nPASS\n";
}
