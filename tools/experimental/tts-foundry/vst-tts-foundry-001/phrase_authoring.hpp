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
enum class PhraseCommandKind : std::uint8_t { Apply=0, Cancel=1 };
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
        if(command.generation==0||(command.kind==PhraseCommandKind::Apply&&(!command.document.valid()||command.document.generation!=command.generation))){out.status=PhraseSubmitStatus::Rejected;return out;}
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
