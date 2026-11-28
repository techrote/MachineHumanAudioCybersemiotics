#pragma once
#include "phonetics.hpp"
#include <algorithm>
#include <array>
#include <atomic>
#include <cstdint>
#include <cmath>
#include <cstring>
#include <string_view>

namespace mhac::tts {

constexpr std::size_t kPhraseTextCapacity = 256;
constexpr std::uint32_t kPhraseDocumentVersion = 2;

enum class PhrasePlaybackMode : std::uint8_t { OneShot=0, Loop=1 };
enum class PhraseCommandKind : std::uint8_t { Apply=0, Cancel=1, Audition=2 };
enum class PhraseSubmitStatus : std::uint8_t { Accepted=0, Rejected=1, Superseded=2, Cancelled=3 };

struct PhonePerformance {
    std::uint16_t durationMs = 100;
    std::int8_t stress = 0;
    std::int16_t pitchCents = 0;
};

struct PhraseDocument {
    std::uint32_t version = kPhraseDocumentVersion;
    std::uint32_t generation = 1;
    std::uint16_t count = 0;
    std::uint16_t textBytes = 0;
    std::uint16_t unsupported = 0;
    PhrasePlaybackMode mode = PhrasePlaybackMode::OneShot;
    bool truncated = false;
    std::array<char,kPhraseTextCapacity> text{};
    std::array<Phone,96> phones{};
    std::array<PhonePerformance,96> performance{};

    bool valid() const noexcept {
        if(version!=kPhraseDocumentVersion||generation==0||count==0||count>phones.size()||textBytes>=text.size())return false;
        if(mode!=PhrasePlaybackMode::OneShot&&mode!=PhrasePlaybackMode::Loop)return false;
        if(text[textBytes]!='\0')return false;
        for(std::size_t i=0;i<count;++i){
            const auto& p=performance[i];
            if(p.durationMs<10||p.durationMs>4000||p.stress<-100||p.stress>100||p.pitchCents<-2400||p.pitchCents>2400)return false;
        }
        return true;
    }
};

inline PhraseDocument make_phrase_document(std::string_view text,std::uint32_t generation=1,PhrasePlaybackMode mode=PhrasePlaybackMode::OneShot) noexcept {
    PhraseDocument d{};d.generation=generation?generation:1;d.mode=mode;
    const auto n=std::min(text.size(),d.text.size()-1);std::memcpy(d.text.data(),text.data(),n);d.text[n]='\0';d.textBytes=static_cast<std::uint16_t>(n);if(n<text.size())d.truncated=true;
    const auto plan=compile_text(text);d.count=plan.count;d.unsupported=plan.unsupported;d.truncated=d.truncated||plan.truncated;
    for(std::size_t i=0;i<plan.count;++i){d.phones[i]=plan.phones[i];const auto seconds=std::clamp(double(spec(plan.phones[i]).duration),.01,4.0);d.performance[i].durationMs=static_cast<std::uint16_t>(std::lround(seconds*1000.0));}
    return d;
}

inline PhraseDocument make_program_document(unsigned index,std::uint32_t generation=1) noexcept {
    return make_phrase_document(phrase_program_text(index),generation,PhrasePlaybackMode::OneShot);
}

inline bool edit_phone(PhraseDocument& d,std::size_t index,Phone phone,std::uint16_t durationMs,std::int8_t stress,std::int16_t pitchCents) noexcept {
    if(index>=d.count||durationMs<10||durationMs>4000||stress<-100||stress>100||pitchCents<-2400||pitchCents>2400)return false;
    d.phones[index]=phone;d.performance[index]={durationMs,stress,pitchCents};return true;
}

inline std::string_view phone_name(Phone p) noexcept {
    switch(p){
        case Phone::Pause:return "_"; case Phone::A:return "A"; case Phone::E:return "E"; case Phone::I:return "I"; case Phone::O:return "O"; case Phone::U:return "U"; case Phone::Schwa:return "AH";
        case Phone::B:return "B"; case Phone::D:return "D"; case Phone::G:return "G"; case Phone::K:return "K"; case Phone::P:return "P"; case Phone::T:return "T"; case Phone::M:return "M"; case Phone::N:return "N";
        case Phone::R:return "R"; case Phone::L:return "L"; case Phone::F:return "F"; case Phone::V:return "V"; case Phone::S:return "S"; case Phone::Z:return "Z"; case Phone::Sh:return "SH"; case Phone::Ch:return "CH";
        case Phone::Th:return "TH"; case Phone::H:return "H"; case Phone::W:return "W"; case Phone::Y:return "Y"; case Phone::J:return "J"; case Phone::Ng:return "NG";
    }
    return "?";
}
inline bool parse_phone_token(std::string_view token,Phone& out) noexcept {
    const auto eq=[&](std::string_view x) noexcept {
        if(token.size()!=x.size())return false;
        for(std::size_t i=0;i<x.size();++i){
            char a=token[i],b=x[i];if(a>='a'&&a<='z')a=char(a-'a'+'A');if(b>='a'&&b<='z')b=char(b-'a'+'A');if(a!=b)return false;
        }
        return true;
    };
    static constexpr std::array<Phone,30> phones{{Phone::Pause,Phone::A,Phone::E,Phone::I,Phone::O,Phone::U,Phone::Schwa,Phone::B,Phone::D,Phone::G,Phone::K,Phone::P,Phone::T,Phone::M,Phone::N,Phone::R,Phone::L,Phone::F,Phone::V,Phone::S,Phone::Z,Phone::Sh,Phone::Ch,Phone::Th,Phone::H,Phone::W,Phone::Y,Phone::J,Phone::Ng,Phone::Pause}};
    for(Phone p:phones)if(eq(phone_name(p))){out=p;return true;}
    if(eq("PAUSE")){out=Phone::Pause;return true;}
    if(eq("SCHWA")){out=Phone::Schwa;return true;}
    return false;
}
struct PhoneSequenceResult { bool accepted=false; bool truncated=false; std::uint16_t count=0; };
inline PhoneSequenceResult apply_phone_sequence(std::string_view sequence,PhraseDocument& d) noexcept {
    PhoneSequenceResult r{};std::size_t i=0;std::uint16_t count=0;
    while(i<sequence.size()){
        while(i<sequence.size()&&(sequence[i]==' '||sequence[i]=='\t'||sequence[i]=='\n'||sequence[i]==','||sequence[i]=='/'||sequence[i]=='|'))++i;
        if(i>=sequence.size())break;
        const auto start=i;while(i<sequence.size()&&sequence[i]!=' '&&sequence[i]!='\t'&&sequence[i]!='\n'&&sequence[i]!=','&&sequence[i]!='/'&&sequence[i]!='|')++i;
        Phone p{};if(!parse_phone_token(sequence.substr(start,i-start),p))return r;
        if(count>=d.phones.size()){r.truncated=true;return r;}
        d.phones[count]=p;const auto seconds=std::clamp(double(spec(p).duration),.01,4.0);d.performance[count]={static_cast<std::uint16_t>(std::lround(seconds*1000.0)),0,0};++count;
    }
    if(!count) return r;
    d.count=count;
    r.accepted=true;
    r.count=count;
    return r;
}

constexpr std::size_t kPhraseWireBytes=852;
using PhraseWireBytes=std::array<std::uint8_t,kPhraseWireBytes>;
inline void phrase_put_u16(PhraseWireBytes& b,std::size_t& o,std::uint16_t v) noexcept {b[o++]=std::uint8_t(v&255u);b[o++]=std::uint8_t(v>>8);}
inline void phrase_put_i16(PhraseWireBytes& b,std::size_t& o,std::int16_t v) noexcept {phrase_put_u16(b,o,static_cast<std::uint16_t>(v));}
inline void phrase_put_u32(PhraseWireBytes& b,std::size_t& o,std::uint32_t v) noexcept {for(unsigned j=0;j<4;++j)b[o++]=std::uint8_t((v>>(8*j))&255u);}
inline bool phrase_get_u16(const PhraseWireBytes& b,std::size_t& o,std::uint16_t& v) noexcept {if(o+2>b.size())return false;v=std::uint16_t(b[o])|(std::uint16_t(b[o+1])<<8);o+=2;return true;}
inline bool phrase_get_i16(const PhraseWireBytes& b,std::size_t& o,std::int16_t& v) noexcept {std::uint16_t u=0;if(!phrase_get_u16(b,o,u))return false;v=static_cast<std::int16_t>(u);return true;}
inline bool phrase_get_u32(const PhraseWireBytes& b,std::size_t& o,std::uint32_t& v) noexcept {if(o+4>b.size())return false;v=0;for(unsigned j=0;j<4;++j)v|=std::uint32_t(b[o++])<<(8*j);return true;}
inline PhraseWireBytes encode_phrase_wire(const PhraseDocument& d) noexcept {
    PhraseWireBytes b{};std::size_t o=0;b[o++]='P';b[o++]='H';b[o++]='0';b[o++]='2';phrase_put_u32(b,o,d.version);phrase_put_u32(b,o,d.generation);phrase_put_u16(b,o,d.count);phrase_put_u16(b,o,d.textBytes);phrase_put_u16(b,o,d.unsupported);b[o++]=static_cast<std::uint8_t>(d.mode);b[o++]=d.truncated?1u:0u;
    for(char c:d.text) b[o++]=static_cast<std::uint8_t>(c);
    for(Phone p:d.phones) b[o++]=static_cast<std::uint8_t>(p);
    for(const auto& p:d.performance) phrase_put_u16(b,o,p.durationMs);
    for(const auto& p:d.performance) b[o++]=static_cast<std::uint8_t>(p.stress);
    for(const auto& p:d.performance) phrase_put_i16(b,o,p.pitchCents);
    return b;
}
inline bool decode_phrase_wire(const PhraseWireBytes& b,PhraseDocument& d) noexcept {
    if(b[0]!='P'||b[1]!='H'||b[2]!='0'||b[3]!='2') return false;
    std::size_t o=4;
    PhraseDocument out{};
    if(!phrase_get_u32(b,o,out.version) ||
       !phrase_get_u32(b,o,out.generation) ||
       !phrase_get_u16(b,o,out.count) ||
       !phrase_get_u16(b,o,out.textBytes) ||
       !phrase_get_u16(b,o,out.unsupported) ||
       o+2>b.size()) return false;
    out.mode=static_cast<PhrasePlaybackMode>(b[o++]);
    out.truncated=b[o++]!=0;
    if(o+out.text.size()+out.phones.size()>b.size()) return false;
    for(auto& c:out.text) c=static_cast<char>(b[o++]);
    for(auto& p:out.phones){
        const auto v=b[o++];
        if(v>static_cast<std::uint8_t>(Phone::Ng)) return false;
        p=static_cast<Phone>(v);
    }
    for(auto& p:out.performance) if(!phrase_get_u16(b,o,p.durationMs)) return false;
    if(o+out.performance.size()>b.size()) return false;
    for(auto& p:out.performance) p.stress=static_cast<std::int8_t>(b[o++]);
    for(auto& p:out.performance) if(!phrase_get_i16(b,o,p.pitchCents)) return false;
    if(o!=b.size()||!out.valid()) return false;
    d=out;
    return true;
}

struct PhraseCommand {
    PhraseCommandKind kind=PhraseCommandKind::Apply;
    std::uint32_t generation=1;
    PhraseDocument document{};
};

struct PhraseSubmitResult {
    PhraseSubmitStatus status=PhraseSubmitStatus::Rejected;
    std::uint32_t generation=0;
    std::uint32_t supersededGeneration=0;
};

// Latest-wins UI/control -> audio transport. No allocation, wait, mutex or host call on audio thread.
class PhraseMailbox {
    std::array<PhraseCommand,3> slots_{};
    std::atomic<unsigned> middle_{1};
    unsigned back_=2,front_=0;
    std::atomic<std::uint32_t> pending_{0},applied_{0};
    static constexpr unsigned dirty=4;
public:
    PhraseMailbox() noexcept {for(auto& s:slots_)s=PhraseCommand{};}
    PhraseSubmitResult submit(const PhraseCommand& command) noexcept {
        PhraseSubmitResult out{};out.generation=command.generation;
        if(command.generation==0||(command.kind!=PhraseCommandKind::Apply&&command.kind!=PhraseCommandKind::Cancel&&command.kind!=PhraseCommandKind::Audition)||((command.kind==PhraseCommandKind::Apply||command.kind==PhraseCommandKind::Audition)&&(!command.document.valid()||command.document.generation!=command.generation))){out.status=PhraseSubmitStatus::Rejected;return out;}
        const auto prior=pending_.load(std::memory_order_acquire);const auto applied=applied_.load(std::memory_order_acquire);
        if(command.generation<=prior){out.status=PhraseSubmitStatus::Rejected;return out;}
        slots_[back_]=command;back_=middle_.exchange(back_|dirty,std::memory_order_acq_rel)&3u;pending_.store(command.generation,std::memory_order_release);
        if(prior>applied){out.status=PhraseSubmitStatus::Superseded;out.supersededGeneration=prior;}else out.status=command.kind==PhraseCommandKind::Cancel?PhraseSubmitStatus::Cancelled:PhraseSubmitStatus::Accepted;
        return out;
    }
    bool consume(PhraseCommand& command) noexcept {
        if(!(middle_.load(std::memory_order_acquire)&dirty))return false;
        front_=middle_.exchange(front_,std::memory_order_acq_rel)&3u;command=slots_[front_];return true;
    }
    void mark_applied(std::uint32_t generation) noexcept {applied_.store(generation,std::memory_order_release);}
    std::uint32_t pending_generation() const noexcept {return pending_.load(std::memory_order_acquire);}
    std::uint32_t applied_generation() const noexcept {return applied_.load(std::memory_order_acquire);}
};

} // namespace mhac::tts
