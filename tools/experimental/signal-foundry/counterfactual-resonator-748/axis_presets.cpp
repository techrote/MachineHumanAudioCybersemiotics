#include "axis_host.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
namespace a=mhac::counterfactual::axis;
namespace fs=std::filesystem;
using Bytes=std::vector<std::uint8_t>;
static void need(bool x,const char* msg){if(!x)throw std::runtime_error(msg);}
static void append(Bytes& b,const char* s){while(*s)b.push_back(static_cast<std::uint8_t>(*s++));}
static void le(Bytes& b,std::uint64_t n,unsigned count){for(unsigned i=0;i<count;++i)b.push_back(static_cast<std::uint8_t>(n>>(8*i)));}
static Bytes wrap(const a::State& s){Bytes b;append(b,"VST3");le(b,1,4);append(b,"BA382D3588BA4CE49F2AC29CE1ADEF4E");le(b,60,8);b.insert(b.end(),s.begin(),s.end());append(b,"List");le(b,1,4);append(b,"Comp");le(b,48,8);le(b,12,8);need(b.size()==88,"container size");return b;}
struct Patch{const char* name;unsigned mh,sh,mg,sg,mm,sm,mp,sp,wet;};
static constexpr Patch patches[]={
    {"01 Persistent Fifth",220,330,500,500,1,1,1000,1000,700},
    {"02 Octave Hall",110,440,700,350,1,1,1000,1000,850},
    {"03 Residual Veil",330,660,550,450,2,2,0,1000,500},
    {"04 Centre Anchor",220,330,750,0,1,1,1000,1000,850},
    {"05 Side Lattice",220,330,0,700,1,1,1000,1000,850},
    {"06 Reference Split",440,220,600,600,0,1,0,1000,600}};
int main(int argc,char** argv){try{
    need(argc==1||argc==2,"usage: axis_presets [output-dir]");
    if(argc==2)fs::create_directories(argv[1]);
    std::vector<std::vector<double>> renders;
    for(const auto& p:patches){a::Config c;
        c.mid.hz=static_cast<std::uint16_t>(p.mh);c.side.hz=static_cast<std::uint16_t>(p.sh);
        c.mid.gain=static_cast<std::uint16_t>(p.mg);c.side.gain=static_cast<std::uint16_t>(p.sg);
        c.mid.monitor=static_cast<std::uint8_t>(p.mm);c.side.monitor=static_cast<std::uint8_t>(p.sm);
        c.mid.peakMix=static_cast<std::uint16_t>(p.mp);c.side.peakMix=static_cast<std::uint16_t>(p.sp);c.wet=p.wet;
        need(a::validConfig(c),"patch validity");auto state=a::encode(c);auto bytes=wrap(state);
        a::State recovered{};std::copy_n(bytes.begin()+48,12,recovered.begin());a::Config decoded;
        need(a::decode(recovered,decoded)&&a::encode(decoded)==state,"state recovery");
        a::Host h;need(h.request(recovered)&&h.prepare(48000),"native import");h.reset();std::vector<double> audio;
        for(unsigned start=0;start<48000;start+=257){h.begin();for(unsigned i=start;i<std::min(48000u,start+257);++i){
            double t=6.283185307179586*i/48000,m=i<24000?.4*std::sin(220*t):0,s=i<24000?.3*std::sin(330*t):0;
            double l=m+s,r=m-s;h.frame(l,r);need(std::isfinite(l)&&std::isfinite(r)&&std::abs(l)<=1&&std::abs(r)<=1,"render bounds");audio.push_back(l);audio.push_back(r);
        }h.end();}need(h.save()==state,"native state readback");
        need(std::any_of(audio.begin(),audio.end(),[](double v){return v!=0;}),"nonzero render");
        for(const auto& old:renders)need(old!=audio,"duplicate render");
        renders.push_back(std::move(audio));
        if(argc==2){std::ofstream f(fs::path(argv[1])/(std::string(p.name)+".vstpreset"),std::ios::binary);f.write(reinterpret_cast<const char*>(bytes.data()),static_cast<std::streamsize>(bytes.size()));need(bool(f),"write preset");}
        std::cout<<p.name<<" bytes="<<bytes.size()<<'\n';
    }need(renders.size()==6,"preset count");std::cout<<"AXIS_PRESETS_PASS presets=6 renders=6\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
