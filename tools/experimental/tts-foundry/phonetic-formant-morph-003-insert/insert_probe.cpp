#include "formant_core.hpp"
#include "insert.hpp"
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
using Frame=std::array<float,2>;
using Insert=mhac::MorphInsert<mhac::Morph>;
void check(bool v){if(!v)throw std::runtime_error("assertion failed");}
bool same(Frame a,Frame b){return std::memcmp(a.data(),b.data(),sizeof(a))==0;}
mhac::InsertControls controls(int i){return {i>=123&&i<14000,.5-.5*std::cos(i*.001),.85,3.};}
void tests(){
    for(double sr:{16000.,44100.,48000.,96000.,192000.}){
        Insert a,b;check(a.prepare(sr)&&b.prepare(sr));
        const Frame special{-0.f,std::numeric_limits<float>::quiet_NaN()};
        check(same(a.tick(special,{}),special));
        check(same(a.tick({2.f,-3.f},{}),{2.f,-3.f}));
        check(!a.prepare(0));
        const unsigned fade=a.transitionSamples();
        check(fade==unsigned(std::ceil(.012*sr)));
        for(unsigned i=0;i<fade;++i) a.tick({.2f,0},{true,.2,.8,4.});
        check(!a.bypassed());
        for(unsigned i=1;i<fade;++i){a.tick({.2f,0},{});check(!a.bypassed());}
        check(same(a.tick(special,{}),special)&&a.bypassed());
        a.reset();b.reset();
        std::vector<Frame> reference;
        for(int i=0;i<20000;++i){Frame x{float(.6*std::sin(i*.07)),0};auto y=a.tick(x,controls(i));check(std::isfinite(y[0])&&std::abs(y[0])<=1&&y[1]==0);reference.push_back(y);}
        for(int base=0;base<20000;base+=137)for(int i=base;i<std::min(base+137,20000);++i){Frame x{float(.6*std::sin(i*.07)),0};check(same(b.tick(x,controls(i)),reference[i]));}
        check(a.bypassed()&&b.bypassed());
        auto y=a.tick({INFINITY,NAN},{true,NAN,NAN,NAN});check(std::isfinite(y[0])&&std::isfinite(y[1]));
        a.reset();b.reset();
        double e1=0,e4=0;for(int i=0;i<int(sr);++i){Frame x{float(.1*std::sin(2*mhac::pi*800*i/sr)),0};auto u=a.tick(x,{true,0,1,1}),v=b.tick(x,{true,0,1,4});if(i>sr/2){e1+=u[0]*u[0];e4+=v[0]*v[0];}}
        check(e4/e1>15.9&&e4/e1<16.1);
        std::cerr<<sr<<" Hz PASS fade="<<fade<<" gain energy ratio="<<e4/e1<<'\n';
    }
}
int main(int argc,char** argv){
    try{tests();if(argc==1)return 0;if(argc!=3)return 2;
        if(std::string(argv[2])!="on"&&std::string(argv[2])!="off")return 2;
#ifdef _WIN32
        check(_setmode(_fileno(stdout),_O_BINARY)!=-1);
#endif
        std::ifstream in(argv[1],std::ios::binary); auto& out=std::cout;
        check(bool(in)&&bool(out)); Insert a;check(a.prepare(48000));Frame x{};std::uint64_t i=0;const bool enabled=std::string(argv[2])=="on";
        while(in.read(reinterpret_cast<char*>(x.data()),sizeof(x))){double t=double(i++)/48000;auto y=a.tick(x,{enabled,.5-.5*std::cos(2*mhac::pi*.4*t),.85,3.});out.write(reinterpret_cast<const char*>(y.data()),sizeof(y));check(bool(out));}
        check(in.eof()&&!in.bad()&&in.gcount()==0);out.flush();check(bool(out));std::cerr<<"render frames="<<i<<'\n';
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
