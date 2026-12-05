#include "host_bridge.hpp"
#include <chrono>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <limits>
#include <cstring>
namespace ap=mhac::tts::aperture_engine;
namespace f=mhac::tts::foundry3;
void require(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
template<class T> void trial(double rate){
    auto score=std::make_unique<f::Score>(ap::audition_score(1));
    auto compiled=std::make_unique<f::CompiledScore>();
    require(f::compile_score(*score,rate,*compiled)&&compiled->sampleRate==rate,"exact clock");
    for(unsigned i=0;i<score->count;++i)for(unsigned j=0;j<compiled->lanes[i].count;++j){
        auto expected=std::max(1.,std::round(score->lanes[i].phrase.performance[j].durationMs*rate/1000/score->lanes[i].patch.rate));
        require(compiled->lanes[i].units[j].frames==expected,"duration clock");
        for(const auto& c:compiled->lanes[i].units[j].resonators)require(std::hypot(c.c,c.s)<1&&c.g>0,"stable pole");
    }
    auto a=std::make_unique<ap::HostBridge>(), b=std::make_unique<ap::HostBridge>();
    ap::SpectralState state{},saved{};require(ap::encode_spectral({.75,.25},state),"state encode");
    for(auto* p:{a.get(),b.get()})require(p->request_state(state.data(),state.size())&&p->prepare(rate,256),"prepare exact rate");
    std::array<T,256> l{},r{},x{},y{};std::array<ap::Event,8> notes{};
    for(int i=0;i<8;++i)require(ap::translate_note(notes[i],0,ap::EventKind::On,i,i,36+i,.9),"note");
    unsigned frames=static_cast<unsigned>(std::ceil(rate*.05));double peak=0;std::uint64_t hash=14695981039346656037ull;double worst=0;
    for(unsigned offset=0;offset<frames;){unsigned n=std::min(256u,frames-offset);ap::EventQueue events=offset?ap::EventQueue{}:ap::EventQueue{notes.data(),8};
        auto begin=std::chrono::steady_clock::now();require(a->process(l.data(),r.data(),n,{},{},events),"render");
        worst=std::max(worst,std::chrono::duration<double>(std::chrono::steady_clock::now()-begin).count()*rate/n);
        unsigned first=n/2;if(first){require(b->process(x.data(),y.data(),first,{},{},events),"split first");events={};}
        require(b->process(x.data()+first,y.data()+first,n-first,{},{},events),"split second");
        require(!std::memcmp(l.data(),x.data(),n*sizeof(T))&&!std::memcmp(r.data(),y.data(),n*sizeof(T)),"partition parity");
        for(unsigned i=0;i<n;++i)for(T v:{l[i],r[i]}){require(std::isfinite(v)&&std::abs(v)<=1,"bounded finite audio");peak=std::max(peak,std::abs(double(v)));unsigned char bytes[sizeof(T)];std::memcpy(bytes,&v,sizeof(T));for(auto byte:bytes){hash^=byte;hash*=1099511628211ull;}}
        offset+=n;
    }
    require(peak>0,"nonzero audio");require(a->save_state(saved)&&saved==state,"state roundtrip");
    for(int i=0;i<8;++i)require(ap::translate_note(notes[i],0,ap::EventKind::Off,i,i,36+i,0),"off");
    const unsigned tail=static_cast<unsigned>(std::ceil(rate*.024))+256;
    for(unsigned offset=0;offset<tail;){unsigned n=std::min(256u,tail-offset);require(a->process(l.data(),r.data(),n,{},{},offset?ap::EventQueue{}:ap::EventQueue{notes.data(),8}),"release");offset+=n;}
    std::uint64_t flags=0;require(a->process(l.data(),r.data(),256,{},{},{},nullptr,&flags)&&flags==3,"release silence");
    a->stop_processing();require(a->save_state(saved)&&saved==state,"stop state");
    std::cout<<"rate="<<rate<<" bits="<<sizeof(T)*8<<" frames="<<frames<<" peak="<<peak<<" hash="<<std::hex<<hash<<std::dec<<" worst_deadline_ratio="<<worst<<'\n';
}
int main(){try{
    for(double r:{8000.,44100.,48000.,192000.}){trial<float>(r);trial<double>(r);}
#ifndef BASELINE
    for(double r:{1000.,1234.568,384000.,1234567.8,1250000.}){trial<float>(r);trial<double>(r);}
    auto h=std::make_unique<ap::HostBridge>();ap::SpectralState s{},after{};require(ap::encode_spectral({.4,.8},s)&&h->request_state(s.data(),s.size()),"pending");
    for(double r:{-1.,0.,999.999,1250000.001,std::numeric_limits<double>::infinity(),std::numeric_limits<double>::quiet_NaN()})require(!h->prepare(r,256)&&h->save_state(after)&&after==s,"invalid rate refusal");
#endif
    std::cout<<"PASS\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
