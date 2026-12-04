#include "spectral_state.hpp"
#include <array>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <new>
#include <limits>
using namespace mhac::tts;
using namespace mhac::tts::foundry3;
using namespace mhac::tts::aperture_engine;
static thread_local bool observed=false;
static thread_local unsigned allocations=0;
void* operator new(std::size_t n){if(observed)++allocations;if(void* p=std::malloc(n?n:1))return p;throw std::bad_alloc();}
void* operator new[](std::size_t n){return ::operator new(n);}
void operator delete(void* p) noexcept{std::free(p);}
void operator delete[](void* p) noexcept{std::free(p);}
void operator delete(void* p,std::size_t) noexcept{std::free(p);}
void operator delete[](void* p,std::size_t) noexcept{std::free(p);}
void* operator new(std::size_t n,std::align_val_t a){if(observed)++allocations;auto k=static_cast<std::size_t>(a);if(n>std::numeric_limits<std::size_t>::max()-k)throw std::bad_alloc();if(void* p=std::aligned_alloc(k,((n?n:1)+k-1)/k*k))return p;throw std::bad_alloc();}
void* operator new[](std::size_t n,std::align_val_t a){return ::operator new(n,a);}
void operator delete(void* p,std::align_val_t) noexcept{std::free(p);}
void operator delete[](void* p,std::align_val_t) noexcept{std::free(p);}
void operator delete(void* p,std::size_t,std::align_val_t) noexcept{std::free(p);}
void operator delete[](void* p,std::size_t,std::align_val_t) noexcept{std::free(p);}
void check(bool b){if(!b){std::cerr<<"FAIL planar probe\n";std::exit(1);}}
template<class T> bool exact(T a,T b){return std::memcmp(&a,&b,sizeof(T))==0;}
Score score(){Score s{};s.count=8;for(unsigned i=0;i<8;++i){s.lanes[i].phrase=make_phrase_document("air and glass",1,PhrasePlaybackMode::Loop);s.lanes[i].patch.pan=-.8+1.6*i/7.;}return s;}
template<class T> unsigned run(double sr){
    Performance a,b;check(a.adopt_stopped(score(),sr)&&b.adopt_stopped(score(),sr));
    std::array<Event,10> e{};for(unsigned i=0;i<8;++i)e[i]={13,EventKind::On,{int(i),0,std::uint8_t(48+i),false},i,.7,0,17.*i};
    e[8]={127,EventKind::Pressure,{7,0,55,false},0,.8};e[9]={4095,EventKind::AllOff};
    std::array<Point,8192> c{},o{};for(unsigned i=0;i<c.size();++i){c[i]={i,double(i%97)/96};o[i]={i,double(i%113)/112};}
    std::array<Stereo,8192> ref{};std::array<T,8193> l{},r{};l.back()=T(3);r.back()=T(4);EventReport x{},y{};std::uint64_t flags=99;
    check(a.render(ref.data(),8192,{c.data(),8192},{o.data(),8192},{e.data(),10},&x));
    observed=true;bool ok=b.render_planar(l.data(),r.data(),8192,{c.data(),8192},{o.data(),8192},{e.data(),10},&y,&flags);observed=false;
    check(ok&&flags==0&&x.accepted==y.accepted&&x.refused==y.refused&&x.pressure_voices==y.pressure_voices&&l.back()==3&&r.back()==4);
    for(unsigned i=0;i<8192;++i){check(exact(l[i],static_cast<T>(ref[i].l))&&exact(r[i],static_cast<T>(ref[i].r)));check(std::isfinite(l[i])&&std::isfinite(r[i]));}
    // Invalid queue and overlapping buffers must leave engine, outputs and receipt untouched.
    auto before=b.colour();Point bad{2,1},valid{0,.42};flags=99;y={91,92,93};l[0]=3;r[0]=4;
    check(!b.render_planar(l.data(),r.data(),2,{&bad,1},{&valid,1},{},&y,&flags));
    check(!b.render_planar(l.data(),l.data()+1,2,{&valid,1},{},{},&y,&flags));
    check(!b.render_planar(l.data(),static_cast<T*>(nullptr),2,{&valid,1},{},{},&y,&flags));
    check(flags==99&&y.accepted==91&&l[0]==3&&r[0]==4&&b.colour()==before);
    check(a.render(ref.data(),128)&&b.render_planar(l.data(),r.data(),128));for(unsigned i=0;i<128;++i)check(exact(l[i],static_cast<T>(ref[i].l))&&exact(r[i],static_cast<T>(ref[i].r)));
    b.reset();observed=true;ok=b.render_planar<T>(nullptr,nullptr,0,{&valid,1},{},{},&y,&flags);observed=false;check(ok&&flags==3&&b.colour()==.42);
    observed=true;ok=b.render_planar(l.data(),r.data(),8192,{},{},{},&y,&flags);observed=false;check(ok&&flags==3);for(unsigned i=0;i<8192;++i)check(l[i]==0&&r[i]==0);
    SpectralState state;observed=true;ok=capture_spectral(b,state)&&recall_spectral(b,state.data(),state.size());observed=false;check(ok);
    return 8320;
}
int main(){unsigned frames=0;for(double sr:{8000.,16000.,44100.,48000.,96000.,192000.}){frames+=run<float>(sr);frames+=run<double>(sr);}check(allocations==0);std::cout<<"exact_planar_frames "<<frames<<"\nobserved_cpp_allocations "<<allocations<<"\nPASS\n";}
