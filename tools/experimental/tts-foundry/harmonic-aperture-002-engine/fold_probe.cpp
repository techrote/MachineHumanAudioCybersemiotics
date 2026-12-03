#include "aperture_runtime.hpp"
#include <array>
#include <cmath>
#include <fstream>
#include <iostream>
#include <string>
using mhac::tts::aperture_engine::Aperture;
int main(int argc,char**argv){
 if(argc!=2)return 2;
 for(unsigned sr:{8000u,16000u,48000u})for(unsigned f:{unsigned(sr*.1475),unsigned(sr*.28),unsigned(sr*.42),200u})for(unsigned interval:{400u,100u})for(unsigned factor:{1u,8u,16u}){
   Aperture a; a.reset(double(sr*factor));
   const unsigned step=sr*factor/interval;
   const std::string path=std::string(argv[1])+"/"+std::to_string(sr)+"-"+std::to_string(f)+"-"+std::to_string(interval)+"-"+std::to_string(factor)+".raw";
   std::ofstream out(path,std::ios::binary); if(!out)return 3;
   for(unsigned i=0;i<2*sr*factor;++i){
     if(i%step==0&&!a.set(1.,double((i/step)%2)))return 4;
     a.advance(); const double phase=double((std::uint64_t(i+1)*f)%(sr*factor))/(sr*factor);
     const double v=a.rich(phase,f,sr); if(!std::isfinite(v)||std::abs(v)>1)return 5;
     if(i>=sr*factor)out.write(reinterpret_cast<const char*>(&v),sizeof(v));
   }
   if(!out)return 6;
 }
 std::cout<<"PASS: 24 cases x three reference rates; bounded output\n";
}
