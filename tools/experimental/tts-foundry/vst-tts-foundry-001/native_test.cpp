#include "logos.hpp"
#include "articulum.hpp"
#include "mono_notes.hpp"
#include <stdexcept>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

using namespace mhac::tts;

static void need(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}

static std::uint64_t hash_samples(const std::vector<double>& x){
    std::uint64_t h=1469598103934665603ull;
    for(double v:x){
        const auto q=static_cast<std::int32_t>(std::llround(std::clamp(v,-1.0,1.0)*1000000.0));
        for(int i=0;i<4;++i){h^=std::uint8_t((std::uint32_t(q)>>(8*i))&255u);h*=1099511628211ull;}
    }
    return h;
}

template<class Engine, class Setup>
static std::vector<double> render(double sr, unsigned block, Setup setup){
    Engine e; need(e.prepare(sr),"prepare"); setup(e); e.note_on(60.0,.8);
    const std::size_t n=static_cast<std::size_t>(sr*2.0); std::vector<double> out; out.reserve(n);
    for(std::size_t i=0;i<n;){
        e.begin_block(); const auto m=std::min<std::size_t>(block,n-i);
        for(std::size_t j=0;j<m;++j){const double y=e.tick();need(std::isfinite(y),"nonfinite sample");need(std::abs(y)<=1.000001,"sample bound");out.push_back(y);}i+=m;
    }
    return out;
}

static std::vector<double> tract_impulse(double sr){
    Articulum e;need(e.prepare(sr),"impulse prepare");ArticulumParameters p{};p.aspiration=0;p.nasal=0;p.gain=1;p.tongueFront=.68f;p.tongueHeight=.58f;p.lipRound=.31f;e.set_parameters(p);e.inject_impulse();
    const std::size_t n=static_cast<std::size_t>(sr*.09);std::vector<double> out;out.reserve(n);
    for(std::size_t i=0;i<n;++i) out.push_back(e.tick());
    return out;
}

struct TestNoteOn { std::int16_t channel=0,pitch=60; float tuning=0,velocity=.8f; std::int32_t noteId=-1; };
struct TestNoteOff { std::int16_t channel=0,pitch=60; std::int32_t noteId=-1; };
struct NoteEngine {
    double midi=0,velocity=0;bool gate=false;unsigned retriggers=0,legatos=0,offs=0;
    void note_on(double m,double v,bool retrigger=true) noexcept {midi=m;velocity=v;gate=true;if(retrigger)++retriggers;else ++legatos;}
    void note_off() noexcept {gate=false;velocity=0;++offs;}
};

static void note_identity_test(){
    MonoNotePriority<4> notes;NoteEngine e;
    need(notes.note_on(TestNoteOn{0,60,0,.8f,1},e),"note 1 on");need(e.gate&&e.midi==60&&notes.active_count()==1,"note 1 owner");
    need(notes.note_on(TestNoteOn{0,64,0,.7f,2},e),"note 2 on");need(e.gate&&e.midi==64&&notes.active_count()==2,"last-note priority");
    need(notes.note_off(TestNoteOff{0,60,1},e),"earlier note off");need(e.gate&&e.midi==64&&notes.active_count()==1,"earlier release preserves later note");
    need(notes.note_off(TestNoteOff{0,64,2},e),"later note off");need(!e.gate&&notes.active_count()==0,"final release");
    need(notes.note_on(TestNoteOn{0,60,0,.8f,3},e),"fallback note on");need(notes.note_on(TestNoteOn{0,67,0,.8f,4},e),"fallback top on");
    need(notes.note_off(TestNoteOff{0,67,4},e),"fallback top off");need(e.gate&&e.midi==60,"fallback to held note");
    need(notes.note_on(TestNoteOn{0,60,0,0.f,3},e),"velocity-zero note on release");need(!e.gate,"velocity-zero release silence");
    notes.clear();need(notes.note_on(TestNoteOn{0,62,0,.5f,-1},e),"anonymous repeated 1");need(notes.note_on(TestNoteOn{0,62,0,.6f,-1},e),"anonymous repeated 2");
    need(notes.note_off(TestNoteOff{0,62,-1},e),"anonymous release latest");need(e.gate&&e.midi==62&&notes.active_count()==1,"anonymous repeated pitch ownership");
    need(notes.note_off(TestNoteOff{0,62,-1},e),"anonymous release prior");need(!e.gate,"anonymous final release");
    need(!notes.note_on(TestNoteOn{0,60,0,std::numeric_limits<float>::quiet_NaN(),5},e),"nonfinite midi velocity rejected");
}

static double band_peak(const std::vector<double>& x,double sr,double lo,double hi){
    double bestF=lo,best=-1;const double step=20.0;
    for(double f=lo;f<=hi;f+=step){
        double re=0,im=0;const double w=2.0*3.14159265358979323846*f/sr;
        for(std::size_t n=0;n<x.size();++n){const double win=0.5-0.5*std::cos(2.0*3.14159265358979323846*double(n)/double(std::max<std::size_t>(1,x.size()-1)));re+=x[n]*win*std::cos(w*double(n));im-=x[n]*win*std::sin(w*double(n));}
        const double mag=re*re+im*im;if(mag>best){best=mag;bestF=f;}
    }
    return bestF;
}



static void articulation_planner_test(){
    auto phrase=make_phrase_document("bad sun moon",50,PhrasePlaybackMode::OneShot);need(phrase.valid(),"articulation source phrase");const auto plan=plan_articulation(phrase);need(plan.valid()&&plan.count==phrase.count,"articulation plan valid");
    bool hasClosure=false,hasFricative=false,hasNasal=false;for(std::size_t i=0;i<plan.count;++i){hasClosure|=plan.frames[i].closure>.7f;hasFricative|=plan.frames[i].fricative>.6f;hasNasal|=plan.frames[i].nasal>.7f;}need(hasClosure&&hasFricative&&hasNasal,"articulation feature coverage");
    Articulum a;need(a.prepare(48000),"articulation engine prepare");need(a.set_articulation_plan(plan),"articulation plan apply");a.note_on(60,.85);double energy=0;for(int i=0;i<96000;++i){const auto y=a.tick();need(std::isfinite(y)&&std::abs(y)<=1.000001,"articulation trajectory bounded");energy+=std::abs(y);}need(energy>1,"articulation trajectory energy");for(std::uint32_t i=0;i<a.tail_samples()+32;++i)(void)a.tick();need(a.tick()==0.0,"articulation trajectory bounded end");
    a.clear_articulation_plan();ArticulumParameters manual{};manual.tongueFront=.1f;manual.tongueHeight=.9f;manual.lipRound=.8f;a.set_parameters(manual);a.note_on(64,.7);double manualEnergy=0;for(int i=0;i<4096;++i)manualEnergy+=std::abs(a.tick());need(manualEnergy>1,"manual tract mode remains independent");
}

static void phrase_authoring_test(){
    auto d=make_phrase_document("hello synth",10,PhrasePlaybackMode::OneShot);need(d.valid()&&d.count>4,"phrase document compile");
    const auto wire=encode_phrase_wire(d);PhraseDocument decoded{};need(decode_phrase_wire(wire,decoded)&&decoded.generation==d.generation&&decoded.count==d.count,"phrase wire roundtrip");
    auto overridden=d;const auto overrideResult=apply_phone_sequence("M A K _ SH I N",overridden);need(overrideResult.accepted&&overridden.count==7&&overridden.phones[4]==Phone::Sh,"pronunciation override");
    auto invalidOverride=d;need(!apply_phone_sequence("M BADTOKEN A",invalidOverride).accepted,"invalid pronunciation override refusal");
    need(edit_phone(d,0,d.phones[0],240,35,700),"phrase phone edit");need(d.performance[0].durationMs==240&&d.performance[0].stress==35&&d.performance[0].pitchCents==700,"phrase edit retained");
    PhraseMailbox box;PhraseCommand a{};a.kind=PhraseCommandKind::Apply;a.generation=10;a.document=d;auto ar=box.submit(a);need(ar.status==PhraseSubmitStatus::Accepted,"phrase accepted");
    auto d2=make_phrase_document("superseding phrase",11,PhrasePlaybackMode::Loop);PhraseCommand b{};b.kind=PhraseCommandKind::Apply;b.generation=11;b.document=d2;auto br=box.submit(b);need(br.status==PhraseSubmitStatus::Superseded&&br.supersededGeneration==10,"phrase supersession explicit");
    PhraseCommand got{};need(box.consume(got)&&got.generation==11&&got.document.mode==PhrasePlaybackMode::Loop,"phrase latest-wins consume");box.mark_applied(got.generation);need(box.applied_generation()==11,"phrase applied generation");
    PhraseCommand cancel{};cancel.kind=PhraseCommandKind::Cancel;cancel.generation=12;auto cr=box.submit(cancel);need(cr.status==PhraseSubmitStatus::Cancelled,"phrase cancellation accepted");need(box.consume(got)&&got.kind==PhraseCommandKind::Cancel&&got.generation==12,"phrase cancellation consume");
    auto stale=box.submit(a);need(stale.status==PhraseSubmitStatus::Rejected,"stale phrase rejected");
    PhraseMailbox pressure;
    for(std::uint32_t g=1;g<=10000;++g){
        auto pd=make_phrase_document("queue pressure phrase",g,PhrasePlaybackMode::Loop);
        PhraseCommand pc{};pc.kind=PhraseCommandKind::Apply;pc.generation=g;pc.document=pd;
        const auto pr=pressure.submit(pc);
        need(pr.status==PhraseSubmitStatus::Accepted||pr.status==PhraseSubmitStatus::Superseded,"queue pressure submit");
    }
    PhraseCommand latest{};need(pressure.consume(latest)&&latest.generation==10000,"queue pressure latest-wins bound");pressure.mark_applied(latest.generation);
    Logos one;need(one.prepare(48000),"one-shot prepare");one.set_document(d);one.note_on(60,.8);double energy=0;for(int i=0;i<96000;++i)energy+=std::abs(one.tick());need(energy>1&&one.tick()==0.0,"one-shot playback ends");
    Logos loop;need(loop.prepare(48000),"loop prepare");loop.set_document(d2);loop.note_on(60,.8);double late=0;for(int i=0;i<96000;++i){const auto y=loop.tick();if(i>72000)late+=std::abs(y);}need(late>1,"loop playback continues");loop.cancel_phrase();need(loop.tick()==0.0,"phrase cancellation silences");
}

int main(){
    articulation_planner_test();
    phrase_authoring_test();
    note_identity_test();
    const auto p=compile_text("The word grows its own mouth! 123"); need(p.valid(),"phonetic plan valid"); need(p.count>8,"phonetic plan population");need(p.unsupported==3,"unsupported character accounting");
    const auto empty=compile_text("1234 !!!"); need(empty.valid(),"fallback plan valid"); need(empty.count==1,"fallback pause");need(empty.unsupported==4,"fallback unsupported accounting");
    std::string oversized(200,'a');const auto clipped=compile_text(oversized);need(clipped.count==96&&clipped.truncated,"phonetic truncation explicit");
    for(double sr:{44100.0,48000.0,88200.0,96000.0}){
        for(unsigned block:{1u,64u,511u}){
            auto l1=render<Logos>(sr,block,[](Logos& e){LogosParameters p{};p.rate=1.13f;p.whisper=.12f;p.formantShiftSemitones=-2.f;e.set_parameters(p);e.set_plan(compile_text("machine voice becomes song"));});
            auto l2=render<Logos>(sr,block,[](Logos& e){LogosParameters p{};p.rate=1.13f;p.whisper=.12f;p.formantShiftSemitones=-2.f;e.set_parameters(p);e.set_plan(compile_text("machine voice becomes song"));});
            need(hash_samples(l1)==hash_samples(l2),"LOGOS determinism");
            auto a1=render<Articulum>(sr,block,[](Articulum& e){ArticulumParameters p{};p.tongueFront=.7f;p.tongueHeight=.62f;p.lipRound=.38f;p.nasal=.12f;e.set_parameters(p);});
            auto a2=render<Articulum>(sr,block,[](Articulum& e){ArticulumParameters p{};p.tongueFront=.7f;p.tongueHeight=.62f;p.lipRound=.38f;p.nasal=.12f;e.set_parameters(p);});
            need(hash_samples(a1)==hash_samples(a2),"ARTICULUM determinism");
            double ep=0;for(double v:l1)ep+=v*v;need(ep>1e-5,"LOGOS energy");
            ep=0;for(double v:a1)ep+=v*v;need(ep>1e-5,"ARTICULUM energy");
        }
    }
    Logos live;need(live.prepare(48000),"live prepare");live.set_plan(compile_text("first phrase"));live.note_on(64,.7);double before=0,after=0;
    for(int i=0;i<24000;++i){if(i==12000){need(live.enqueue_plan(compile_text("second altered phrase")),"live phrase enqueue");}if((i%256)==0)live.begin_block();const double y=live.tick();if(i<12000)before+=std::abs(y);else after+=std::abs(y);}need(before>1&&after>1,"live phrase energy");
    Articulum longrun;need(longrun.prepare(48000),"longrun prepare");auto longPhrase=make_phrase_document("long duration articulation stability",900,PhrasePlaybackMode::Loop);need(longrun.set_articulation_plan(plan_articulation(longPhrase)),"longrun articulation plan");longrun.note_on(48,.9);for(int i=0;i<48000*30;++i){const double y=longrun.tick();need(std::isfinite(y)&&std::abs(y)<=1.000001,"longrun stability");}
    for(double sr:{44100.0,48000.0,88200.0,96000.0}){
        Articulum release;need(release.prepare(sr),"release prepare");ArticulumParameters q{};q.aspiration=.8f;release.set_parameters(q);release.note_on(60,.9);for(std::size_t i=0;i<std::size_t(sr*.05);++i)(void)release.tick();release.note_off();double post=0;for(std::uint32_t i=0;i<release.tail_samples()+16;++i){const double y=release.tick();if(i>=release.tail_samples())post=std::max(post,std::abs(y));}need(post==0.0,"ARTICULUM bounded exact tail silence");
    }
    std::array<std::array<double,3>,4> peaks{};const std::array<double,4> rates{{44100,48000,88200,96000}};
    for(std::size_t i=0;i<rates.size();++i){const auto x=tract_impulse(rates[i]);peaks[i]={{band_peak(x,rates[i],150,1200),band_peak(x,rates[i],1200,2600),band_peak(x,rates[i],2600,4200)}};}
    for(std::size_t i=1;i<peaks.size();++i)for(std::size_t b=0;b<3;++b)need(std::abs(peaks[i][b]-peaks[1][b])<=60.0,"ARTICULUM resonance drift across sample rates");
    LogosParameters lp{};lp.gain=std::numeric_limits<float>::quiet_NaN();Logos finiteL;finiteL.set_parameters(lp);need(std::isfinite(finiteL.parameters().gain),"LOGOS nonfinite parameter defense");
    ArticulumParameters ap{};ap.aspiration=std::numeric_limits<float>::infinity();Articulum finiteA;finiteA.set_parameters(ap);need(std::isfinite(finiteA.parameters().aspiration),"ARTICULUM nonfinite parameter defense");
    std::cout << "VST-TTS-FOUNDRY-002 native PASS: explicit planner outcomes, deterministic multi-rate/block render, bounded release silence, fixed-rate tract resonance, finite parameter defense\n";
}
