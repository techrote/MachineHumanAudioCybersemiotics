#include "excitation.hpp"
#include <array>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
using namespace mhac::tts::excitation_lab;
void tests(){
    for(double sr:{16000.,32000.,44100.,48000.,88200.,96000.,192000.}){
        for(unsigned i=0;i<10000;++i){
            const double phase=double(i%997)/997, f=55+(sr*.42-55)*(i%631)/630;
            const double a=tau*phase;
            double ref=std::sin(a);
            ref+=.45*std::clamp((sr*.45-f*2)/(sr*.05),0.,1.)*std::sin(2*a);
            ref+=.2*std::clamp((sr*.45-f*3)/(sr*.05),0.,1.)*std::sin(3*a);
            ref/=1.65;
            const double y=voiced(phase,f,sr,0,.5);
            assert(std::memcmp(&y,&ref,sizeof(y))==0);
            const double z=voiced(phase,f,sr,(i%101)/100.,(i%83)/82.);
            assert(std::isfinite(z)&&std::abs(z)<=1.000000000001);
        }
        assert(voiced(.1,100,sr,NAN,.5)==0&&voiced(.1,100,sr,1,NAN)==0);
        assert(voiced(.1,sr,sr,1,.5)==0&&voiced(NAN,100,sr,1,.5)==0);
    }
    // Coherent DFT: rich source has genuine higher harmonics, and the high
    // pitch case has no stationary content beyond the .45*sr stopband.
    constexpr int N=480;
    for(int fundamental:{2,79}){
        double extra=0,outside=0,total=0;
        for(int k=0;k<=N/2;++k){
            double re=0,im=0;
            for(int i=0;i<N;++i){
                double p=double((i*fundamental)%N)/N;
                double x=voiced(p,100.*fundamental,48000,1,.37);
                re+=x*std::cos(tau*k*i/N);im+=x*std::sin(tau*k*i/N);
            }
            double e=re*re+im*im;total+=e;
            if(k>3*fundamental)extra+=e;
            if(k>=216||k%fundamental!=0)outside+=e;
        }
        assert(total>1&&outside/total<1e-20);
        if(fundamental==2)assert(extra/total>.01);
        std::cout<<"DFT fundamental "<<100*fundamental<<" Hz extra_fraction "<<extra/total<<" outside_fraction "<<outside/total<<'\n';
    }
    std::cout<<"PASS 7 rates, 70000 exact legacy comparisons, finite bounds, invalid input, coherent DFT\n";
}
struct Resonator {
    double a,b,g,x=0,y=0;
    Resonator(double f,double bw){double r=std::exp(-tau*.5*bw/48000);a=r*std::cos(tau*f/48000);b=r*std::sin(tau*f/48000);g=1-r;}
    double tick(double s){double u=a*x-b*y+g*s; y=b*x+a*y;x=u;return u;}
};
int main(int argc,char**argv){
    tests();if(argc==1)return 0;if(argc!=2)return 2;
    // Original synthetic four-voice chorale: identical pitch/formant/envelope
    // schedules for A/B, only source colour changes. Not a plugin render.
    for(int mode=0;mode<2;++mode){
        std::ofstream out(std::string(argv[1])+ (mode?"-rich.raw":"-legacy.raw"),std::ios::binary);
        std::array<double,4> phase{};
        std::array<std::array<Resonator,3>,4> bank{{
            {{{800,110},{1150,150},{2900,220}}},{{{270,110},{2290,150},{3010,220}}},
            {{{500,110},{1850,150},{2500,220}}},{{{350,110},{900,150},{2200,220}}}}};
        constexpr int pitches[3][4]={{48,55,60,64},{50,57,62,65},{45,52,57,60}};
        for(int i=0;i<288000;++i){
            int section=i/96000;double t=(i%96000)/48000.;double l=0,r=0;
            for(int v=0;v<4;++v){
                double f=440*std::exp2((pitches[section][v]-69)/12.0);
                phase[v]+=f/48000;if(phase[v]>=1)phase[v]-=1;
                double env=std::clamp(std::min((t-.05*v)/.08,(1.85-t)/.18),0.,1.);
                double q=.5+.45*std::sin(tau*(.31+.03*v)*i/48000.);
                double x=voiced(phase[v],f,48000,mode?1.:0.,q);
                double y=.2*x+.8*(.55*bank[v][0].tick(x)+.3*bank[v][1].tick(x)+.15*bank[v][2].tick(x));
                y*=.13*env;l+=y*(1-v/3.);r+=y*(v/3.);
            }
            std::array<float,2> z{float(l),float(r)};
            out.write(reinterpret_cast<const char*>(z.data()),sizeof(z));
        }
        out.close();if(!out)return 3;
    }
}
