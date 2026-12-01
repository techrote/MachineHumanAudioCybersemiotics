#include "runtime_controls.hpp"
#include "note_tuning.hpp"
#include <cstdlib>
#include <iostream>
#include <limits>
#include <vector>
using namespace mhac::tts::foundry3;
unsigned checks=0;
void require(bool condition,const char* message){
    ++checks;
    if(!condition){std::cerr<<"FAIL "<<message<<'\n';std::exit(1);}
}
std::vector<double> gain_run(double rate,const std::vector<unsigned>& blocks){
    MasterGainRamp g;g.configure(rate);
    std::vector<double> result;unsigned frame=0;double target=.8;
    for(auto n:blocks)for(unsigned i=0;i<n;++i,++frame){
        if(frame==17)target=0;
        if(frame==18)target=1;
        if(frame==109)target=.7;
        if(frame==302)target=0;
        if(frame==700)target=.5;
        result.push_back(g.tick(target));
    }
    return result;
}
void tuning_regression(){
    require(note_tuning_semitones(0)==0,"zero tuning parity");
    require(note_tuning_semitones(50)==.5&&note_tuning_semitones(-25)==-.25,"fractional cents");
    require(note_tuning_semitones(100)==1&&note_tuning_semitones(-100)==-1,"semitone equivalence");
    require(note_tuning_semitones(1e30)==12&&note_tuning_semitones(-1e30)==-12,"bounded extremes");
    require(note_tuning_semitones(std::numeric_limits<double>::quiet_NaN())==0,"defensive nonfinite fallback");
    TriggerNotes held;
    const Identity a{1,0,60},b{2,0,64},other{1,1,60};
    require(held.empty()&&held.latest_transpose()==0,"empty held stack");
    held.press(a,50);require(held.latest_transpose()==.5,"microtonal first note");
    held.press(b,-25);require(held.latest_transpose()==3.75,"last-note priority");
    require(!held.release(other)&&held.latest_transpose()==3.75,"channel identity isolation");
    require(held.release(b)&&held.latest_transpose()==.5,"restore held tuning");
    held.press(a,-100);require(held.latest_transpose()==-1,"same note ID retune");
    require(held.release(a)&&held.empty(),"same ID replacement not duplicated");
    const Identity anonymous{-1,0,60};
    held.press(anonymous,25);held.press(anonymous,75);
    require(held.release(anonymous)&&held.latest_transpose()==.75,"anonymous FIFO release");
    require(held.release(anonymous)&&held.empty(),"anonymous final release");
    for(int i=0;i<33;++i)held.press({i,0,60},i);
    require(!held.release({0,0,60})&&held.latest_transpose()==.32,"bounded oldest eviction");
    require(held.release({32,0,60})&&held.latest_transpose()==.31,"bounded stack fallback");
    held.clear();require(held.empty()&&held.latest_transpose()==0,"lifecycle clear");
    std::cout<<"NOTE_TUNING_HELPER_PASS\n";
}
int main(){
    tuning_regression();
    for(double rate:{8000.,44100.,48000.,96000.,192000.}){
        MasterGainRamp g;g.configure(rate);
        const auto n=static_cast<unsigned>(std::ceil(rate*.005));
        require(g.tick(.8)==.8,"initial static gain");
        double previous=.8;
        for(unsigned i=0;i<n;++i){
            const auto y=g.tick(0);
            require(y>=0&&y<=previous&&previous-y<=.8/n+1e-12,"bounded monotonic fade");
            if(i+1<n)require(y>0,"no early zero");
            previous=y;
        }
        require(previous==0&&g.tick(0)==0,"exact zero");
        for(unsigned i=0;i<n;++i)require(g.tick(1)<=1,"bounded rise");
        require(g.tick(1)==1,"exact unity");
        const double first=g.tick(0),next=g.tick(.9);
        require(first<1&&next<=first&&next>=.9,"retarget from audible gain");
        g.reset();require(g.tick(.42)==.42,"new lifecycle snap");
        require(gain_run(rate,{1024})==gain_run(rate,{1,16,1,90,1,193,398,324}),"partition parity");
        MusicContinuity m;
        require(!m.jump(true,0,120,rate),"fresh tracker");
        m.observe(true,0,120,rate,480);
        const double advance=480*120/(60*rate);
        require(!m.jump(true,advance,120,rate),"continuous");
        require(!m.jump(true,advance+120/(60*rate),120,rate),"sample jitter");
        require(!m.jump(true,advance*1.5,120,rate),"hidden tempo ramp");
        require(m.jump(true,advance*5,120,rate),"forward seek");
        require(m.jump(true,-1,120,rate),"backward seek");
        require(!m.jump(true,10,121,rate),"changed tempo reanchor");
        require(!m.jump(true,10,120,rate==8000?48000:8000),"changed rate reanchor");
        require(!m.jump(false,10,120,rate),"unsynced");
        m.observe(false,10,120,rate,480);
        require(!m.jump(true,0,120,rate),"invalid gap reanchor");
        for(double bad:{std::numeric_limits<double>::infinity(),-std::numeric_limits<double>::infinity(),std::numeric_limits<double>::quiet_NaN(),std::numeric_limits<double>::max()}){
            m.observe(true,0,120,rate,480);
            require(!m.jump(true,bad,120,rate),"nonfinite or overflow ppq");
            m.observe(true,bad,120,rate,480);
            require(!m.jump(true,10,120,rate),"invalid observation cleared");
        }
        m.observe(true,0,120,rate,0);
        require(!m.jump(true,10,120,rate),"zero frame invalid observation");
        m.observe(true,0,120,rate,480);
        m.reset();require(!m.jump(true,10,120,rate),"stop/suppression reset");
        m.observe(true,1e12,120,rate,480);
        require(!m.jump(true,1e12+advance,120,rate),"large PPQ precision");
        std::cout<<"rate="<<rate<<" ramp_samples="<<n<<" PASS\n";
    }
    std::cout<<"PASS checks="<<checks<<'\n';
}
