#include "logos.hpp"
#include "articulum.hpp"
#include "articulation.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>
using namespace mhac::tts;

static void le16(std::ofstream& f,std::uint16_t v){char b[2]={char(v&255),char((v>>8)&255)};f.write(b,2);}
static void le32(std::ofstream& f,std::uint32_t v){char b[4]={char(v&255),char((v>>8)&255),char((v>>16)&255),char((v>>24)&255)};f.write(b,4);}
static void wav(const std::filesystem::path& path,const std::vector<double>& x,unsigned sr){
    std::ofstream f(path,std::ios::binary);if(!f)throw std::runtime_error("cannot open WAV");const std::uint32_t data=std::uint32_t(x.size()*2);
    f.write("RIFF",4);le32(f,36+data);f.write("WAVEfmt ",8);le32(f,16);le16(f,1);le16(f,1);le32(f,sr);le32(f,sr*2);le16(f,2);le16(f,16);f.write("data",4);le32(f,data);
    for(double v:x){const auto s=static_cast<std::int16_t>(std::lround(std::clamp(v,-.999,.999)*32767.0));le16(f,static_cast<std::uint16_t>(s));}
}

struct CorpusCase {
    const char* id;
    const char* category;
    const char* text;
    const char* overridePhones;
    bool melodic;
    bool whisper;
    bool artificial;
};

static constexpr std::array<CorpusCase,9> corpus{{
    {"00-ordinary","ordinary speech","we speak in circuits","",false,false,false},
    {"01-question","question","can a machine ask a question?","",false,false,false},
    {"02-consonants","consonant contrasts","pat bat tat dat cat gat fan van sip zip ship chip thin","",false,false,false},
    {"03-vowels","vowel contrasts","a e i o u","",false,false,false},
    {"04-explicit","explicit phonemes","explicit phoneme score","S I G N AH L _ SH I P _ TH A",false,false,false},
    {"05-melodic","melodic recitation","signal becomes song","",true,false,false},
    {"06-whisper","whispering","whispered machine voice","",false,true,false},
    {"07-artificial","artificial utterance","zha ka nga sha tha","",false,false,true},
    {"08-sound-poetry","sound poetry","sha za tha ka ra la ma na","",true,false,true}
}};

static PhraseDocument document_for(const CorpusCase& c,std::uint32_t generation){
    auto d=make_phrase_document(c.text,generation,PhrasePlaybackMode::OneShot);
    if(d.truncated||!d.valid())throw std::runtime_error("corpus phrase invalid");
    if(c.overridePhones&&c.overridePhones[0]){
        const auto parsed=apply_phone_sequence(c.overridePhones,d);
        if(!parsed.accepted||parsed.truncated)throw std::runtime_error("explicit phoneme corpus override invalid");
    }
    return d;
}

static std::vector<double> render_logos(const CorpusCase& c,const PhraseDocument& d,unsigned sr){
    Logos e;if(!e.prepare(sr))throw std::runtime_error("LOGOS prepare");
    LogosParameters p{};p.rate=c.melodic?.82f:.96f;p.articulation=.76f;p.whisper=c.whisper?.92f:(c.artificial?.18f:.03f);p.formantShiftSemitones=c.artificial?5.f:0.f;p.gain=.78f;e.set_parameters(p);e.set_document(d);e.note_on(c.melodic?52:57,.84);
    std::vector<double> out(std::size_t(sr)*4u);
    for(std::size_t i=0;i<out.size();++i){
        if(c.melodic&&i>0&&i%std::size_t(sr)==0){static constexpr std::array<int,4> notes{{52,59,64,71}};const auto k=(i/std::size_t(sr))%notes.size();e.note_on(notes[k],.82,true);}
        if((i%256u)==0) e.begin_block();
        out[i]=e.tick();
    }
    return out;
}

static std::vector<double> render_articulum(const CorpusCase& c,const PhraseDocument& d,unsigned sr){
    Articulum e;if(!e.prepare(sr))throw std::runtime_error("ARTICULUM prepare");
    ArticulumParameters p{};p.gain=.86f;p.aspiration=c.whisper?.9f:.08f;p.nasal=.06f;p.pitchSemitones=c.artificial?-5.f:0.f;e.set_parameters(p);
    auto plan=plan_articulation(d);if(!plan.valid())throw std::runtime_error("ARTICULUM plan");
    if(c.whisper){for(std::size_t i=0;i<plan.count;++i){plan.frames[i].voicing*=.08f;plan.frames[i].aspiration=std::max(plan.frames[i].aspiration,.78f);}}
    if(c.artificial){for(std::size_t i=0;i<plan.count;++i){plan.frames[i].effort=std::min(1.f,plan.frames[i].effort+.16f);plan.frames[i].pitchCents=std::int16_t(std::clamp(int(plan.frames[i].pitchCents)+350,-2400,2400));}}
    if(!e.set_articulation_plan(plan)) throw std::runtime_error("ARTICULUM plan apply");
    e.note_on(c.melodic?52:50,.88);
    std::vector<double> out(std::size_t(sr)*4u);
    for(std::size_t i=0;i<out.size();++i){
        if(c.melodic&&i>0&&i%std::size_t(sr)==0){static constexpr std::array<int,4> notes{{50,57,62,69}};const auto k=(i/std::size_t(sr))%notes.size();e.note_on(notes[k],.86,false);}
        out[i]=e.tick();
    }
    return out;
}

static double energy(const std::vector<double>& x){double e=0;for(double v:x)e+=v*v;return e;}

int main(int argc,char** argv){
    try{
        const std::filesystem::path out=argc>1?argv[1]:"tts-specimens";std::filesystem::create_directories(out);constexpr unsigned sr=48000;
        std::ofstream manifest(out/"comparative-corpus.tsv");if(!manifest)throw std::runtime_error("cannot open corpus manifest");
        manifest<<"id\tcategory\ttext\texplicit_override\tlogos_energy\tarticulum_energy\n";
        std::uint32_t generation=100;
        for(const auto& c:corpus){
            const auto d=document_for(c,generation++);
            const auto logos=render_logos(c,d,sr);const auto art=render_articulum(c,d,sr);
            const auto logosName=std::string(c.id)+"-logos.wav";const auto artName=std::string(c.id)+"-articulum.wav";
            wav(out/logosName,logos,sr);wav(out/artName,art,sr);
            manifest<<c.id<<'\t'<<c.category<<'\t'<<c.text<<'\t'<<(c.overridePhones?c.overridePhones:"")<<'\t'<<energy(logos)<<'\t'<<energy(art)<<'\n';
        }
        std::cout<<"wrote identical nine-case comparative corpus for LOGOS and ARTICULUM to "<<out.string()<<"\n";
        std::cout<<"Specimens are evidence of execution and comparative timbre only; they do not establish intelligibility, naturalness or semantic effectiveness.\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<"TTS_SPECIMEN_FAIL "<<e.what()<<"\n";return 2;}
}
