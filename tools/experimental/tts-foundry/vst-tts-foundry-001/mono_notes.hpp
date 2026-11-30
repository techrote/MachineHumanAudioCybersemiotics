#pragma once
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace mhac::tts {

template<std::size_t Capacity=32>
class MonoNotePriority {
    struct Slot {
        bool active=false;
        std::int32_t noteId=-1;
        std::int16_t channel=0;
        std::int16_t pitch=0;
        double midi=60.0;
        double velocity=0.0;
        std::uint64_t order=0;
    };
    std::array<Slot,Capacity> slots_{};
    std::uint64_t serial_=1;
    static constexpr std::size_t npos=Capacity;

    std::size_t current_index() const noexcept {
        std::size_t best=npos;std::uint64_t order=0;
        for(std::size_t i=0;i<Capacity;++i)if(slots_[i].active&&(best==npos||slots_[i].order>order)){best=i;order=slots_[i].order;}
        return best;
    }
    std::size_t free_index() const noexcept {
        for(std::size_t i=0;i<Capacity;++i)if(!slots_[i].active)return i;
        return npos;
    }
    std::size_t id_index(std::int32_t id) const noexcept {
        if(id<0)return npos;
        for(std::size_t i=0;i<Capacity;++i)if(slots_[i].active&&slots_[i].noteId==id)return i;
        return npos;
    }
    std::size_t release_index(std::int16_t channel,std::int16_t pitch,std::int32_t id) const noexcept {
        if(id>=0)return id_index(id);
        std::size_t best=npos;std::uint64_t order=0;
        for(std::size_t i=0;i<Capacity;++i)if(slots_[i].active&&slots_[i].channel==channel&&slots_[i].pitch==pitch&&(best==npos||slots_[i].order>order)){best=i;order=slots_[i].order;}
        return best;
    }
    static bool valid_key(std::int16_t channel,std::int16_t pitch) noexcept {return channel>=0&&channel<16&&pitch>=0&&pitch<=127;}
    template<class Engine>
    void apply_current(Engine& engine,bool retrigger) const noexcept {
        const auto i=current_index();if(i!=npos)engine.note_on(slots_[i].midi,slots_[i].velocity,retrigger);else engine.note_off();
    }
    template<class Engine>
    bool release(std::int16_t channel,std::int16_t pitch,std::int32_t id,Engine& engine) noexcept {
        if(!valid_key(channel,pitch))return false;
        const auto before=current_index();const auto i=release_index(channel,pitch,id);if(i==npos)return true;
        slots_[i].active=false;
        if(i==before)apply_current(engine,false);
        return true;
    }
public:
    void clear() noexcept {for(auto& s:slots_)s=Slot{};serial_=1;}
    std::size_t active_count() const noexcept {std::size_t n=0;for(const auto& s:slots_)if(s.active)++n;return n;}

    template<class NoteOn,class Engine>
    bool note_on(const NoteOn& n,Engine& engine) noexcept {
        if(!std::isfinite(double(n.velocity))||n.velocity<0.f||n.velocity>1.f||!valid_key(n.channel,n.pitch))return false;
        if(n.velocity<=0.f)return release(n.channel,n.pitch,n.noteId,engine);
        if(!std::isfinite(double(n.tuning)))return false;
        const auto before=current_index();
        auto i=id_index(n.noteId);const bool repeated=i!=npos;
        if(i==npos) i=free_index();
        if(i==npos) return false;
        slots_[i].active=true;slots_[i].noteId=n.noteId;slots_[i].channel=n.channel;slots_[i].pitch=n.pitch;
        slots_[i].midi=double(n.pitch)+double(n.tuning)/100.0;slots_[i].velocity=double(n.velocity);slots_[i].order=serial_++;
        engine.note_on(slots_[i].midi,slots_[i].velocity,before==npos||repeated);
        return true;
    }

    template<class NoteOff,class Engine>
    bool note_off(const NoteOff& n,Engine& engine) noexcept {return release(n.channel,n.pitch,n.noteId,engine);}
};

} // namespace mhac::tts
