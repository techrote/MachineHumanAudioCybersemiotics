#include "performance.hpp"
#include <array>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <vector>
using namespace mhac::tts;
using namespace mhac::tts::foundry3;
using namespace mhac::tts::aperture_engine;
void require(bool x,const char* m){if(!x){std::cerr<<"FAIL "<<m<<'\n';std::exit(1);}}
Score score(){Score s{};s.count=8;const char* words[]={"a mouth of light","signal becomes song","air and glass","echo returns","a shape of air","the word grows","sound poetry","turn into song"};for(unsigned i=0;i<8;++i){auto& l=s.lanes[i];l.phrase=make_phrase_document(words[i],1,PhrasePlaybackMode::Loop);l.patch.pan=-.85+1.7*i/7.;l.patch.excitation=i==7?Excitation::Breath:Excitation::Hybrid;l.delayMs=i*23;}return s;}
template<class E> void start(E& e,double sr){require(e.adopt_stopped(score(),sr),"adopt");for(unsigned i=0;i<8;++i)require(e.note_on({int(i),0,std::uint8_t(48+3*i),false},i,.75,0,17.*i),"note");}
bool exact(Stereo a,Stereo b){return std::memcmp(&a.l,&b.l,8)==0&&std::memcmp(&a.r,&b.r,8)==0;}
int main(int argc,char**argv){
    for(double sr:{8000.,16000.,44100.,48000.,96000.,192000.}){
        Performance a,b;AperturePolyphoneme oracle;start(a,sr);start(b,sr);start(oracle,sr);
        const Point c[]={{0,.2},{0,.8},{97,.5},{211,1},{4095,0}},o[]={{0,.1},{97,.9},{98,.2},{211,.7},{4095,.5}};
        std::array<Stereo,4096> x{},y{};require(a.render(x.data(),x.size(),{c,5},{o,5}),"whole");
        double colour=0,opening=.5;unsigned ci=0,oi=0;
        for(unsigned f=0;f<x.size();++f){bool change=false;while(ci<5&&c[ci].offset==f){colour=c[ci++].value;change=true;}while(oi<5&&o[oi].offset==f){opening=o[oi++].value;change=true;}if(change)require(oracle.set_aperture(colour,opening),"oracle controls");require(exact(x[f],oracle.tick()),"direct oracle");require(std::isfinite(x[f].l)&&std::isfinite(x[f].r)&&std::abs(x[f].l)<=1&&std::abs(x[f].r)<=1,"bounded");}
        for(unsigned base=0;base<x.size();base+=127){unsigned n=std::min<unsigned>(127,x.size()-base);Point cp[5],op[5];unsigned nc=0,no=0;for(auto p:c)if(p.offset>=base&&p.offset<base+n)cp[nc++]={p.offset-base,p.value};for(auto p:o)if(p.offset>=base&&p.offset<base+n)op[no++]={p.offset-base,p.value};require(b.render(y.data()+base,n,{cp,nc},{op,no}),"partition");}
        for(unsigned f=0;f<x.size();++f)require(exact(x[f],y[f]),"partition parity");
        Point bad[]={{0,.3},{3,std::numeric_limits<double>::quiet_NaN()}},late[]={{4,.7}},unsorted[]={{2,.1},{1,.2}};Stereo sentinel[4]={{3,4},{3,4},{3,4},{3,4}};
        require(!a.render(sentinel,4,{bad,2})&&!a.render(sentinel,4,{late,1})&&!a.render(sentinel,4,{unsorted,2})&&!a.render(sentinel,4,{nullptr,1})&&!a.render(sentinel,4,{bad,8193}),"refuse queues");
        for(auto v:sentinel)require(exact(v,{3,4}),"untouched output");require(a.colour()==0&&a.opening()==.5,"untouched targets");
        Point flush{0,.6};require(a.render(nullptr,0,{&flush,1})&&b.render(nullptr,0,{&flush,1}),"flush");require(oracle.set_aperture(.6,.5),"oracle flush");
        require(a.render(x.data(),256)&&b.render(y.data(),256),"after flush");for(unsigned i=0;i<256;++i)require(exact(x[i],y[i])&&exact(x[i],oracle.tick()),"no rejected/flush time advancement");
        a.reset();require(a.colour()==0&&a.opening()==.5&&a.active()==0,"reset");require(a.render(x.data(),1)&&exact(x[0],{}),"reset silence");
        std::cout<<"rate "<<sr<<" direct_and_partition_exact 4096 invalid_and_flush_pass\n";
    }
    Performance e;start(e,48000);std::array<Stereo,256> audio{};std::array<Point,256> c{},o{};double worst=0,total=0;unsigned blocks=0;std::ofstream file;if(argc>1)file.open(argv[1],std::ios::binary);
    for(unsigned base=0;base<288000;base+=256){unsigned n=std::min(256u,288000-base);if(base==264192)e.all_notes_off();for(unsigned i=0;i<n;++i){double t=(base+i)/48000.;c[i]={i,.5+.5*std::sin(tau*.7*t)};o[i]={i,.5+.48*std::sin(tau*.37*t)};}auto t=std::chrono::steady_clock::now();require(e.render(audio.data(),n,{c.data(),n},{o.data(),n}),"dense automation");double us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-t).count();total+=us;worst=std::max(worst,us);++blocks;for(unsigned i=0;i<n;++i){require(std::isfinite(audio[i].l)&&std::isfinite(audio[i].r)&&std::abs(audio[i].l)<=1&&std::abs(audio[i].r)<=1,"dense bounded");if(argc>1){file.write(reinterpret_cast<const char*>(&audio[i].l),8);file.write(reinterpret_cast<const char*>(&audio[i].r),8);}}}
    require(e.active()==0,"final silence");if(argc>1)require(file.good(),"audio write");std::cout<<"dense_frames 288000 blocks "<<blocks<<" mean_us "<<total/blocks<<" worst_us "<<worst<<"\nPASS\n";
}
