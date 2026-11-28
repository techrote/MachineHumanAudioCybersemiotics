#include "axis_host.hpp"
#include <cstdlib>
#include <iostream>
#include <vector>
#include <thread>
namespace a=mhac::counterfactual::axis;
using mhac::counterfactual::Stereo;
static void require(bool b,const char* m){if(!b){std::cerr<<m<<'\n';std::exit(1);}}
template<class T> static std::vector<Stereo> render(unsigned rate,unsigned mode,unsigned block){
    a::Host h;a::Config cfg;cfg.wet=1000;require(h.request(a::encode(cfg))&&h.prepare(rate),"prepare");
    std::vector<Stereo> out(2*rate);
    for(unsigned start=0;start<out.size();start+=block){h.begin();for(unsigned i=start;i<std::min(start+block,unsigned(out.size()));++i){
        if(i==rate){if(mode&1)h.parameter(a::EraseMid,1);if(mode&2)h.parameter(a::EraseSide,1);}
        if(i==rate+1){h.parameter(a::EraseMid,0);h.parameter(a::EraseSide,0);}
        const double m=i<rate/2?.45*std::sin(6.283185307179586*220*i/rate):0,s=i<rate/2?.45*std::sin(6.283185307179586*330*i/rate):0;
        T l=static_cast<T>(m+s),r=static_cast<T>(m-s);h.frame(l,r);require(std::isfinite(l)&&std::isfinite(r)&&std::abs(l)<=1&&std::abs(r)<=1,"bounds");out[i]={double(l),double(r)};
    }h.end();}require(h.save()==a::encode(cfg),"pulse not serialized");return out;
}
template<class T> static void matrix(){for(unsigned rate:{44100u,48000u,96000u}){auto base=render<T>(rate,0,1);for(unsigned mode=0;mode<4;++mode){auto x=render<T>(rate,mode,257),y=render<T>(rate,mode,1024);double em=0,es=0;for(unsigned i=0;i<x.size();++i){require(x[i].left==y[i].left&&x[i].right==y[i].right,"partition");if(i<rate)require(x[i].left==base[i].left&&x[i].right==base[i].right,"prefix");if(i>=rate+rate/4){const auto m=x[i].left+x[i].right,s=x[i].left-x[i].right;require(std::abs(m-((mode&1)?0:base[i].left+base[i].right))<2e-7,"mid oracle");require(std::abs(s-((mode&2)?0:base[i].left-base[i].right))<2e-7,"side oracle");em+=m*m;es+=s*s;}}require((em>0)==!(mode&1)&&(es>0)==!(mode&2),"nontrivial tail");}}}
static void restoreVisibility(){
    a::Host h;require(h.prepare(48000),"visibility prepare");
    a::Config base, next, newer; base.wet=100;next.wet=900;newer.wet=300;
    const auto pa=a::encode(base),pb=a::encode(next),pc=a::encode(newer);
    auto automated=next;automated.wet=600;const auto pd=a::encode(automated);
    for(unsigned i=0;i<1000;++i){
        require(h.request(pa),"initial restore");h.begin();h.end();
        require(h.save()==pa&&h.request(pb)&&h.save()==pb,"pending restore");
        std::atomic<unsigned> phase{0};
        std::thread audio([&]{
            h.begin();h.parameter(a::Wet,.6);phase.store(1);
            while(phase.load()!=2)std::this_thread::yield();
            double l=.1,r=-.2;h.frame(l,r);h.end();
        });
        while(phase.load()!=1)std::this_thread::yield();
        require(h.save()==pb,"in-flight restore visibility");
        if(i%3==1)require(h.request(pc)&&h.save()==pc,"newer restore");
        if(i%3==2)require(h.request(pb)&&h.save()==pb,"identical newer restore");
        phase.store(2);audio.join();
        const auto expected=i%3==0?pd:(i%3==1?pc:pb);
        require(h.save()==expected,"completion precedence");
        h.begin();h.end();require(h.save()==expected,"next admission");
    }
    std::cout<<"AXIS_RESTORE_VISIBILITY_PASS cases=1000\n";
}
int main(){restoreVisibility();a::Config c;for(unsigned id=0;id<a::EraseMid;++id){for(unsigned n=0;n<=1000;++n){auto v=c;require(a::change(v,id,n/1000.0),"parameter");a::Config restored;require(a::decode(a::encode(v),restored)&&a::pack(restored)==a::pack(v),"roundtrip");}}a::Host h;auto s=a::encode(c);require(h.request(s)&&h.save()==s&&h.prepare(48000),"mailbox");auto bad=s;bad[11]|=128;require(!h.request(bad)&&h.save()==s,"reserved bit");bad=s;bad[0]='X';require(!h.request(bad),"magic");require(!h.parameter(a::Wet,std::numeric_limits<double>::quiet_NaN()),"nonfinite parameter");h.begin();h.parameter(a::Bypass,1);h.end();for(unsigned i=0;i<240;++i){double l=.2,r=-.4;h.frame(l,r);}double l=.2,r=-.4;h.frame(l,r);require(l==.2&&r==-.4,"bypass");h.reset();l=r=0;h.frame(l,r);require(l==0&&r==0,"reset");matrix<float>();matrix<double>();std::cout<<"AXIS_HOST_PASS cases=24 partitions=2 state=10010\n";}
