#include "spectral_state.hpp"
#include <cstdlib>
#include <iostream>
using namespace mhac::tts;
using namespace mhac::tts::foundry3;
using namespace mhac::tts::aperture_engine;
static void check(bool v){if(!v){std::cerr<<"FAIL\n";std::exit(1);}}
static bool eq(Stereo a,Stereo b){return std::memcmp(&a.l,&b.l,8)==0&&std::memcmp(&a.r,&b.r,8)==0;}
static Score score(){Score s{};s.count=8;for(unsigned i=0;i<8;++i){s.lanes[i].phrase=make_phrase_document("air and glass",1,PhrasePlaybackMode::Loop);s.lanes[i].patch.pan=-.8+1.6*i/7.;}return s;}
static void refresh_crc(SpectralState& b){auto c=spectral_crc(b.data(),24);for(unsigned i=0;i<4;++i)b[24+i]=std::uint8_t(c>>(8*i));}
int main(){
    check(spectral_crc(reinterpret_cast<const std::uint8_t*>("123456789"),9)==0xcbf43926u);
    SpectralState b{};check(encode_spectral({.75,.25},b));SpectralTargets t{};check(decode_spectral(b.data(),b.size(),t)&&t.colour==.75&&t.opening==.25);
    for(unsigned i=0;i<b.size();++i)for(unsigned bit=0;bit<8;++bit){auto bad=b;bad[i]^=std::uint8_t(1u<<bit);t={.1,.2};check(!decode_spectral(bad.data(),bad.size(),t)&&t.colour==.1&&t.opening==.2);}
    for(unsigned n=0;n<28;++n)check(!decode_spectral(b.data(),n,t));check(!decode_spectral(b.data(),29,t));check(!decode_spectral(nullptr,28,t));
    auto bad=b;bad[4]=2;refresh_crc(bad);check(!decode_spectral(bad.data(),bad.size(),t));
    for(std::uint64_t v:{0x7ff8000000000000ULL,0x7ff0000000000000ULL,0xbff0000000000000ULL,0x4000000000000000ULL}){bad=b;for(unsigned i=0;i<8;++i)bad[8+i]=std::uint8_t(v>>(8*i));refresh_crc(bad);check(!decode_spectral(bad.data(),bad.size(),t));}
    auto unchanged=b;check(!encode_spectral({-1,.2},b)&&b==unchanged);
    Performance unprepared;check(!recall_spectral(unprepared,b.data(),b.size())&&unprepared.colour()==0);
    unsigned frames=0;
    for(double rate:{8000.,16000.,44100.,48000.,96000.,192000.}){
        Performance a,ref;check(a.adopt_stopped(score(),rate)&&ref.adopt_stopped(score(),rate));
        for(unsigned i=0;i<8;++i){Identity k{int(i),0,std::uint8_t(48+i),false};check(a.note_on(k,i,.6)&&ref.note_on(k,i,.6));}
        Stereo x[257],y[257];check(a.render(x,257)&&ref.render(y,257));for(unsigned i=0;i<257;++i)check(eq(x[i],y[i]));
        check(recall_spectral(a,b.data(),b.size()));Point c{0,.75},o{0,.25};check(ref.render(nullptr,0,{&c,1},{&o,1}));SpectralState captured{};check(capture_spectral(a,captured)&&captured==b&&a.active()==8);
        for(unsigned block=0;block<16;++block){bad=b;bad[20]^=1;check(!recall_spectral(a,bad.data(),bad.size()));check(a.render(x,257)&&ref.render(y,257));for(unsigned i=0;i<257;++i)check(eq(x[i],y[i]));frames+=257;}
        a.reset();check(a.colour()==0&&a.opening()==.5);check(recall_spectral(a,captured.data(),captured.size()));Performance fresh;check(fresh.adopt_stopped(score(),rate));check(fresh.render(nullptr,0,{&c,1},{&o,1}));
        Identity k{99,0,60,false};check(a.note_on(k,0,.8)&&fresh.note_on(k,0,.8));for(unsigned block=0;block<16;++block){check(a.render(x,257)&&fresh.render(y,257));for(unsigned i=0;i<257;++i)check(eq(x[i],y[i]));frames+=257;}
    }
    std::cout<<"spectral_state_bytes "<<b.size()<<"\nsingle_bit_refusals 224\nexact_recall_frames "<<frames<<"\nPASS\n";
}
