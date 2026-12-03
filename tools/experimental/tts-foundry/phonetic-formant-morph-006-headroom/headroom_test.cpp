#include "formant_core.hpp"
#include "headroom.hpp"
#include <cstring>
#include <iomanip>
using F=std::array<float,2>;
using mhac::Morph;using mhac::InsertControls;
#define check(ok) do {if(!(ok))throw std::runtime_error("assertion failed at " + std::to_string(__LINE__));} while(0)
bool same(F a,F b){return std::memcmp(a.data(),b.data(),sizeof(F))==0;}
int main(int argc,char** argv){
    if(argc==2&&std::string(argv[1])=="--render"){
        mhac::MorphInsert<Morph> a;mhac::headroom::Insert<Morph> b;check(a.prepare(48000)&&b.prepare(48000));
        F x;unsigned n=0;while(std::cin.read(reinterpret_cast<char*>(x.data()),sizeof x)){
            InsertControls c{true,.5-.5*std::cos(2*mhac::pi*.4*n++/48000),.85,4.};auto y=a.tick(x,c),z=b.tick(x,c);
            std::cout.write(reinterpret_cast<char*>(y.data()),sizeof y);std::cout.write(reinterpret_cast<char*>(z.data()),sizeof z);
        }check(std::cin.eof()&&std::cin.gcount()==0&&std::cout);return 0;
    }
    std::cout<<std::setprecision(8);
    for(double sr:{16000.,32000.,44100.,48000.,88200.,96000.,192000.}){
        mhac::MorphInsert<Morph> donor;mhac::headroom::Insert<Morph,false> legacy;mhac::headroom::Insert<Morph> guard;
        check(donor.prepare(sr)&&legacy.prepare(sr)&&guard.prepare(sr));
        for(int i=0;i<24000;++i){F x{float(.08*std::sin(i*.17)),float(.05*std::cos(i*.21))};InsertControls c{i%3000<2300,(i%700)/699.,.85,4.};auto a=donor.tick(x,c);check(same(a,legacy.tick(x,c))&&same(a,guard.tick(x,c)));}
        donor.reset();legacy.reset();guard.reset();
        F odd{-0.f,std::numeric_limits<float>::quiet_NaN()};check(same(guard.tick(odd,{}),odd));
        unsigned rails=0,newrails=0;double peak=0,steady=0;for(int i=0;i<int(sr);++i){F x{float(std::sin(2*mhac::pi*800*i/sr)),float(.35*std::sin(2*mhac::pi*800*i/sr))};InsertControls c{true,0.,1.,4.};auto a=donor.tick(x,c),b=guard.tick(x,c);check(same(a,legacy.tick(x,c)));for(unsigned ch=0;ch<2;++ch){rails+=std::abs(a[ch])>=1;newrails+=std::abs(b[ch])>=1;check(std::isfinite(b[ch])&&std::abs(b[ch])<=1);peak=std::max(peak,double(std::abs(b[ch])));if(i>=int(.012*sr)+1)steady=std::max(steady,double(std::abs(b[ch])));}}
        check(rails>0&&newrails==0&&steady<=.98);check(!guard.prepare(0));check(same(guard.tick(odd,{true,0,1,4}),odd));
        std::cout<<sr<<" Hz rails "<<rails<<" -> "<<newrails<<" peak "<<peak<<" steady "<<steady<<'\n';
    }
    for(double x=.751;x<=4;x+=.001){auto y=mhac::headroom::linkedKnee(x,-.3*x);check(y[0]<.98&&std::abs(y[1]+.3*y[0])<1e-7);}
    std::cout<<"PASS low-level bit parity, legacy parity, bypass payload, linked knee ratio, invalid prepare and resonant stress\n";
}
