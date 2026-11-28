#include "state.hpp"
#include "public.sdk/source/common/memorystream.h"
#include "public.sdk/source/vst/vstpresetfile.h"
#include <algorithm>
#include <array>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <string_view>

using namespace Steinberg;
using namespace Steinberg::Vst;
using namespace mhac::tts;

namespace {
const FUID kLogosProcessor(0xE3B14C6F,0x32DA44F1,0xA221D983,0x6F4AC587);
const FUID kArticulumProcessor(0x5F86D4A1,0xC7284A91,0xB8C12F7D,0xE09A6354);

void require(bool ok,const char* where){if(!ok)throw std::runtime_error(where);}

template<std::size_t N>
void write_preset(const std::filesystem::path& path,const FUID& cid,const std::array<std::uint8_t,N>& state){
    std::filesystem::create_directories(path.parent_path());
    auto component=owned(new MemoryStream(const_cast<std::uint8_t*>(state.data()),TSize(state.size())));
    auto out=owned(FileStream::open(path.string().c_str(),"wb"));
    require(bool(out),"open preset output");
    require(PresetFile::savePreset(out,cid,component),"save VST3 preset");
    out.reset();

    auto in=owned(FileStream::open(path.string().c_str(),"rb"));
    require(bool(in),"open preset verify");
    PresetFile pf(in);
    require(pf.readChunkList(),"read preset chunk list");
    require(pf.getClassID()==cid,"preset class ID");
    require(pf.contains(kComponentState),"preset component chunk");
}

LogosProjectState logos(std::string_view text,std::uint32_t generation,PhrasePlaybackMode mode,float rate,float whisper,float formant,float gain){
    LogosProjectState s{};
    s.phrase=make_phrase_document(text,generation,mode);
    require(s.phrase.valid()&&!s.phrase.truncated,"LOGOS preset phrase");
    s.patch[1]=rate;
    s.patch[2]=whisper;
    s.patch[3]=formant;
    s.patch[4]=.78f;
    s.patch[6]=gain;
    return s;
}
ArticulumProjectState articulum(std::string_view text,std::uint32_t generation,PhrasePlaybackMode mode,float aspiration,float nasal,float pitch,float gain){
    ArticulumProjectState s{};
    s.phrase=make_phrase_document(text,generation,mode);
    require(s.phrase.valid()&&!s.phrase.truncated,"ARTICULUM preset phrase");
    s.plan=plan_articulation(s.phrase);
    require(s.plan.valid(),"ARTICULUM preset plan");
    s.automatic=true;
    s.patch[3]=aspiration;
    s.patch[4]=nasal;
    s.patch[5]=pitch;
    s.patch[6]=gain;
    return s;
}
}

int main(int argc,char** argv){
    try{
        const std::filesystem::path root=argc>1?argv[1]:"preset-bank";
        write_preset(root/"LOGOS"/"01-Machine-Voice.vstpreset",kLogosProcessor,encode_logos_project(logos("machine voice",1001,PhrasePlaybackMode::OneShot,.28f,.02f,.50f,.80f)));
        write_preset(root/"LOGOS"/"02-Whisper-Circuit.vstpreset",kLogosProcessor,encode_logos_project(logos("whispered circuit signal",1002,PhrasePlaybackMode::OneShot,.24f,.92f,.43f,.82f)));
        auto melodic=logos("signal becomes song",1003,PhrasePlaybackMode::Loop,.20f,.04f,.61f,.84f);
        for(std::size_t i=0;i<melodic.phrase.count;++i)melodic.phrase.performance[i].pitchCents=static_cast<std::int16_t>((int(i%5u)-2)*140);
        write_preset(root/"LOGOS"/"03-Melodic-Recitation.vstpreset",kLogosProcessor,encode_logos_project(melodic));
        auto poetry=logos("sha za tha ka ra la ma na",1004,PhrasePlaybackMode::Loop,.18f,.22f,.72f,.80f);
        const auto parsed=apply_phone_sequence("SH A Z A TH A K A R A L A M A N A",poetry.phrase);
        require(parsed.accepted&&!parsed.truncated,"LOGOS explicit preset");
        write_preset(root/"LOGOS"/"04-Sound-Poetry.vstpreset",kLogosProcessor,encode_logos_project(poetry));

        write_preset(root/"ARTICULUM"/"01-Artificial-Articulation.vstpreset",kArticulumProcessor,encode_articulum_project(articulum("artificial articulation",2001,PhrasePlaybackMode::OneShot,.08f,.06f,.50f,.86f)));
        write_preset(root/"ARTICULUM"/"02-Nasal-Question.vstpreset",kArticulumProcessor,encode_articulum_project(articulum("can a machine hum?",2002,PhrasePlaybackMode::OneShot,.12f,.38f,.52f,.86f)));
        auto fricative=articulum("sha sa za tha fa va",2003,PhrasePlaybackMode::Loop,.30f,.05f,.56f,.88f);
        for(std::size_t i=0;i<fricative.plan.count;++i)fricative.plan.frames[i].fricative=std::min(1.f,fricative.plan.frames[i].fricative+.18f);
        write_preset(root/"ARTICULUM"/"03-Fricative-Loop.vstpreset",kArticulumProcessor,encode_articulum_project(fricative));
        auto song=articulum("the word grows a mouth",2004,PhrasePlaybackMode::Loop,.10f,.09f,.48f,.88f);
        for(std::size_t i=0;i<song.phrase.count;++i) song.phrase.performance[i].pitchCents=static_cast<std::int16_t>((int(i%7u)-3)*105);
        song.plan=plan_articulation(song.phrase);
        write_preset(root/"ARTICULUM"/"04-Tract-Song.vstpreset",kArticulumProcessor,encode_articulum_project(song));

        std::cout<<"VST_TTS_PRESET_PASS wrote 8 standard VST3 presets to "<<root.string()<<"\n";
        return 0;
    }catch(const std::exception& e){
        std::cerr<<"VST_TTS_PRESET_FAIL "<<e.what()<<"\n";
        return 1;
    }
}
