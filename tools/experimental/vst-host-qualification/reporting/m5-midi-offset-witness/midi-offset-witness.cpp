#include <cmath>
#include <iostream>
#include <iomanip>
#include <array>
int main() {
  constexpr int rate=48000, block=256;
  std::array<int,6> frames{512,8192,12288,32000,40000,48000};
  std::array<int,6> expected{512,8192,12288,32000,40000,47999};
  double time=0; unsigned n=0;
  for(int start=0; start<96000;start+=block) {
    for(int f:frames) if(f>=start && f<start+block) {
      const double note=time+(f-start)*1000.0/rate;
      const double raw=(note-time)*(rate/1000.0);
      const int actual=start+static_cast<int>(raw);
      std::cout<<f<<' '<<std::setprecision(17)<<raw<<' '<<actual<<'\n';
      if(actual!=expected[n++]) return 1;
    }
    time+=(1000.0/rate)*block;
  }
  return n==frames.size()?0:1;
}
