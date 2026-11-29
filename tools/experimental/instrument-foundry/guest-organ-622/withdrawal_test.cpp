// Refs #622/#461: pressure withdraws a local countervoice, not its quotation.
#include "control.hpp"
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
using guest::Frame;
using guest::control::Engine;
static void check(bool b,const char* why){if(!b)throw std::runtime_error(why);}
static void patch(Engine& e,int mode){e.parameter(4,1);e.parameter(5,.75);e.parameter(7,mode!=0);e.parameter(8,mode==2);e.parameter(9,mode==3);}
static bool equal(Frame a,Frame b){return a.base==b.base&&a.counter==b.counter&&a.left==b.left&&a.right==b.right;}
static std::vector<Frame> run(int sr,int block,int mode,bool express){
    Engine a,b,c,ref;
    for(auto* e:{&a,&b,&c,&ref}){check(e->prepare(sr),"prepare");patch(*e,mode);}
    check(a.on(1,48,0,.8)&&a.on(2,55,0,.7)&&b.on(1,48,0,.8)&&c.on(2,55,0,.7)&&ref.on(1,48,0,.8),"notes");
    std::vector<Frame> out;out.reserve(2u*unsigned(sr));double energy=0;
    for(int start=0;start<2*sr;start+=block)for(int i=start;i<std::min(start+block,2*sr);++i){
        if(i==sr/10&&express){check(a.pressure(1,1)&&b.pressure(1,1),"pressure onset");check(!a.pressure(99,1)&&!a.pressure(2,-1)&&!a.pressure(2,2)&&!a.pressure(2,std::numeric_limits<double>::quiet_NaN()),"invalid pressure");}
        if(i==sr&&express){check(a.pressure(1,0)&&b.pressure(1,0),"pressure release");}
        if(i==sr*3/2){for(auto* e:{&a,&b,&ref})e->off(1);a.off(2);c.off(2);check(!a.pressure(1,1),"released ID");}
        const auto x=a.tick(),y=b.tick(),z=c.tick(),r=ref.tick();
        check(x.base==y.base+z.base&&x.counter==y.counter+z.counter,"note isolation");
        check(y.base==r.base,"base invariance");
        if(i<sr/10||!express||mode==0||i>sr+sr/100)check(equal(y,r),"unchanged/restored voice");
        if(express&&i>sr/2&&i<sr){check(y.counter==0,"withdrawal silence");energy+=r.counter*r.counter;}
        if(i>sr*17/10)check(equal(x,Frame{}),"tail silence");
        check(std::isfinite(x.right)&&std::abs(x.right)<=.52,"output bound");out.push_back(x);
    }
    if(express&&mode!=0)check(energy>0,"nonvacuous withdrawal");
    a.reset();patch(a,mode);check(a.on(1,48,0,.8),"reused ID");
    ref.reset();patch(ref,mode);check(ref.on(1,48,0,.8),"reference reuse");
    for(int i=0;i<sr/2;++i)check(equal(a.tick(),ref.tick()),"pressure reset");
    return out;
}
static void wav(const char* path,const std::vector<Frame>& audio){
    std::ofstream f(path,std::ios::binary);check(bool(f),"wav open");
    auto le=[&](unsigned v,unsigned width){for(unsigned i=0;i<width;++i)f.put(char((v>>(8*i))&255));};
    const unsigned bytes=unsigned(audio.size()*4);f.write("RIFF",4);le(36+bytes,4);f.write("WAVEfmt ",8);le(16,4);le(1,2);le(2,2);le(48000,4);le(192000,4);le(4,2);le(16,2);f.write("data",4);le(bytes,4);
    for(auto v:audio)for(double x:{v.left,v.right})le(unsigned(std::lround(x*32767)),2);
    check(bool(f),"wav write");
}
int main(int argc,char** argv){try{
    unsigned cases=0;
    for(int sr:{44100,48000,96000})for(int mode=0;mode<4;++mode)for(bool express:{false,true}){
        auto a=run(sr,1,mode,express);
        for(int block:{257,1024}){auto b=run(sr,block,mode,express);check(a.size()==b.size(),"size");for(size_t i=0;i<a.size();++i)check(equal(a[i],b[i]),"partition");}
        if(argc==2&&sr==48000&&mode==3){const std::string path=std::string(argv[1])+(express?"/withdrawal.wav":"/baseline.wav");wav(path.c_str(),a);}
        ++cases;
    }
    std::cout<<"GUEST_WITHDRAWAL_PASS cases="<<cases<<" renders="<<cases*3<<'\n';return 0;
}catch(const std::exception& e){std::cerr<<"GUEST_WITHDRAWAL_FAIL "<<e.what()<<'\n';return 1;}}
