#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
static std::uint32_t step(std::uint32_t s) noexcept {s^=s<<13;s^=s>>17;s^=s<<5;return s;}
static double proposed(std::uint32_t s) noexcept {return double(s)*0x1.66666667cccccp-33-.35;}
static double current(std::uint32_t s) noexcept {return .35*(double(s)/2147483647.5-1);}
int main(){
static_assert(std::numeric_limits<double>::is_iec559,"binary64 required");
assert(0x1.66666667cccccp-33==.35/2147483647.5);
assert(proposed(0)==-.35);assert(std::abs(proposed(UINT32_MAX)-.35)<1e-15);
std::uint32_t s=2654435761u;unsigned differences=0;double maxdiff=0;
for(unsigned i=0;i<1000000;++i){s=step(s);double a=proposed(s),b=current(s);assert(std::isfinite(a)&&std::abs(a)<=.35+1e-15);assert(s!=0);differences+=a!=b;maxdiff=std::fmax(maxdiff,std::abs(a-b));}
assert(differences>0&&maxdiff<2e-16);
volatile double bad=std::numeric_limits<double>::quiet_NaN();assert(!std::isfinite(bad));
std::printf("1000000 PRNG states, %u different binary64 samples, max delta %.17g; finite guard PASS\n",differences,maxdiff);
}
