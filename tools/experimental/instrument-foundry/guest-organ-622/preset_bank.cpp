#include "preset_bank.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <set>
namespace fs=std::filesystem;
using namespace guest::control;
using borrowed::check;
void put(std::ostream& o,unsigned long long v,unsigned n){while(n--){o.put(char(v&255));v>>=8;}}
void preset(const fs::path& path,const State& s){
    std::ofstream o(path,std::ios::binary);o.write("VST3",4);put(o,1,4);o.write(guest_bank::cid,32);put(o,48+s.size(),8);
    o.write(reinterpret_cast<const char*>(s.data()),s.size());o.write("List",4);put(o,1,4);o.write("Comp",4);put(o,48,8);put(o,s.size(),8);
    o.close();check(bool(o),"preset write");
}
void wavHeader(std::ostream& o,unsigned rate,unsigned frames){
    o.write("RIFF",4);put(o,36+frames*4,4);o.write("WAVEfmt ",8);put(o,16,4);put(o,1,2);put(o,2,2);put(o,rate,4);put(o,rate*4,4);put(o,4,2);put(o,16,2);o.write("data",4);put(o,frames*4,4);
}
int main(int argc,char** argv){try{
    check(argc==2,"usage: guest_preset_bank output-root");const fs::path root=argv[1];fs::create_directories(root/"Presets");fs::create_directories(root/"Audio" );std::set<State> states;
    for(unsigned k=0;k<guest_bank::names.size();++k){const auto s=guest_bank::state(k);const std::string name=guest_bank::names[k];Params q{};
        check(states.insert(s).second&&decode(s.data(),s.size(),q)&&encode(q)==s,"canonical distinct state");
        for(unsigned len=0;len<s.size();++len){Params bad{};check(!decode(s.data(),len,bad),"truncated state accepted");}
        auto bad=s;bad[4]=0;bad[5]=0;bad[6]=0xc0;bad[7]=0x7f;Params ignored{};check(!decode(bad.data(),bad.size(),ignored),"NaN accepted");
        preset(root/"Presets"/(name+".vstpreset"),s);
        for(int rate:{44100,48000,96000}){Engine a,b;check(a.prepare(rate)&&b.prepare(rate),"prepare");a.restore(q);b.restore(q);check(a.on(1,48,0,.7)&&b.on(1,48,0,.7),"note on");
            std::ofstream wav;if(rate==48000){wav.open(root/"Audio"/(name+".wav"),std::ios::binary);check(bool(wav),"wave open");wavHeader(wav,rate,4*rate);}
            double peak=0,energy=0;const int prefix=4*int(std::lround(rate/(1+11*q[4])));
            for(int i=0;i<4*rate;++i){if(i==3*rate){a.off(1);b.off(1);}const auto x=a.tick(),y=b.tick();check(borrowed::exact(x,y),"repeat mismatch");
                check(std::isfinite(x.left)&&std::isfinite(x.right)&&std::abs(x.left)<=.52&&std::abs(x.right)<=.52,"bounds");if(i<prefix)check(x.counter==0,"early countervoice");
                if(i>=prefix&&i<3*rate)energy+=x.counter*x.counter;
                if(i>=3*rate+int(.04*rate))check(x.left==0&&x.right==0,"release silence");
                peak=std::max({peak,std::abs(x.left),std::abs(x.right)});if(wav.is_open())for(double v:{x.left,x.right})put(wav,static_cast<unsigned short>(static_cast<short>(std::lround(v*32767))),2);
            }
            if(wav.is_open()){wav.close();check(bool(wav),"wave write");}
            check(peak>0&&((borrowed::score[k].mode==0&&energy==0)||(borrowed::score[k].mode!=0&&energy>0)),"mode energy");
        }
    }
    std::cout<<"GUEST_PRESET_NATIVE_PASS presets=6 renders=18 repeat=18 truncations=288 nan=6\n";return 0;
}catch(const std::exception& e){std::cerr<<"GUEST_PRESET_NATIVE_FAIL "<<e.what()<<'\n';return 1;}}
