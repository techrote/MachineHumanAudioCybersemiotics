// Refs #446/#447. Creative four-lane spatial/microtonal extension of the pinned Golden Receipt DSP.
// Build: c++ -std=c++17 -O2 -fno-fast-math -ffp-contract=off canon.cpp -o canon
// ./canon test | ./canon render score.txt NEW_DIRECTORY
#include "../golden-receipt/engine.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>
#include <string>
#include <set>
namespace gc {
using namespace mhac::golden;
using Stereo=std::array<double,2>;
struct Lane { Params params=defaults; double pan=0; int edo=12; };
struct Pitch { int midi; double cents; };
Pitch tune(int degree,int edo) {
    if(edo<5||edo>96||degree< -512||degree>512)throw std::runtime_error("invalid tuning");
    const double semitones=69.+12.*degree/edo;
    const int midi=int(std::lround(semitones));
    if(midi<0||midi>127)throw std::runtime_error("pitch outside MIDI range");
    return {midi,100.*(semitones-midi)};
}
bool valid(const Lane& l) {
    if(!std::isfinite(l.pan)||l.pan< -1||l.pan>1||l.edo<5||l.edo>96)return false;
    for(double x:l.params)if(!std::isfinite(x)||x<0||x>1)return false;
    return true;
}
class Rack {
    std::array<Engine,4> engines{};
    std::array<Lane,4> lanes{};
public:
    bool reset(double sr,const std::array<Lane,4>& ls) {
        if(!validRate(sr)||!std::all_of(ls.begin(),ls.end(),valid))return false;
        lanes=ls;
        for(unsigned i=0;i<4;++i){engines[i].restore(ls[i].params);engines[i].reset(sr);}
        return true;
    }
    bool on(unsigned lane,Pitch p,int id,double v) {
        if(lane>=4||id<0||!std::isfinite(v)||v<=0||v>1||!std::isfinite(p.cents)||std::abs(p.cents)>50.000001)return false;
        return engines[lane].noteOn(int(lane),p.midi,id,v,p.cents);
    }
    void off(unsigned lane,Pitch p,int id) {
        if(lane<4&&id>=0)engines[lane].noteOff(int(lane),p.midi,id);
    }
    unsigned active() const {unsigned n=0;for(const auto& e:engines)n+=e.active();return n;}
    Stereo tick() noexcept {
        Stereo s{};
        for(unsigned i=0;i<4;++i){const double v=engines[i].next(),p=lanes[i].pan;
            s[0]+=v*(1.-p)*.25;s[1]+=v*(1.+p)*.25;}
        return s;
    }
};
struct Note {unsigned start,hold,lane;int degree;double velocity;}; // integer milliseconds
struct Score {std::array<Lane,4> lanes{};std::vector<Note> notes;};
void require(bool b,const char* msg){if(!b)throw std::runtime_error(msg);}
Score parse(std::istream& input) {
    Score s;std::array<bool,4> seen{};std::string line;unsigned lines=0;
    while(std::getline(input,line)){
        require(++lines<=2048&&line.size()<=512,"score size limit");
        std::istringstream in(line);std::string kind,extra;if(!(in>>kind)||kind[0]=='#')continue;
        if(kind=="lane"){
            int i;Lane l;require(bool(in>>i>>l.edo>>l.pan>>l.params[Shape]>>l.params[Delete]>>l.params[Span]>>l.params[Width]>>l.params[Gain]),"bad lane");
            require(i>=0&&i<4&&!seen[unsigned(i)]&&valid(l),"invalid or duplicate lane");
            seen[unsigned(i)]=true;s.lanes[unsigned(i)]=l;
        }else if(kind=="note"){
            Note n{};require(bool(in>>n.start>>n.hold>>n.lane>>n.degree>>n.velocity),"bad note");
            require(n.lane<4&&n.start<60000&&n.hold>0&&n.hold<=60000-n.start&&std::isfinite(n.velocity)&&n.velocity>0&&n.velocity<=1&&s.notes.size()<1024,"invalid note");
            s.notes.push_back(n);
        }else throw std::runtime_error("unknown score command");
        require(!(in>>extra),"trailing score token");
    }
    require(input.eof()&&!input.bad()&&!s.notes.empty()&&std::all_of(seen.begin(),seen.end(),[](bool b){return b;}),"incomplete score");
    for(const auto& n:s.notes)(void)tune(n.degree,s.lanes[n.lane].edo);
    return s;
}
struct Event {std::uint64_t frame;unsigned lane;Pitch pitch;int id;double vel;bool on;};
std::vector<Stereo> render(const Score& s,unsigned sr,unsigned block) {
    require(sr>=16000&&sr<=192000&&block>0,"invalid renderer configuration");
    Rack r;require(r.reset(sr,s.lanes),"invalid rack");
    std::vector<Event> events;std::uint64_t end=0;int id=0;
    for(const auto& n:s.notes){const auto p=tune(n.degree,s.lanes[n.lane].edo);const auto frame=[&](unsigned ms){return (std::uint64_t(ms)*sr+500)/1000;};
        const auto a=frame(n.start),b=frame(n.start+n.hold);++id;
        events.push_back({a,n.lane,p,id,n.velocity,true});events.push_back({b,n.lane,p,id,0,false});end=std::max(end,b);}
    std::sort(events.begin(),events.end(),[](const Event& a,const Event& b){if(a.frame!=b.frame)return a.frame<b.frame;if(a.on!=b.on)return !a.on;return a.id<b.id;});
    std::vector<Stereo> out(std::size_t(end+sr/10));std::size_t cursor=0;
    for(std::size_t base=0;base<out.size();base+=block){for(std::size_t i=base;i<std::min(base+block,out.size());++i){
        while(cursor<events.size()&&events[cursor].frame==i){const auto& e=events[cursor++];if(e.on)require(r.on(e.lane,e.pitch,e.id,e.vel),"lane voice capacity exceeded");else r.off(e.lane,e.pitch,e.id);}
        out[i]=r.tick();}}
    require(cursor==events.size()&&r.active()==0,"incomplete release");return out;
}
void wav(const std::filesystem::path& path,const std::vector<Stereo>& data,unsigned sr){
    std::ofstream f(path,std::ios::binary);require(bool(f),"cannot open WAV");
    auto le=[&](std::uint32_t v,unsigned width){for(unsigned i=0;i<width;++i)f.put(char((v>>(8*i))&255));};
    f.write("RIFF",4);le(std::uint32_t(36+4*data.size()),4);f.write("WAVEfmt ",8);le(16,4);le(1,2);le(2,2);le(sr,4);le(4*sr,4);le(4,2);le(16,2);f.write("data",4);le(std::uint32_t(4*data.size()),4);
    for(const auto& x:data)for(double v:x){require(std::isfinite(v)&&std::abs(v)<=1,"unsafe sample");le(std::uint16_t(std::int16_t(std::lround(v*32767))),2);}
    f.close();require(bool(f),"WAV write failed");
}
Score fixture(){Score s;for(unsigned i=0;i<4;++i){s.lanes[i].edo=i%2?31:19;s.lanes[i].pan=-1.+2.*i/3.;s.lanes[i].params={0,.25,.4,.6,.8};s.notes.push_back({i*75,900,i,int(i)*3,.8});}return s;}
void test(){
    require(std::abs(tune(19,19).cents)<1e-9&&tune(19,19).midi==81,"octave");
    for(unsigned sr:{16000u,44100u,48000u,96000u,192000u}){
        const auto s=fixture();const auto a=render(s,sr,1),b=render(s,sr,127);require(a==b,"partition parity");
        auto alias=s;for(auto& l:alias.lanes)l.params[Delete]=.75;require(a==render(alias,sr,511),"deletion alias");
        auto mirror=s;for(auto& l:mirror.lanes)l.pan=-l.pan;const auto m=render(mirror,sr,257);double energy=0;
        for(std::size_t i=0;i<a.size();++i){require(a[i][0]==m[i][1]&&a[i][1]==m[i][0],"mirror");for(double v:a[i]){require(std::isfinite(v)&&std::abs(v)<=1,"finite bound");energy+=v*v;}}
        require(energy>0&&a.back()==Stereo{},"audio and silence");
        auto single=s;single.notes={{0,900,0,0,.8}};const auto x=render(single,sr,31);Engine donor;donor.restore(single.lanes[0].params);require(donor.reset(sr)&&donor.noteOn(0,69,1,.8),"donor setup");
        for(std::size_t i=0;i<x.size();++i){if(i==std::size_t(sr)*9/10)donor.noteOff(0,69,1);require(x[i][0]==donor.next()*.5&&x[i][1]==0,"hard-left donor parity");}
        Rack rack;require(rack.reset(sr,s.lanes),"rack reset");for(unsigned lane=0;lane<4;++lane)for(int j=0;j<16;++j)require(rack.on(lane,{69,0},j,.8),"voice admission");require(rack.active()==64&&!rack.on(0,{69,0},17,.8),"voice bound");
        rack.off(2,{69,0},3);for(unsigned i=0;i<sr/50;++i)rack.tick();require(rack.active()==63,"lane scoped release");
    }
    std::istringstream bad("note 0 1 0 0 .8\n");bool rejected=false;try{(void)parse(bad);}catch(const std::exception&){rejected=true;}require(rejected,"missing lane rejection");
    std::cout<<"PASS five rates, exact partition/alias/mirror/donor parity, 64 voices, scoped release, score rejection\n";
}
}
int main(int argc,char** argv){try{
    if(argc==2&&std::string(argv[1])=="test"){gc::test();return 0;}
    if(argc!=4||std::string(argv[1])!="render")return 2;
    std::ifstream f(argv[2]);gc::require(bool(f),"cannot open score");const auto s=gc::parse(f);const auto data=gc::render(s,48000,127);
    const std::filesystem::path dest(argv[3]);gc::require(std::filesystem::create_directory(dest),"output directory must be new");gc::wav(dest/"render.wav",data,48000);std::cout<<"Rendered "<<data.size()<<" stereo frames\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
