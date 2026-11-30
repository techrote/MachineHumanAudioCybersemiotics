#pragma once
#include "authoring.hpp"
#include <vector>

namespace mhac::tts::foundry3 {
// All of this is editor/test-side, never touched by the process callback.
enum class HistoryStep { None, Record, Undo, Redo };
template<class Author> class EditHistory {
    static constexpr std::size_t limit=16;
    std::vector<Author> undo_,redo_;
    static void push(std::vector<Author>& v,const Author& a) {
        if(v.size()==limit)v.erase(v.begin());
        v.push_back(a);
    }
public:
    EditHistory(){undo_.reserve(limit);redo_.reserve(limit);}
    void clear(){undo_.clear();redo_.clear();}
    bool available(HistoryStep step) const {
        return step==HistoryStep::Undo?!undo_.empty():step==HistoryStep::Redo?!redo_.empty():false;
    }
    bool prepare(HistoryStep step,const Author& current,Author& candidate) const {
        if(!available(step)||current.generation==std::numeric_limits<std::uint32_t>::max())return false;
        candidate=(step==HistoryStep::Undo?undo_:redo_).back();
        candidate.generation=current.generation+1;
        return true;
    }
    // Called only after the matching processor receipt, never on submission.
    void accept(HistoryStep step,const Author& previous) {
        if(step==HistoryStep::Record){push(undo_,previous);redo_.clear();}
        else if(step==HistoryStep::Undo&&available(step)){push(redo_,previous);undo_.pop_back();}
        else if(step==HistoryStep::Redo&&available(step)){push(undo_,previous);redo_.pop_back();}
    }
};
struct TimelineWindow {
    double origin=0,span=4000;
    unsigned snap=0; // 0, 25 or 125 reference milliseconds
    static constexpr double gutter=94;
    double width(double total) const {return std::max(1.,total-gutter);}
    double x(double ms,double total) const {return gutter+(ms-origin)*width(total)/span;}
    double time(double px,double total) const {return origin+(px-gutter)*span/width(total);}
    double delta(double px,double total) const {return px*span/width(total);}
    double quantize(double ms) const {return snap?std::round(ms/snap)*snap:ms;}
    void fit(double end) {origin=std::clamp(origin,0.,std::max(0.,end-span*.25));}
    void zoom(bool in,double end) {
        const double centre=origin+span*.5;
        span=std::clamp(span*(in?.5:2.),500.,256000.);
        origin=centre-span*.5;fit(end);
    }
    void pan(bool forward,double end){origin+=(forward?1.:-1.)*span*.5;fit(end);}
    void cycle_snap(){snap=snap==0?25:snap==25?125:0;}
};
struct TimelineItem {
    unsigned row=0,index=0,role=0;
    std::uint32_t id=0;
    double begin=0,end=0,rate=1;
    int pitch=0,stress=0;
    Decision decision=Decision::Accepted;
    bool loopEnd=false;
    std::string label;
};
inline std::vector<TimelineItem> timeline_items(const Score& score) {
    std::vector<TimelineItem> result;
    result.reserve(capacity*96);
    for(unsigned row=0;row<score.count;++row) {
        const auto& lane=score.lanes[row];double time=lane.delayMs;
        for(unsigned j=0;j<lane.phrase.count;++j) {
            const auto& f=lane.phrase.performance[j];TimelineItem item{};
            item.row=row;item.index=j;item.role=row;item.begin=time;item.rate=lane.patch.rate;
            item.end=time+f.durationMs/lane.patch.rate;item.pitch=f.pitchCents;item.stress=f.stress;
            item.label=std::string(phone_name(lane.phrase.phones[j]));
            item.loopEnd=j+1==lane.phrase.count&&lane.phrase.mode==PhrasePlaybackMode::Loop;
            result.push_back(item);time=item.end;
        }
    }
    return result;
}
inline std::vector<TimelineItem> timeline_items(const Scenario& scenario,const Dialogue* compiled,unsigned page) {
    std::vector<TimelineItem> result;
    for(unsigned j=page*8;j<scenario.count&&j<page*8+8;++j) {
        const auto& e=scenario.events[j];TimelineItem item{};
        item.row=j-page*8;item.index=j;item.role=e.source;item.id=e.id;
        item.begin=e.atMs;item.end=item.begin;item.decision=Decision::Rejected;
        if(compiled&&j<compiled->receiptCount) {
            item.decision=compiled->receipts[j].decision;
            // Match actual compiled utterance, not an estimate for refused events.
            if(item.decision==Decision::Accepted||item.decision==Decision::Supersedes) {
                for(unsigned k=0;k<compiled->count;++k)if(compiled->utterances[k].id==e.id) {
                    const auto& u=compiled->utterances[k];
                    for(unsigned m=0;m<u.lane.count;++m)item.end+=1000.*u.lane.units[m].frames/compiled->sampleRate;
                    break;
                }
            }
        }
        constexpr std::array<const char*,5> intents{{"say","revise","ack","disagree","interrupt"}};
        constexpr std::array<const char*,4> decisions{{"OK","REJECT","UNRESOLVED","SUPERSEDES"}};
        item.label="#"+std::to_string(e.id)+" "+intents[static_cast<unsigned>(e.intent)]+" "+
                   decisions[static_cast<unsigned>(item.decision)];
        if(e.target)item.label+=" -> #"+std::to_string(e.target);
        result.push_back(item);
    }
    return result;
}
inline double timeline_end(const std::vector<TimelineItem>& items) {
    double end=0;
    for(const auto& i:items)end=std::max(end,i.end);
    return end;
}
inline int timeline_resize_delta(const TimelineWindow& w,const TimelineItem& i,double dx,double width) {
    // Snap effective playback duration, then convert to authored milliseconds.
    const double original=(i.end-i.begin)*i.rate;
    const double effective=std::clamp(w.quantize(i.end-i.begin+w.delta(dx,width)),10./i.rate,4000./i.rate);
    return static_cast<int>(std::lround(effective*i.rate-original));
}
inline unsigned timeline_move_target(const std::vector<TimelineItem>& items,const TimelineItem& selected,double t) {
    unsigned best=selected.index;double distance=std::numeric_limits<double>::infinity();
    for(const auto& i:items)if(i.row==selected.row) {
        const double d=std::abs(t-(i.begin+i.end)*.5);
        if(d<distance){distance=d;best=i.index;}
    }
    return best;
}
inline std::uint32_t timeline_event_time(const TimelineWindow& w,const TimelineItem& i,double dx,double width) {
    return static_cast<std::uint32_t>(std::lround(std::clamp(w.quantize(i.begin+w.delta(dx,width)),0.,60000.)));
}
} // namespace mhac::tts::foundry3
