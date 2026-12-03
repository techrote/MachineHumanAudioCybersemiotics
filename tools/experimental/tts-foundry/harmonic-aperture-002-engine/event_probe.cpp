#include "performance.hpp"
#include <array>
#include <cmath>
#include <cstring>
#include <cstdlib>
#include <iostream>
#include <limits>
using namespace mhac::tts;
using namespace mhac::tts::foundry3;
using namespace mhac::tts::aperture_engine;
void check(bool b){if(!b){std::cerr<<"FAIL event probe\n";std::exit(1);}}
bool exact(Stereo a,Stereo b){return std::memcmp(&a.l,&b.l,8)==0&&std::memcmp(&a.r,&b.r,8)==0;}
Score score(){Score s{};s.count=8;for(unsigned i=0;i<8;++i){s.lanes[i].phrase=make_phrase_document("air and glass",1,PhrasePlaybackMode::Loop);s.lanes[i].patch.pan=-.8+1.6*i/7.;}return s;}
int main(){
    unsigned long long frames=0;
    for(double sr:{8000.,16000.,44100.,48000.,96000.,192000.}){
        Performance a,b;AperturePolyphoneme ref;check(a.adopt_stopped(score(),sr)&&b.adopt_stopped(score(),sr)&&ref.adopt_stopped(score(),sr));
        std::array<Event,16> es{};for(unsigned i=0;i<10;++i)es[i]={13,EventKind::On,{int(i),0,std::uint8_t(48+i),false},i%8,.7,0,17.*i};
        es[10]={31,EventKind::Pressure,{9,0,57,false},0,.8};
        es[11]={31,EventKind::Off,{0,0,48,false}};
        es[12]={127,EventKind::Off,{9,0,57,false}};
        es[13]={127,EventKind::On,{9,0,57,false},1,.6};
        es[14]={255,EventKind::On,{9,0,57,false},1,0};
        es[15]={511,EventKind::AllOff};
        Point c[]={{13,1},{127,.3}},o[]={{13,.2},{127,.8}};
        std::array<Stereo,4096> x{},y{};EventReport r{};check(a.render(x.data(),x.size(),{c,2},{o,2},{es.data(),es.size()},&r));
        check(r.accepted==15&&r.refused==1&&r.pressure_voices==1);
        unsigned ei=0;for(unsigned f=0;f<x.size();++f){
            if(f==13)check(ref.set_aperture(1,.2));if(f==127)check(ref.set_aperture(.3,.8));
            while(ei<es.size()&&es[ei].offset==f){auto e=es[ei++];switch(e.kind){case EventKind::On:check(ref.note_on(e.key,e.lane,e.value,e.elapsed,e.cents));break;case EventKind::Off:check(ref.note_off(e.key)==(e.key.id!=0));break;case EventKind::Pressure:check(ref.note_pressure(e.key,e.value)==1);break;case EventKind::AllOff:ref.all_notes_off();break;}}
            check(exact(x[f],ref.tick()));if(f<13)check(exact(x[f],{}));
        }
        unsigned accepted=0,refused=0,pressure=0;
        for(unsigned base=0;base<x.size();base+=127){unsigned n=std::min<unsigned>(127,x.size()-base);Event ep[16];Point cp[2],op[2];unsigned ne=0,nc=0,no=0;for(auto e:es)if(e.offset>=base&&e.offset<base+n){e.offset-=base;ep[ne++]=e;}for(auto p:c)if(p.offset>=base&&p.offset<base+n)cp[nc++]={p.offset-base,p.value};for(auto p:o)if(p.offset>=base&&p.offset<base+n)op[no++]={p.offset-base,p.value};check(b.render(y.data()+base,n,{cp,nc},{op,no},{ep,ne},&r));accepted+=r.accepted;refused+=r.refused;pressure+=r.pressure_voices;}
        check(accepted==15&&refused==1&&pressure==1);for(unsigned f=0;f<x.size();++f)check(exact(x[f],y[f]));frames+=x.size();
        // Reject entire block before any valid earlier event or control is applied.
        Event bad[2]={{0,EventKind::On,{30,0,60,false},0,.9},{1,EventKind::On,{31,0,61,false},0,std::numeric_limits<double>::quiet_NaN()}};Point p{0,.99};Stereo sentinel[2]={{3,4},{5,6}};r={91,92,93};
        check(!a.render(sentinel,2,{&p,1},{},{bad,2},&r));check(exact(sentinel[0],{3,4})&&exact(sentinel[1],{5,6})&&r.accepted==91&&r.refused==92&&r.pressure_voices==93&&a.colour()==.3);
        check(!a.render(nullptr,0,{&p,1},{},{bad,1},&r));
        bad[1]={0,static_cast<EventKind>(255)};check(!a.render(sentinel,2,{},{},{bad,2}));
        check(!a.render(sentinel,2,{},{},{nullptr,1}));check(!a.render(sentinel,2,{},{},{bad,8193}));
        check(a.render(x.data(),256)&&b.render(y.data(),256));for(unsigned f=0;f<256;++f)check(exact(x[f],y[f]));
        // All-off release is finite; maximum queue accepted and explicitly counted.
        check(a.render(x.data(),4096));check(a.active()==0);std::array<Event,8192> max{};for(auto& e:max)e={0,EventKind::AllOff};check(a.render(x.data(),1,{},{},{max.data(),max.size()},&r)&&r.accepted==8192&&r.refused==0);
    }
    std::cout<<"exact_engine_frames "<<frames<<"\nPASS\n";
}
