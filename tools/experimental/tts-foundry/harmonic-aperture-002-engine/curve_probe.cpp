// Native author regression: actual staged engine, not VST SDK/host execution.
#include <host_bridge.hpp>
#include <array>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <vector>
namespace ap=mhac::tts::aperture_engine;
void check(bool b,const char* what){if(!b)throw std::runtime_error(what);}
ap::SpectralState state(double c,double o){ap::SpectralState s;check(ap::encode_spectral({c,o},s),"encode");return s;}
void saved(const ap::HostBridge& h,double c,double o){ap::SpectralState s;check(h.save_state(s)&&s==state(c,o),"saved target");}
template<class T> bool curve(ap::HostBridge& h,T* l,T* r,unsigned n,ap::Queue c={},ap::Queue o={},ap::EventQueue e={},std::uint64_t* flags=nullptr){
#ifdef ORIGINAL
    return h.process(l,r,n,c,o,e,nullptr,flags);
#else
    return h.process(l,r,n,c,o,e,nullptr,flags,ap::AutomationMode::Linear);
#endif
}
template<class T,std::size_t N=256> struct Audio {
    std::array<T,N> l{},r{};
    bool exact(const Audio& a)const{return std::memcmp(l.data(),a.l.data(),sizeof(l))==0&&std::memcmp(r.data(),a.r.data(),sizeof(r))==0;}
    unsigned differences(const Audio& a)const{unsigned n=0;for(unsigned i=0;i<N;++i)n+=l[i]!=a.l[i]||r[i]!=a.r[i];return n;}
    double delta(const Audio& a)const{double m=0;for(unsigned i=0;i<N;++i)m=std::max({m,std::abs(double(l[i])-a.l[i]),std::abs(double(r[i])-a.r[i])});return m;}
};
std::array<ap::Event,8> notes(){std::array<ap::Event,8> a{};for(int i=0;i<8;++i)check(ap::translate_note(a[i],unsigned(i),ap::EventKind::On,i,i,48+i,.7),"note");return a;}
template<class T> void warm(ap::HostBridge& h,double rate){
    auto p=state(.25,.25);check(h.request_state(p.data(),p.size())&&h.prepare(rate,8192),"prepare");
    auto a=notes();Audio<T,8192> x;check(h.process(x.l.data(),x.r.data(),8192,{},{},{a.data(),unsigned(a.size())}),"warm voices");
}
struct Result {unsigned differentDense=0,differentSplit=0;double peak=0;};
template<class T> Result ramp(double rate){
    ap::HostBridge full,split,dense;warm<T>(full,rate);warm<T>(split,rate);warm<T>(dense,rate);
    Audio<T> x,y,z;ap::Point end{255,.75};std::array<ap::Point,256> d{};
    // Independent analytic dense target oracle for the dyadic ramp, previous sample = .25.
    for(unsigned i=0;i<d.size();++i)d[i]={i,.25+double(i+1)/512.};
    check(curve(full,x.l.data(),x.r.data(),256,{&end,1},{&end,1}),"whole sparse ramp");
    for(unsigned i=0;i<4;++i){ap::Point e{63,.25+double(i+1)/8.};check(curve(split,y.l.data()+64*i,y.r.data()+64*i,64,{&e,1},{&e,1}),"split sparse ramp");}
    check(dense.process(z.l.data(),z.r.data(),256,{d.data(),256},{d.data(),256}),"explicit dense ramp");
    saved(full,.75,.75);saved(split,.75,.75);saved(dense,.75,.75);
    Result r{x.differences(z),x.differences(y),x.delta(z)};
    check(std::any_of(z.l.begin(),z.l.end(),[](T v){return v!=T(0);}),"nonzero reference");
#ifndef ORIGINAL
    check(x.exact(z)&&x.exact(y),"sparse / dense / partition parity");
#endif
    return r;
}
template<class T> void recall_and_jumps(double rate){
    ap::HostBridge a,b;warm<T>(a,rate);warm<T>(b,rate);
    auto pending=state(.5,.125);check(a.request_state(pending.data(),pending.size())&&b.request_state(pending.data(),pending.size()),"recall pending");
    // Colour explicit sample zero overrides pending colour; last duplicate wins.
    // Opening has no zero point, so pending opening anchors at sample zero.
    const ap::Point c[]={{0,.125},{0,.25},{63,.75},{64,.125},{127,.125}};
    const ap::Point o[]={{64,.625},{128,.125}};
    std::array<ap::Point,256> dc{},doo{};
    for(unsigned i=0;i<256;++i){
        const double cv=i<=63?.25+.5*double(i)/63.:.125;
        const double ov=i<=64?.125+.5*double(i)/64.:i<=128?.625-.5*double(i-64)/64.:.125;
        dc[i]={i,cv};doo[i]={i,ov};
    }
    Audio<T> x,y;x.l.fill(T(.125));x.r.fill(T(-.125));auto sentinel=x;std::uint64_t flags=99;
    const ap::Point invalid[]={{64,.5},{32,.25}};
    check(!curve(a,x.l.data(),x.r.data(),256,{invalid,2},{o,2},{},&flags)&&x.exact(sentinel)&&flags==99,"bad queue atomic refusal");saved(a,.5,.125);
    ap::Point bad{256,.4};check(!curve(a,x.l.data(),x.r.data(),256,{&bad,1},{},{},&flags)&&x.exact(sentinel)&&flags==99,"end offset refusal");
    check(curve(a,x.l.data(),x.r.data(),256,{c,5},{o,2}),"recall + duplicate + jumps");
    check(b.process(y.l.data(),y.r.data(),256,{dc.data(),256},{doo.data(),256}),"dense recall oracle");
    check(x.exact(y),"recall/jump audio parity");saved(a,.125,.125);
    // Flush changes the implicit target without advancing engine time.
    ap::Point flush{0,.75};check(curve<T>(a,nullptr,nullptr,0,{&flush,1})&&b.process<T>(nullptr,nullptr,0,{&flush,1}),"flush");saved(a,.75,.125);
    ap::Point end{255,.25};for(unsigned i=0;i<256;++i)dc[i]={i,.75-double(i+1)/512.};
    check(curve(a,x.l.data(),x.r.data(),256,{&end,1})&&b.process(y.l.data(),y.r.data(),256,{dc.data(),256})&&x.exact(y),"post-flush implicit origin");
    saved(a,.25,.125);
}
#ifndef ORIGINAL
void timings(double rate){
    ap::HostBridge h;warm<float>(h,rate);Audio<float> x;std::vector<double> us;us.reserve(300);
    for(unsigned i=0;i<300;++i){ap::Point p{255,i%2?.25:.75};auto begin=std::chrono::steady_clock::now();check(curve(h,x.l.data(),x.r.data(),256,{&p,1},{&p,1}),"timing ramp");auto end=std::chrono::steady_clock::now();us.push_back(std::chrono::duration<double,std::micro>(end-begin).count());}
    std::sort(us.begin(),us.end());const double deadline=256e6/rate;std::cout<<"timing_rate "<<rate<<" p50_us "<<us[149]<<" p95_us "<<us[284]<<" max_us "<<us.back()<<" deadline_us "<<deadline<<" misses "<<std::count_if(us.begin(),us.end(),[&](double v){return v>deadline;})<<"/300\n";
}
#endif
int main(int argc,char** argv){try{unsigned dense=0,split=0;double peak=0;for(double rate:{8000.,16000.,44100.,48000.,96000.,192000.}){auto a=ramp<float>(rate),b=ramp<double>(rate);dense+=a.differentDense+b.differentDense;split+=a.differentSplit+b.differentSplit;peak=std::max({peak,a.peak,b.peak});}
    std::cout<<"sparse_dense_different_frames "<<dense<<"/3072\nsparse_partition_different_frames "<<split<<"/3072\nmax_abs_dense_delta "<<peak<<"\n";
#ifdef ORIGINAL
    (void)argc;(void)argv;
    check(dense==0&&split==0,"host curve depends on block partition / differs from dense oracle");
#else
    for(double rate:{8000.,16000.,44100.,48000.,96000.,192000.}){recall_and_jumps<float>(rate);recall_and_jumps<double>(rate);}
    std::cout<<"PASS 12 recall/jump/flush cases, two exact 256-frame renders each\n";
    if(argc==2&&std::string_view(argv[1])=="--timing"){timings(48000);timings(192000);}
#endif
    std::cout<<"PASS\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
