#pragma once
#include "project_wire.hpp"
#include "workshop_presets.hpp"
#include "temperament.hpp"
#include "canon.hpp"
#include <atomic>
#include <charconv>
#include <iomanip>
#include <sstream>
#include <string>
#include <utility>

namespace mhac::tts::foundry3 {
enum class Action : std::uint8_t { Apply, Audition, Cancel, PreviewLane };
template<class Plan> struct Packet {
    Plan plan{};
    std::array<double,4> params{{.8,0,0,0}};
    std::uint32_t epoch=0;
    Action action=Action::Apply;
    std::uint32_t restoreEpoch=0;
    unsigned auditionLane=capacity; // transient; never serialized
};
// SPSC triple buffer: producer and consumer each own one slot. Multiple
// controller/host producers must serialize externally, never on audio thread.
// Consumer may read returned packet until its next successful consume().
template<class T> class PlanMailbox {
    static_assert(std::atomic<unsigned>::is_always_lock_free,"lock-free mailbox required");
    std::array<T,3> slots_{};
    std::atomic<unsigned> middle_{1};
    unsigned back_=2,front_=0;
    static constexpr unsigned dirty=4;
public:
    // The producer owns the returned displaced slot until its next publish.
    // A dirty displaced slot was actually superseded, not consumed.
    const T* publish(const T& value) noexcept {
        slots_[back_]=value;
        const auto previous=middle_.exchange(back_|dirty,std::memory_order_acq_rel);
        back_=previous&3u;
        return (previous&dirty)?&slots_[back_]:nullptr;
    }
    const T* consume() noexcept {
        if(!(middle_.load(std::memory_order_acquire)&dirty))return nullptr;
        front_=middle_.exchange(front_,std::memory_order_acq_rel)&3u;
        return &slots_[front_];
    }
};
// One audio writer, non-audio readers. Publish a coherent completed-block
// parameter snapshot including the last restore applied by that writer.
// All fields are atomic; sequential consistency deliberately avoids a
// weak-memory seqlock proof. Only readers retry, never the process callback.
struct SavedParameters {
    std::array<double,4> params{{.8,0,0,0}};
    std::uint32_t restoreEpoch=0;
};
class ParameterSnapshot {
    static_assert(std::atomic<std::uint64_t>::is_always_lock_free,"lock-free sequence required");
    static_assert(std::atomic<double>::is_always_lock_free,"lock-free parameters required");
    std::atomic<std::uint64_t> sequence_{0};
    std::array<std::atomic<double>,4> params_{};
    std::atomic<std::uint32_t> restoreEpoch_{0};
public:
    ParameterSnapshot() noexcept {
        for(unsigned i=0;i<4;++i)params_[i].store(i==0?.8:0.);
    }
    void publish(const SavedParameters& s) noexcept {
        sequence_.fetch_add(1);
        for(unsigned i=0;i<4;++i)params_[i].store(s.params[i]);
        restoreEpoch_.store(s.restoreEpoch);
        sequence_.fetch_add(1);
    }
    SavedParameters read() const noexcept {
        for(;;) {
            const auto before=sequence_.load();
            if(before&1u)continue;
            SavedParameters s{};
            for(unsigned i=0;i<4;++i)s.params[i]=params_[i].load();
            s.restoreEpoch=restoreEpoch_.load();
            if(before==sequence_.load())return s;
        }
    }
};
inline bool retune_lanes(Score& s,unsigned mask,unsigned divisions,double root,int step) noexcept {
    std::array<double,8> offsets{};
    for(unsigned i=0;i<capacity;++i) offsets[i]=s.lanes[i].patch.pitch;
    if(!temperament_offsets(s.count,mask,divisions,root,step,offsets))return false;
    for(unsigned i=0;i<s.count;++i) if(mask&(1u<<i))s.lanes[i].patch.pitch=offsets[i];
    return true;
}
inline constexpr std::array<const char*,2> temperamentNames{{"nineteen-lanterns","thirty-one-glass"}};
inline Score poly_preset(unsigned preset) {
    if(preset==8||preset==9) {
        auto s=workshop_poly(preset==8?2u:3u);
        (void)retune_lanes(s,255,preset==8?19u:31u,preset==8?-2.: -4.,preset==8?1:3);
        for(unsigned i=0;i<s.count;++i) {
            auto& l=s.lanes[i];
            l.patch.excitation=preset==8?Excitation::Hybrid:(i==7?Excitation::Breath:Excitation::Harmonic);
            l.patch.gain=.6;
            for(unsigned j=0;j<l.phrase.count;++j)l.phrase.performance[j].pitchCents=0;
        }
        return s;
    }
    if(preset>=4)return workshop_poly(preset-4);
    Score s{};s.count=8;
    constexpr std::array<const char*,8> texts{{"signal calls","echo returns","a word in the air","another word arrives",
        "we make a mouth","we make a world","shape becomes song","the song becomes light"}};
    for(unsigned i=0;i<s.count;++i) {
        auto& l=s.lanes[i];
        l.phrase=make_phrase_document(preset==3?"a shi ka ru":texts[i],1,
            preset>=2?PhrasePlaybackMode::Loop:PhrasePlaybackMode::OneShot);
        l.patch.pan=-.85+1.7*i/7;l.patch.character=.7+.1*i;
        l.patch.pitch=double(i)-3;l.patch.gain=.75;
        l.patch.excitation=preset==3?Excitation::Breath:static_cast<Excitation>(i%3);
        l.delayMs=preset==0?i*900:preset==1?0:preset==2?i*145:i*80;
        l.patch.rate=preset==3?.65+.25*i:1;
    }
    return s;
}
inline Scenario semantic_preset(unsigned preset) {
    if(preset>=4)return workshop_semantic(preset-4);
    Scenario s{};s.roleCount=4;
    s.roles[0].patch.pan=-.75;s.roles[0].style=Style::Spoken;
    s.roles[1].patch.pan=.75;s.roles[1].style=Style::Melodic;s.roles[1].note=64;
    s.roles[2].patch.character=1.5;s.roles[2].style=Style::Breathy;
    s.roles[3].style=Style::Cue;s.roles[3].note=55;
    auto event=[&](std::uint32_t id,std::uint32_t target,std::uint32_t at,unsigned source,Intent kind,Knowledge knowledge) {
        auto& e=s.events[s.count++];e.id=id;e.target=target;e.atMs=at;e.source=source;e.intent=kind;e.knowledge=knowledge;
    };
    event(1,0,0,0,Intent::Statement,Knowledge::Asserted);
    event(2,1,800,1,Intent::Disagree,Knowledge::Uncertain);
    event(3,1,1750,0,Intent::Revision,Knowledge::Asserted);
    event(4,3,2900,2,Intent::Acknowledge,Knowledge::Asserted);
    event(5,0,3600,1,Intent::Statement,Knowledge::Unknown);
    event(6,5,4800,3,Intent::Interrupt,Knowledge::Unknown);
    event(7,0,5300,1,Intent::Statement,Knowledge::Uncertain);
    if(preset==1) {
        s.roles[0].style=Style::Rhythmic;s.roles[1].style=Style::Abstract;s.roles[2].style=Style::Cue;
    } else if(preset==2) {
        s.rules.statement[0]=make_phrase_document("a window in a dream");
        s.rules.relation[0]=make_phrase_document("not a window a door");
        s.rules.relation[2]=make_phrase_document("another dream");
    } else if(preset==3) {
        s.roles[0].style=Style::Breathy;s.roles[1].style=Style::Cue;
        s.events[2].knowledge=Knowledge::Uncertain;
        s.events[4].target=42;s.events[4].intent=Intent::Acknowledge; // intentionally unresolved
    }
    return s;
}
inline std::string trim(std::string_view s) {
    const auto a=s.find_first_not_of(" \t\r\n");
    if(a==std::string_view::npos)return {};
    return std::string(s.substr(a,s.find_last_not_of(" \t\r\n")-a+1));
}
struct Command {
    std::string arguments,text,phones;
    bool hasText=false;
};
inline bool split_command(std::string_view source,Command& result) {
    if(source.size()>2048)return false;
    const auto a=source.find('|');
    if(a==std::string_view::npos){result.arguments=trim(source);return true;}
    result.arguments=trim(source.substr(0,a));result.hasText=true;
    const auto b=source.find('|',a+1);
    result.text=trim(source.substr(a+1,b==std::string_view::npos?source.size()-a-1:b-a-1));
    if(b!=std::string_view::npos) {
        if(source.find('|',b+1)!=std::string_view::npos)return false;
        result.phones=trim(source.substr(b+1));
    }
    return true;
}
inline bool done(std::istringstream& stream) {stream>>std::ws;return stream.eof();}
inline bool phrase_from(const Command& c,PhraseDocument& result,std::uint32_t gen,bool loop=false) {
    if(!c.hasText||c.text.empty())return false;
    auto p=make_phrase_document(c.text,gen,loop?PhrasePlaybackMode::Loop:PhrasePlaybackMode::OneShot);
    if(!c.phones.empty()) {
        auto q=apply_phone_sequence(c.phones,p);
        if(!q.accepted||q.truncated)return false;
        // The explicit override supplies the pronunciation for unsupported spelling.
        p.unsupported=0;
        if(c.text.size()<p.text.size())p.truncated=false;
    }
    if(!p.valid()||p.truncated||p.unsupported)return false;
    result=p;return true;
}
inline bool edit_command(Score& score,std::string_view text,std::string& status) {
    if(score.generation==std::numeric_limits<std::uint32_t>::max()){status="Generation exhausted";return false;}
    Command c{};
    if(!split_command(text,c)){status="Malformed command";return false;}
    auto s=score;const auto gen=score.generation+1;
    std::istringstream in(c.arguments);in.imbue(std::locale::classic());std::string op;in>>op;
    unsigned lane=0;
    if(op=="lane") {
        Patch p{};double delay=0;unsigned loop=0,mode=0;
        if(!(in>>lane>>p.pitch>>p.pan>>p.gain>>p.character>>p.rate>>delay>>loop>>mode)||
           !done(in)||lane>=s.count||loop>1||mode>2||!foundry3::in(delay,0,60000)) {status="Invalid lane fields";return false;}
        p.excitation=static_cast<Excitation>(mode);
        if(!p.valid()||!phrase_from(c,s.lanes[lane].phrase,gen,loop!=0)){status="Invalid patch or phrase";return false;}
        s.lanes[lane].patch=p;s.lanes[lane].delayMs=delay;
    } else if(op=="lanephrase") {
        if(!(in>>lane)||!done(in)||lane>=s.count||
           !phrase_from(c,s.lanes[lane].phrase,gen,s.lanes[lane].phrase.mode==PhrasePlaybackMode::Loop)){
            status="Invalid lane phrase / pronunciation";return false;
        }
    } else if(op=="lanepatch") {
        Patch patch{};double delay=0;unsigned loop=0,mode=0;
        if(!(in>>lane>>patch.pitch>>patch.pan>>patch.gain>>patch.character>>patch.rate>>delay>>loop>>mode)||
           !done(in)||c.hasText||lane>=s.count||loop>1||mode>2||!foundry3::in(delay,0,60000)){
            status="Invalid lane controls";return false;
        }
        patch.excitation=static_cast<Excitation>(mode);
        if(!patch.valid()){status="Lane patch outside bounds";return false;}
        auto& l=s.lanes[lane];l.patch=patch;l.delayMs=delay;
        l.phrase.mode=loop?PhrasePlaybackMode::Loop:PhrasePlaybackMode::OneShot;
        l.phrase.generation=gen;
    } else if(op=="move") {
        unsigned from=0,to=0;
        if(!(in>>lane>>from>>to)||!done(in)||c.hasText||lane>=s.count||
           from>=s.lanes[lane].phrase.count||to>=s.lanes[lane].phrase.count||from==to){
            status="Invalid phone move";return false;
        }
        auto& p=s.lanes[lane].phrase;
        const auto rotate=[&](auto& values) {
            if(from<to)std::rotate(values.begin()+from,values.begin()+from+1,values.begin()+to+1);
            else std::rotate(values.begin()+to,values.begin()+from,values.begin()+from+1);
        };
        rotate(p.phones);rotate(p.performance);p.generation=gen;
    } else if(op=="phone") {
        unsigned index=0,duration=0;int stress=0,pitch=0;std::string token;Phone phone{};
        if(!(in>>lane>>index>>duration>>stress>>pitch>>token)||!done(in)||c.hasText||
           lane>=s.count||duration<10||duration>4000||stress<-100||stress>100||pitch<-2400||pitch>2400||
           !parse_phone_token(token,phone)||!edit_phone(s.lanes[lane].phrase,index,phone,static_cast<std::uint16_t>(duration),
           static_cast<std::int8_t>(stress),static_cast<std::int16_t>(pitch))) {status="Invalid phone edit";return false;}
        s.lanes[lane].phrase.generation=gen;
    } else if(op=="slice") {
        // Half-open range, preserving each phone and its performance tuple.
        unsigned first=0,count=0;std::string operation;
        if(!(in>>lane>>first>>count>>operation)||c.hasText||lane>=s.count||count==0) {
            status="Invalid phone selection";return false;
        }
        auto& p=s.lanes[lane].phrase;
        if(first>=p.count||count>unsigned(p.count)-first) {status="Phone range outside phrase";return false;}
        const unsigned end=first+count;
        if(operation=="reverse") {
            if(!done(in)){status="Unexpected reverse arguments";return false;}
            std::reverse(p.phones.begin()+first,p.phones.begin()+end);
            std::reverse(p.performance.begin()+first,p.performance.begin()+end);
        } else if(operation=="repeat") {
            if(!done(in)||count>p.phones.size()-p.count){status="Repeat exceeds phone capacity";return false;}
            std::move_backward(p.phones.begin()+end,p.phones.begin()+p.count,p.phones.begin()+p.count+count);
            std::move_backward(p.performance.begin()+end,p.performance.begin()+p.count,p.performance.begin()+p.count+count);
            std::copy_n(p.phones.begin()+first,count,p.phones.begin()+end);
            std::copy_n(p.performance.begin()+first,count,p.performance.begin()+end);
            p.count=static_cast<std::uint16_t>(p.count+count);
        } else if(operation=="left"||operation=="right") {
            if(!done(in)||(operation=="left"?first==0:end==p.count)){status="Move crosses phrase boundary";return false;}
            if(operation=="left") {
                std::rotate(p.phones.begin()+first-1,p.phones.begin()+first,p.phones.begin()+end);
                std::rotate(p.performance.begin()+first-1,p.performance.begin()+first,p.performance.begin()+end);
            } else {
                std::rotate(p.phones.begin()+first,p.phones.begin()+end,p.phones.begin()+end+1);
                std::rotate(p.performance.begin()+first,p.performance.begin()+end,p.performance.begin()+end+1);
            }
        } else if(operation=="duration"||operation=="pitch"||operation=="stress") {
            int delta=0;
            if(!(in>>delta)||!done(in)||delta<-4000||delta>4000){status="Invalid performance delta";return false;}
            for(unsigned j=first;j<end;++j) {
                auto& f=p.performance[j];
                if(operation=="duration") {
                    const int x=int(f.durationMs)+delta;
                    if(x<10||x>4000){status="Duration outside bounds";return false;}
                    f.durationMs=static_cast<std::uint16_t>(x);
                } else if(operation=="pitch") {
                    const int x=int(f.pitchCents)+delta;
                    if(x<-2400||x>2400){status="Pitch outside bounds";return false;}
                    f.pitchCents=static_cast<std::int16_t>(x);
                } else {
                    const int x=int(f.stress)+delta;
                    if(x<-100||x>100){status="Stress outside bounds";return false;}
                    f.stress=static_cast<std::int8_t>(x);
                }
            }
        } else if(operation=="scale") {
            double factor=0;
            if(!(in>>factor)||!done(in)||!foundry3::in(factor,.1,10)){status="Invalid duration scale";return false;}
            for(unsigned j=first;j<end;++j) {
                const auto x=std::lround(p.performance[j].durationMs*factor);
                if(x<10||x>4000){status="Scaled duration outside bounds";return false;}
                p.performance[j].durationMs=static_cast<std::uint16_t>(x);
            }
        } else {status="Unknown slice operation";return false;}
        p.generation=gen;
    } else if(op=="copy") {
        unsigned dst=0;
        if(!(in>>lane>>dst)||!done(in)||c.hasText||lane>=s.count||dst>=s.count){status="Invalid copy";return false;}
        s.lanes[dst]=s.lanes[lane];s.lanes[dst].phrase.generation=gen;
    } else if(op=="reverse") {
        if(!(in>>lane)||!done(in)||c.hasText||lane>=s.count){status="Invalid reverse";return false;}
        auto& p=s.lanes[lane].phrase;std::reverse(p.phones.begin(),p.phones.begin()+p.count);
        std::reverse(p.performance.begin(),p.performance.begin()+p.count);p.generation=gen;
    } else if(op=="group") {
        unsigned mask=0;double transpose=0,multiplier=1,delay=0;
        if(!(in>>mask>>transpose>>multiplier>>delay)||!done(in)||c.hasText||mask==0||mask>=256||
           !std::isfinite(transpose)||!std::isfinite(multiplier)||!std::isfinite(delay)){status="Invalid group transform";return false;}
        for(unsigned i=0;i<s.count;++i)if(mask&(1u<<i)) {
            auto& l=s.lanes[i];l.patch.pitch+=transpose;l.patch.rate*=multiplier;l.delayMs+=delay;
            if(!l.patch.valid()||!foundry3::in(l.delayMs,0,60000)){status="Group transform outside bounds";return false;}
        }
    } else if(op=="canon") {
        unsigned mask=0,grid=0;double bpm=0;int start=0,stride=0;
        std::array<double,8> delays{};
        for(unsigned i=0;i<s.count;++i)delays[i]=s.lanes[i].delayMs;
        if(!(in>>mask>>bpm>>grid>>start>>stride)||!done(in)||c.hasText||
           !canon_delays(s.count,mask,bpm,grid,start,stride,delays)){
            status="Invalid canon (mask, BPM, ticks per beat, start tick, stride)";return false;
        }
        for(unsigned i=0;i<s.count;++i)if(mask&(1u<<i))s.lanes[i].delayMs=delays[i];
    } else if(op=="shape") {
        unsigned mask=0;double gain0=0,gain1=0,pan0=0,pan1=0;
        std::array<double,8> gains{},pans{};
        for(unsigned i=0;i<s.count;++i){gains[i]=s.lanes[i].patch.gain;pans[i]=s.lanes[i].patch.pan;}
        if(!(in>>mask>>gain0>>gain1>>pan0>>pan1)||!done(in)||c.hasText||
           !lane_shape(s.count,mask,gain0,gain1,pan0,pan1,gains,pans)){
            status="Invalid shape (mask, gain start/end, pan start/end)";return false;
        }
        for(unsigned i=0;i<s.count;++i)if(mask&(1u<<i)){s.lanes[i].patch.gain=gains[i];s.lanes[i].patch.pan=pans[i];}
    } else if(op=="temperament") {
        unsigned mask=0,divisions=0;double root=0;int step=0;
        if(!(in>>mask>>divisions>>root>>step)||!done(in)||c.hasText||
           !retune_lanes(s,mask,divisions,root,step)){status="Invalid temperament (mask, 5..96 divisions, root semitones, step)";return false;}
    } else if(op=="preset") {
        unsigned n=0;
        if(!(in>>n)||!done(in)||c.hasText||n>=10){status="Preset 0..9";return false;}
        s=poly_preset(n);
    } else {status="Unknown command (lane, lanephrase, lanepatch, phone, move, slice, copy, reverse, group, canon, shape, temperament, preset)";return false;}
    s.generation=gen;CompiledScore prepared{};
    if(!compile_score(s,48000,prepared)){status="Score compilation rejected";return false;}
    score=s;status="Edited score generation "+std::to_string(gen);return true;
}
inline bool edit_command(Scenario& scenario,std::string_view text,std::string& status) {
    if(scenario.generation==std::numeric_limits<std::uint32_t>::max()){status="Generation exhausted";return false;}
    Command c{};if(!split_command(text,c)){status="Malformed command";return false;}
    auto s=scenario;const auto gen=s.generation+1;
    std::istringstream in(c.arguments);in.imbue(std::locale::classic());std::string op;in>>op;
    unsigned index=0;
    if(op=="role") {
        Role r{};unsigned note=0,style=0;
        if(!(in>>index>>note>>r.patch.pan>>r.patch.gain>>r.patch.character>>r.patch.rate>>style)||
           !done(in)||c.hasText||index>=s.roleCount||note>127||style>5||!r.patch.valid()){status="Invalid role";return false;}
        r.note=static_cast<std::uint8_t>(note);r.style=static_cast<Style>(style);s.roles[index]=r;
    } else if(op=="rolepatch"||op=="addrole") {
        if(op=="addrole") {
            if(!done(in)||c.hasText||s.roleCount>=roleCapacity){status="Role capacity reached";return false;}
            s.roles[s.roleCount++]=Role{};
        } else {
            unsigned note=0,style=0;double pitch=0,pan=0,gain=0,character=0,rate=0;
            if(!(in>>index>>note>>pitch>>pan>>gain>>character>>rate>>style)||
               !done(in)||c.hasText||index>=s.roleCount||note>127||style>5){
                status="Invalid role controls";return false;
            }
            auto& r=s.roles[index];r.note=static_cast<std::uint8_t>(note);r.style=static_cast<Style>(style);
            r.patch.pitch=pitch;r.patch.pan=pan;r.patch.gain=gain;r.patch.character=character;r.patch.rate=rate;
            if(!r.patch.valid()){status="Role patch outside bounds";return false;}
        }
    } else if(op=="eventmeta"||op=="eventnew") {
        std::uint32_t id=0,ms=0,target=0;unsigned source=0,intent=0,knowledge=0;
        if(op=="eventmeta"&&(!(in>>id)||!id)){status="Select a unique event";return false;}
        if(!(in>>source>>ms>>intent>>knowledge>>target)||!done(in)||c.hasText||
           source>=s.roleCount||ms>60000||intent>4||knowledge>2){status="Invalid event metadata";return false;}
        unsigned found=eventCapacity;
        if(op=="eventnew") {
            if(s.count>=eventCapacity){status="Event capacity reached";return false;}
            // Never reuse an ID still referred to by any surviving authored event.
            std::uint32_t high=target;
            for(unsigned j=0;j<s.count;++j)high=std::max({high,s.events[j].id,s.events[j].target});
            if(high==std::numeric_limits<std::uint32_t>::max()){status="Event ID exhausted";return false;}
            id=high+1;found=s.count++;s.events[found]=Event{};s.events[found].id=id;
        } else {
            for(unsigned j=0;j<s.count;++j)if(s.events[j].id==id){
                if(found!=eventCapacity){status="Ambiguous event ID";return false;}found=j;
            }
            if(found==eventCapacity){status="Unknown event ID";return false;}
        }
        auto& e=s.events[found];e.source=source;e.atMs=ms;e.intent=static_cast<Intent>(intent);
        e.knowledge=static_cast<Knowledge>(knowledge);e.target=target;
        std::stable_sort(s.events.begin(),s.events.begin()+s.count,[](const Event& x,const Event& y){return x.atMs<y.atMs;});
    } else if(op=="eventphrase"||op=="clearphrase") {
        std::uint32_t id=0;unsigned found=eventCapacity;
        if(!(in>>id)||!id||!done(in)){status="Select a unique event";return false;}
        for(unsigned j=0;j<s.count;++j)if(s.events[j].id==id){
            if(found!=eventCapacity){status="Ambiguous event ID";return false;}found=j;
        }
        if(found==eventCapacity){status="Unknown event ID";return false;}
        auto& e=s.events[found];
        if(op=="clearphrase"){
            if(c.hasText){status="Unexpected phrase";return false;}
            e.overridePhrase=false;e.phrase=PhraseDocument{};
        } else {
            if(!phrase_from(c,e.phrase,gen)){status="Invalid event phrase / pronunciation";return false;}
            e.overridePhrase=true;
        }
    } else if(op=="retime") {
        std::uint32_t id=0,ms=0;
        if(!(in>>id>>ms)||!done(in)||c.hasText||!id||ms>60000){status="Invalid retime";return false;}
        unsigned found=eventCapacity;
        for(unsigned j=0;j<s.count;++j)if(s.events[j].id==id) {
            if(found!=eventCapacity){status="Ambiguous event ID";return false;}found=j;
        }
        if(found==eventCapacity){status="Unknown event ID";return false;}
        s.events[found].atMs=ms;
        std::stable_sort(s.events.begin(),s.events.begin()+s.count,[](const Event& a,const Event& b){return a.atMs<b.atMs;});
    } else if(op=="style") {
        unsigned style=0;
        if(!(in>>index>>style)||!done(in)||c.hasText||index>=s.roleCount||style>5){status="Invalid style";return false;}
        s.roles[index].style=static_cast<Style>(style);
    } else if(op=="event") {
        Event e{};unsigned kind=0,knowledge=0;
        if(!(in>>index>>e.id>>e.source>>e.atMs>>kind>>knowledge>>e.target)||!done(in)||
           index>s.count||index>=eventCapacity||!e.id||e.source>=s.roleCount||e.atMs>60000||kind>4||knowledge>2){
            status="Invalid event fields";return false;
        }
        e.intent=static_cast<Intent>(kind);e.knowledge=static_cast<Knowledge>(knowledge);
        if(c.hasText&&!c.text.empty()) {
            e.overridePhrase=true;if(!phrase_from(c,e.phrase,gen)){status="Invalid event phrase";return false;}
        }
        if(index==s.count)++s.count;
        s.events[index]=e;
        // Canonical chronological order, stable on equal times.
        std::stable_sort(s.events.begin(),s.events.begin()+s.count,[](const Event& a,const Event& b){return a.atMs<b.atMs;});
    } else if(op=="rule") {
        if(!(in>>index)||!done(in)||index>=7){status="Invalid rule 0..6";return false;}
        auto& p=index<3?s.rules.statement[index]:s.rules.relation[index-3];
        if(!phrase_from(c,p,gen)){status="Invalid rule phrase";return false;}
    } else if(op=="remove") {
        if(!(in>>index)||!done(in)||c.hasText||index>=s.count){status="Invalid event slot";return false;}
        for(unsigned i=index;i+1<s.count;++i)s.events[i]=s.events[i+1];
        s.events[--s.count]=Event{};
    } else if(op=="phone") {
        unsigned unit=0,duration=0;int stress=0,pitch=0;std::string token;Phone phone{};
        if(!(in>>index>>unit>>duration>>stress>>pitch>>token)||!done(in)||c.hasText||index>=s.count||
           !s.events[index].overridePhrase||duration<10||duration>4000||stress<-100||stress>100||
           pitch<-2400||pitch>2400||!parse_phone_token(token,phone)||
           !edit_phone(s.events[index].phrase,unit,phone,static_cast<std::uint16_t>(duration),static_cast<std::int8_t>(stress),static_cast<std::int16_t>(pitch))){
            status="Phone edit requires valid event override";return false;
        }
        s.events[index].phrase.generation=gen;
    } else if(op=="preset") {
        unsigned n=0;if(!(in>>n)||!done(in)||c.hasText||n>=8){status="Preset 0..7";return false;}
        s=semantic_preset(n);
    } else {status="Unknown command (role, rolepatch, addrole, event, eventnew, eventmeta, eventphrase, clearphrase, retime, style, rule, phone, remove, preset)";return false;}
    s.generation=gen;
    auto p=std::make_unique<Dialogue>();
    if(!scenario_valid(s)||!compile_dialogue(s,48000,*p)){status="Scenario compilation rejected";return false;}
    scenario=s;status="Edited scenario generation "+std::to_string(gen);return true;
}
inline std::string phone_summary(const PhraseDocument& p) {
    std::string s;
    for(unsigned i=0;i<p.count&&s.size()<95;++i) {
        if(i)s+=" ";
        s+=phone_name(p.phones[i]);s+=":";s+=std::to_string(p.performance[i].durationMs);
    }
    return s;
}
inline std::string row_summary(const Score& s,unsigned i) {
    if(i>=s.count)return {};
    const auto& l=s.lanes[i];
    return std::to_string(i)+"  +"+std::to_string(static_cast<unsigned>(l.delayMs))+"ms  "+
        (l.phrase.mode==PhrasePlaybackMode::Loop?"LOOP  ":"ONCE  ")+std::string(l.phrase.text.data())+
        "  |  "+phone_summary(l.phrase);
}
inline std::string row_summary(const Scenario& s,unsigned i,const Dialogue* compiled) {
    if(i>=s.count)return {};
    const auto& e=s.events[i];
    constexpr std::array<const char*,5> names{{"statement","revision","ack","disagree","interrupt"}};
    constexpr std::array<const char*,3> knowledge{{"asserted","unknown","uncertain"}};
    constexpr std::array<const char*,4> decisions{{"accepted","rejected","unresolved","supersedes"}};
    const auto k=static_cast<unsigned>(e.intent),n=static_cast<unsigned>(e.knowledge);
    std::string out=std::to_string(i)+"  t="+std::to_string(e.atMs)+"ms #"+std::to_string(e.id)+" src "+
        std::to_string(e.source)+" "+(k<names.size()?names[k]:"invalid")+" "+
        (n<knowledge.size()?knowledge[n]:"invalid")+" -> #"+std::to_string(e.target);
    if(compiled&&i<compiled->receiptCount)out+="  ["+std::string(decisions[static_cast<unsigned>(compiled->receipts[i].decision)])+" rule "+std::to_string(compiled->receipts[i].rule)+"]";
    if(e.overridePhrase)out+=" | "+std::string(e.phrase.text.data());
    return out;
}
} // namespace mhac::tts::foundry3
