#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace mhac::tts::foundry3 {
struct Identity {
    std::int32_t id=-1;
    std::uint8_t channel=0,pitch=60;
    bool internal=false; // audition/transport identities never alias host MIDI IDs
    bool valid() const noexcept { return id>=-1&&channel<16&&pitch<128; }
};
inline bool same(Identity a,Identity b) noexcept {
    return a.internal==b.internal && a.channel==b.channel && (a.id>=0 ? b.id==a.id : b.id==-1&&a.pitch==b.pitch);
}
// VST3 note-on tuning is in cents. Bound the musical extension to one
// octave either way; nonfinite host events are rejected before processing.
inline double note_tuning_semitones(double cents) noexcept {
    return std::isfinite(cents)?std::clamp(cents,-1200.,1200.)/100.:0.;
}
// Transient last-note priority for the contextual instrument. Identity does
// not include tuning: note-off must release the original note regardless of
// the note-off tuning field. Preserve each held note's original offset.
class TriggerNotes {
    struct Entry { Identity key{}; double transpose=0; };
    std::array<Entry,32> keys_{};
    unsigned count_=0;
    void erase(unsigned i) noexcept {
        for(unsigned j=i+1;j<count_;++j)keys_[j-1]=keys_[j];
        --count_;
    }
public:
    void clear() noexcept {count_=0;}
    bool empty() const noexcept {return count_==0;}
    double latest_transpose() const noexcept {return count_?keys_[count_-1].transpose:0.;}
    void press(Identity k,double cents=0) noexcept {
        if(k.id>=0)for(unsigned i=0;i<count_;++i)if(same(k,keys_[i].key)){erase(i);break;}
        if(count_==keys_.size())erase(0);
        keys_[count_++]={k,double(k.pitch)-60.+note_tuning_semitones(cents)};
    }
    bool release(Identity k) noexcept {
        for(unsigned i=0;i<count_;++i)if(same(k,keys_[i].key)){erase(i);return true;}
        return false;
    }
};
} // namespace mhac::tts::foundry3
