#pragma once
#include "spectral_state.hpp"
#include <atomic>

namespace mhac::tts::aperture_engine {
// Host-neutral adapter: fixed eight-phrase audition bank, independent of FV01.
// Lifecycle calls serialized against render and control; one audio writer.
// Control requests may race rendering; competing control writers refuse.
constexpr unsigned hostLimit=4096;
struct StampedTargets { SpectralTargets targets{}; std::uint64_t ticket=0; };
class TargetSnapshot {
    std::atomic<std::uint64_t> seq_{0},ticket_{0};
    std::atomic<double> colour_{0},opening_{.5};
public:
    static_assert(std::atomic<double>::is_always_lock_free && std::atomic<std::uint64_t>::is_always_lock_free);
    void publish(StampedTargets s) noexcept { // single writer, sequential consistency
        seq_.fetch_add(1); colour_.store(s.targets.colour); opening_.store(s.targets.opening);
        ticket_.store(s.ticket); seq_.fetch_add(1);
    }
    bool read(StampedTargets& out) const noexcept {
        auto a=seq_.load(); if(a&1)return false;
        StampedTargets s{{colour_.load(),opening_.load()},ticket_.load()};
        if(seq_.load()!=a)return false;
        out=s;return true;
    }
};
inline foundry3::Score audition_score(std::uint32_t generation) noexcept {
    foundry3::Score s{};s.generation=generation;s.count=8;
    for(unsigned i=0;i<8;++i){
        s.lanes[i].phrase=make_phrase_document(phrase_program_text(i),1,PhrasePlaybackMode::Loop);
        s.lanes[i].patch.pan=-.75+1.5*i/7.;
        s.lanes[i].patch.gain=.65;
    }
    return s;
}
inline bool translate_note(Event& out, unsigned offset, EventKind kind, int id,int channel,int pitch,double value,double cents=0) noexcept {
    if(channel<0||channel>15||pitch<0||pitch>127||id<-1||!foundry3::in(value,0,1)||!std::isfinite(cents))return false;
    if(kind!=EventKind::On&&kind!=EventKind::Off&&kind!=EventKind::Pressure)return false;
    if(kind==EventKind::On&&value==0)kind=EventKind::Off;
    out={offset,kind,{id,static_cast<std::uint8_t>(channel),static_cast<std::uint8_t>(pitch),false},static_cast<unsigned>(channel)%8,value,0,cents};
    return true;
}
class HostBridge {
    Performance engine_{};
    TargetSnapshot pending_,observed_;
    std::atomic_flag control_=ATOMIC_FLAG_INIT;
    std::uint64_t issued_=0,applied_=0;
    std::uint32_t generation_=0;
    unsigned maxFrames_=0;
    std::array<Point,hostLimit+1> c_{},o_{};
    bool latest(StampedTargets& out) const noexcept {
        StampedTargets a,b;
        if(!observed_.read(a)||!pending_.read(b))return false;
        out=b.ticket>a.ticket?b:a;return true;
    }
    static bool valid_host(Queue q) noexcept {return q.count<=hostLimit&&(!q.count||q.points);}
    static Queue prepend(Queue q,std::array<Point,hostLimit+1>& storage,double v) noexcept {
        if(q.count&&q.points[0].offset==0)return q; // offset-zero automation takes precedence
        storage[0]={0,v};for(unsigned i=0;i<q.count;++i)storage[i+1]=q.points[i];
        return {storage.data(),q.count+1};
    }
public:
    bool prepare(double rate,unsigned maxFrames) noexcept {
        if(!foundry3::rate_ok(rate)||!maxFrames||maxFrames>8192||generation_==UINT32_MAX)return false;
        StampedTargets s;if(!latest(s))return false;
        if(!engine_.adopt_stopped(audition_score(generation_+1),rate))return false;
        Point c{0,s.targets.colour},o{0,s.targets.opening};
        if(!engine_.render(nullptr,0,{&c,1},{&o,1}))return false;
        ++generation_;maxFrames_=maxFrames;applied_=s.ticket;observed_.publish(s);return true;
    }
    void deactivate() noexcept { engine_.reset();maxFrames_=0; }
    void release_all() noexcept {engine_.all_notes_off();}
    // Called between process calls; preserve pending/observed spectral state.
    void stop_processing() noexcept {engine_.stop_processing();}
    bool request_state(const std::uint8_t* bytes,std::size_t length) noexcept {
        SpectralTargets s;if(!decode_spectral(bytes,length,s)||control_.test_and_set())return false;
        bool ok=issued_!=UINT64_MAX;
        if(ok)pending_.publish({s,++issued_});
        control_.clear();return ok;
    }
    bool save_state(SpectralState& bytes) const noexcept {
        StampedTargets s;if(!latest(s))return false;return encode_spectral(s.targets,bytes);
    }
    template<class T> bool process(T* l,T* r,unsigned n,Queue c={},Queue o={},EventQueue notes={},EventReport* report=nullptr,std::uint64_t* silence=nullptr,AutomationMode mode=AutomationMode::Step) noexcept {
        if(!maxFrames_||n>maxFrames_||!valid_host(c)||!valid_host(o)||notes.count>hostLimit)return false;
        StampedTargets s;const bool recall=pending_.read(s)&&s.ticket>applied_;
        if(recall){c=prepend(c,c_,s.targets.colour);o=prepend(o,o_,s.targets.opening);}
        if(!engine_.render_planar(l,r,n,c,o,notes,report,silence,mode))return false;
        if(recall)applied_=s.ticket;
        observed_.publish({{engine_.colour(),engine_.opening()},applied_});return true;
    }
};
}
