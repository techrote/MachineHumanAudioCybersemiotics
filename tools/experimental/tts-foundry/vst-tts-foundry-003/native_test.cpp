#include "plugin_state.hpp"
#include "workshop_timeline.hpp"
#include "canon_specimens.hpp"
#include <thread>
#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

using namespace mhac::tts;
using namespace mhac::tts::foundry3;
namespace fs=std::filesystem;
void check(bool condition,const char* what) {
    if(!condition){std::cerr<<"FAIL: "<<what<<'\n';std::exit(1);}
}
void safe(Stereo s) {
    check(std::isfinite(s.l)&&std::isfinite(s.r)&&std::abs(s.l)<=1&&std::abs(s.r)<=1,"finite bounded audio");
}
Score score(bool loop=true) {
    Score s{};s.count=8;
    constexpr std::array<const char*,8> texts{{"signal calls","echo returns","we make a word","we make a world",
        "a shape of air","a mouth of light","turn into song","then into silence"}};
    for(unsigned i=0;i<s.count;++i) {
        auto& l=s.lanes[i];
        l.phrase=make_phrase_document(texts[i],1,loop?PhrasePlaybackMode::Loop:PhrasePlaybackMode::OneShot);
        l.patch.pan=-.85+1.7*i/7;
        l.patch.character=.7+.1*i;
        l.patch.pitch=double(i)-3;
        l.patch.excitation=static_cast<Excitation>(i%3);
        l.delayMs=0;
        check(edit_phone(l.phrase,0,l.phrase.phones[0],static_cast<std::uint16_t>(120+i*10),20,static_cast<std::int16_t>(i*40)),"edit phone");
    }
    return s;
}
Scenario scenario() {
    Scenario s{};s.roleCount=3;
    s.roles[0].patch.pan=-.65;s.roles[0].style=Style::Spoken;
    s.roles[1].patch.pan=.65;s.roles[1].style=Style::Melodic;s.roles[1].note=64;
    s.roles[2].patch.character=1.5;s.roles[2].style=Style::Breathy;
    auto add=[&](std::uint32_t id,std::uint32_t target,std::uint32_t at,unsigned source,Intent intent,Knowledge knowledge) {
        auto& e=s.events[s.count++];e.id=id;e.target=target;e.atMs=at;e.source=source;e.intent=intent;e.knowledge=knowledge;
    };
    add(1,0,0,0,Intent::Statement,Knowledge::Asserted);
    add(2,1,600,1,Intent::Disagree,Knowledge::Uncertain);
    add(3,1,1250,0,Intent::Revision,Knowledge::Asserted);
    add(4,3,2400,2,Intent::Acknowledge,Knowledge::Asserted);
    add(5,0,3100,1,Intent::Statement,Knowledge::Unknown);
    add(6,123,4000,2,Intent::Acknowledge,Knowledge::Unknown);
    add(7,5,4200,0,Intent::Revision,Knowledge::Asserted); // Wrong source.
    add(8,5,4400,2,Intent::Interrupt,Knowledge::Unknown);
    add(9,0,5000,1,Intent::Statement,Knowledge::Uncertain);
    auto& e=s.events[s.count-1];e.overridePhrase=true;e.phrase=make_phrase_document("perhaps a different hue");
    return s;
}
void poly_tests() {
    for(double sr:{44100.,48000.,96000.}) {
        auto s=score();
        auto e=std::make_unique<Polyphoneme>();
        check(e->adopt_stopped(s,sr),"score adopt");
        check(!e->adopt_stopped(s,sr),"stale score refusal");
        check(!e->note_on({1,0,60},0,std::numeric_limits<double>::quiet_NaN()),"NaN refusal");
        check(e->note_on({1,0,60},0,.8)&&e->note_on({2,0,60},1,.8),"same-pitch distinct IDs");
        check(e->note_off({1,0,60})&&e->owns({2,0,60})&&!e->owns({1,0,60}),"note-ID-aware release");
        check(!e->note_off({1,0,60}),"repeated release refusal");
        for(int i=0;i<static_cast<int>(sr*.021);++i)safe(e->tick());
        check(e->active()==1,"only other note remains");
        e->reset();
        for(int i=0;i<8;++i)check(e->note_on({i,0,60},static_cast<unsigned>(i),.9),"admit 8 voices");
        check(e->note_off({3,0,60}),"mark preferred victim");
        check(e->note_on({8,0,60},0,.9)&&e->active()==8&&e->steals()==1,"bounded steal");
        check(!e->owns({3,0,60})&&e->owns({0,0,60})&&!e->note_off({3,0,60}),"release-first victim");
        check(e->note_on({9,0,60},0,.9)&&!e->owns({0,0,60}),"oldest active victim");
        check(e->note_on({9,0,61},2,.9)&&e->active()==8,"retrigger explicit identity");
        e->all_notes_off();
        for(int i=0;i<static_cast<int>(sr*.021);++i)safe(e->tick());
        check(e->active()==0&&e->tick().l==0&&e->tick().r==0,"bounded release exact silence");
        check(e->note_on({-1,2,60},0,.6)&&e->note_on({-1,2,60},1,.6),"anonymous same pitch");
        check(e->note_off({-1,2,60})&&e->owns({-1,2,60}),"anonymous FIFO");
        check(e->note_off({-1,2,60})&&!e->owns({-1,2,60}),"anonymous second release");
        e->reset();
        check(e->note_on({2000000000,15,55,true},0,.8),"internal audition note");
        check(!e->note_off({2000000000,15,55})&&e->owns({2000000000,15,55,true}),"host cannot release internal note");
        check(e->note_on({2000000000,15,55},1,.8)&&e->active()==2,"host and internal ID coexist");
        check(e->note_off({2000000000,15,55})&&e->owns({2000000000,15,55,true}),"host release isolated");
        auto bad=s;bad.generation=2;bad.lanes[0].patch.rate=std::numeric_limits<double>::infinity();
        check(!e->adopt_stopped(bad,sr)&&e->generation()==1,"invalid candidate leaves score unchanged");
        s.generation=2;s.lanes[0].delayMs=50;
        check(e->adopt_stopped(s,sr)&&e->active()==0,"supersession clears old runtime");
        check(e->note_on({2,0,60},0,1),"delayed voice");
        for(unsigned i=0;i<static_cast<unsigned>(sr*.05);++i){auto v=e->tick();check(v.l==0&&v.r==0,"delayed silence");}
        double energy=0;
        for(unsigned i=0;i<4096;++i){auto v=e->tick();safe(v);energy+=v.l*v.l+v.r*v.r;}
        check(energy>1e-8,"nontrivial delayed audio");
    }
    auto a=std::make_unique<Polyphoneme>(),b=std::make_unique<Polyphoneme>();auto s=score();
    check(a->adopt_stopped(s,48000)&&b->adopt_stopped(s,48000),"independent instances");
    check(a->note_on({1,0,60},0,1)&&b->note_on({1,0,60},0,1),"deterministic start");
    for(unsigned i=0;i<16384;++i){auto x=a->tick(),y=b->tick();check(x.l==y.l&&x.r==y.r,"same-instance deterministic replay");}
    a->reset();check(b->active()==1,"instance isolation");
}
void pressure_voice_tests() {
    auto a=std::make_unique<Polyphoneme>(),b=std::make_unique<Polyphoneme>();
    auto s=score();const Identity note{77,0,60};
    check(a->adopt_stopped(s,48000)&&b->adopt_stopped(s,48000),"pressure score adopt");
    check(a->note_on(note,0,.5)&&b->note_on(note,0,.5),"pressure comparison note");
    for(unsigned i=0;i<512;++i){auto x=a->tick(),y=b->tick();check(x.l==y.l&&x.r==y.r,"unmodulated parity");}
    check(b->note_pressure({78,0,60},1)==0&&b->note_pressure({77,1,60},1)==0,"pressure ownership isolation");
    check(b->note_pressure(note,1)==1,"explicit pressure applied");
    double energy=0;
    for(unsigned i=1;i<=480;++i){
        const double gain=1+std::min(1.,double(i)/240.);
        const auto x=a->tick(),y=b->tick();safe(y);
        check(std::abs(y.l-x.l*gain)<1e-12&&std::abs(y.r-x.r*gain)<1e-12,"voice pressure acoustic ramp");
        energy+=x.l*x.l+x.r*x.r;
    }
    check(energy>1e-8,"nontrivial pressure specimen");
    check(b->note_pressure({-1,0,60},0)==1,"anonymous pressure release");
    for(unsigned i=1;i<=480;++i){
        const double gain=2-std::min(1.,double(i)/240.);
        const auto x=a->tick(),y=b->tick();safe(y);
        check(std::abs(y.l-x.l*gain)<1e-12&&std::abs(y.r-x.r*gain)<1e-12,"voice pressure acoustic return");
    }
    check(b->note_off(note)&&b->note_pressure(note,1)==0,"released voice cannot be retargeted");
    b->reset();
    check(b->note_on({77,0,60,true},0,.5)&&b->note_on(note,1,.5),"internal/host coexist");
    check(b->note_pressure(note,1)==1&&b->note_pressure({-1,0,60},0)==1,"internal audition pressure isolation");
    check(b->note_on({78,0,60},0,.5)&&b->note_pressure({-1,0,60},1)==2,"anonymous pressure broadcast");
    std::cout<<"POLYPHONEME_PRESSURE_NATIVE_PASS\n";
}
void dialogue_tests() {
    auto s=scenario();
    auto a=std::make_unique<SemanticVoices>(),b=std::make_unique<SemanticVoices>();
    check(a->adopt_stopped(s,48000)&&b->adopt_stopped(s,48000),"dialogue adopt");
    const auto& p=a->compiled();
    check(p.receiptCount==9&&p.count==7,"receipt population");
    check(p.receipts[0].decision==Decision::Accepted&&p.receipts[1].decision==Decision::Accepted,"assert/disagree");
    check(p.receipts[2].decision==Decision::Supersedes&&p.receipts[2].target==1,"revision lineage");
    check(p.receipts[5].decision==Decision::Unresolved&&p.receipts[6].decision==Decision::Rejected,"unresolved/rejected explicit");
    check(p.receipts[7].decision==Decision::Supersedes&&p.receipts[8].rule==7,"interrupt and lexical override");
    a->play();b->play();double energy=0;unsigned frames=0;
    while(a->active()&&frames<48000*20) {
        auto x=a->tick(),y=b->tick();safe(x);check(x.l==y.l&&x.r==y.r,"deterministic dialogue replay");
        energy+=x.l*x.l+x.r*x.r;++frames;
    }
    check(!a->active()&&!b->active()&&energy>1e-6,"nontrivial dialogue ends");
    check(a->tick().l==0&&a->tick().r==0,"dialogue eventual silence");
    a->play();for(unsigned i=0;i<2400;++i)a->tick();a->cancel();
    check(!a->active()&&a->tick().l==0,"explicit cancel");
    s.generation=2;s.events[1].atMs=90000;
    check(!a->adopt_stopped(s,48000),"unsorted event timeline rejected");
}
void performance_tests() {
    // A repeated replacement can occur before the previous residue fades.
    // Convex mixing bounds even a pathological constant, same-sign input.
    Declick residue{};(void)residue.mix({.5,-.5});
    for(unsigned i=0;i<100000;++i) {
        if(i%3==0)residue.retire(192000);
        const auto x=residue.mix({.5,-.5});
        check(x.l<=.500000000001&&x.l>=.499999999999&&x.r>=-.500000000001&&x.r<=-.499999999999,
              "repeated residue cannot accumulate");
    }
    for(double sr:{8000.,44100.,48000.,96000.,192000.}) {
        auto sc=score(false);sc.count=1;auto& lane=sc.lanes[0];
        lane.phrase=make_phrase_document("a",1,PhrasePlaybackMode::OneShot);
        for(unsigned i=0;i<lane.phrase.count;++i)
            check(edit_phone(lane.phrase,i,Phone::A,400,0,0),"performance vowel");
        lane.delayMs=50;
        auto p=std::make_unique<Polyphoneme>();
        check(p->adopt_stopped(sc,sr),"performance score");
        check(p->note_on({1,0,60},0,.8,sr*.04),"seek into delay");
        const auto delay=static_cast<unsigned>(std::llround(sr*.01));
        for(unsigned i=0;i<delay;++i){auto x=p->tick();check(x.l==0&&x.r==0,"remaining delay");}
        Stereo last{};double energy=0;
        for(unsigned i=0;i<static_cast<unsigned>(sr*.03);++i){last=p->tick();safe(last);energy+=last.l*last.l;}
        check(energy>1e-9,"post-delay seek signal");
        check(p->note_on({1,0,72},0,.8),"explicit retrigger");
        auto first=p->tick();
        check(first.l==last.l&&first.r==last.r,"poly retrigger preserves previous mixed sample");
        for(unsigned j=0;j<200;++j) {
            check(p->note_on({1,0,60},0,.8),"rapid retrigger");
            safe(p->tick());
        }
        p->all_notes_off();
        for(unsigned j=0;j<static_cast<unsigned>(sr*.025);++j)safe(p->tick());
        check(p->active()==0&&p->tick().l==0,"poly residual finite");
        check(!p->note_on({2,0,60},0,1,sr*100),"completed one-shot seek remains silent");
        CompiledLane cl{};check(compile_lane(lane,sr,cl),"seek fixture compile");
        double total=0;for(unsigned i=0;i<cl.count;++i)total+=cl.units[i].frames;
        // Irregular tempo boundaries. The independently accumulated reference
        // clock must cross the authored one-shot extent within one step.
        p->reset();check(p->note_on({6,0,60},0,.8),"timing fixture start");
        constexpr std::array<double,4> bpms{{80.,240.,137.,60.}};
        constexpr std::array<unsigned,4> blocks{{17u,251u,63u,109u}};
        double elapsed=0,lastStep=0;unsigned blocksRun=0;
        while(p->active()&&elapsed<cl.delay+total+8) {
            const auto j=blocksRun++%4;check(p->set_tempo(bpms[j],true),"timing tempo");lastStep=bpms[j]/120.;
            for(unsigned k=0;k<blocks[j]&&p->active();++k){safe(p->tick());elapsed+=lastStep;}
        }
        const double error=elapsed-(cl.delay+total);
        check(!p->active()&&error>=-1e-5&&error<=lastStep+1e-5,"bounded cumulative tempo error");
        std::cout<<"WORKSHOP_M5_TIMING rate="<<sr<<" blocks="<<blocksRun<<" reference_error_frames="<<error<<" last_step="<<lastStep<<"\n";
        cl.loop=true;
        unsigned a=0,b=0;double af=0,bf=0,ad=0,bd=0;
        check(locate_lane(cl,cl.delay+7,a,af,ad)&&locate_lane(cl,cl.delay+total*10000+7,b,bf,bd)&&
              a==b&&af==bf&&ad==bd,"bounded loop seek modulo");
        Scenario dialogue{};dialogue.roleCount=2;dialogue.count=3;
        for(unsigned i=0;i<3;++i) {
            auto& e=dialogue.events[i];e.id=i+1;e.atMs=i*50;e.source=i==2?1:0;
            e.knowledge=Knowledge::Asserted;e.overridePhrase=true;e.phrase=lane.phrase;
        }
        dialogue.events[1].target=1;dialogue.events[1].intent=Intent::Revision;
        dialogue.events[2].target=2;dialogue.events[2].intent=Intent::Interrupt;
        auto q=std::make_unique<SemanticVoices>();
        check(q->adopt_stopped(dialogue,sr),"performance dialogue");
        q->play();
        for(unsigned i=0;i<static_cast<unsigned>(sr*.05);++i){last=q->tick();safe(last);}
        check(q->owns_event(1),"pre-revision authority");
        first=q->tick();safe(first);
        check(first.l==last.l&&first.r==last.r&&!q->owns_event(1)&&q->owns_event(2),"revision declick and authority revocation");
        q->play_at(sr*.125);
        check(!q->owns_event(1)&&!q->owns_event(2)&&q->owns_event(3),"seek reconstructs contextual order");
        energy=0;for(unsigned i=0;i<static_cast<unsigned>(sr*.03);++i){last=q->tick();safe(last);energy+=last.l*last.l;}
        check(energy>1e-9,"seek fresh acoustic state");
        q->release();check(!q->owns_event(3),"release revokes authority immediately");
        first=q->tick();check(first.l==last.l&&first.r==last.r,"release continuity");
        for(unsigned i=0;i<static_cast<unsigned>(sr*.005);++i)safe(q->tick());
        check(!q->active()&&q->tick().l==0&&q->tick().r==0,"bounded semantic residue");
        q->play_at(sr*100);check(q->tick().l==0&&!q->active(),"completed dialogue seek silence");
    }
    std::cout<<"WORKSHOP_M4_NATIVE_PASS bounded residues, immediate authority revocation, delay and loop seek, five rates\n";
}
void wire_tests() {
    auto s=score();
    auto bytes=encode_score(s);Score decoded{};
    check(!bytes.empty()&&decode_score(bytes,decoded)&&encode_score(decoded)==bytes,"exact PP01 authored state");
    check(decoded.lanes[7].phrase.performance[0].pitchCents==280,"edited phone retained");
    auto truncated=bytes;truncated.pop_back();check(!decode_score(truncated,decoded),"truncated PP01");
    auto extra=bytes;extra.push_back(0);check(!decode_score(extra,decoded),"trailing PP01 data");
    auto invalid=bytes;invalid[8]=255;check(!decode_score(invalid,decoded),"invalid lane count");
    invalid=bytes;invalid[9+19]=2;check(!decode_score(invalid,decoded),"noncanonical PH02 flag");
    auto d=scenario();auto db=encode_scenario(d);Scenario other{};
    check(!db.empty()&&decode_scenario(db,other)&&encode_scenario(other)==db,"exact SV01 authored state including rejected events");
    check(other.events[8].overridePhrase&&other.events[8].phrase.textBytes>0,"lexical override retained");
    db[0]=0;check(!decode_scenario(db,other),"bad SV01 magic");
}
void put16(std::ostream& out,std::uint16_t n) {
    out.put(static_cast<char>(n&255));out.put(static_cast<char>(n>>8));
}
void put32(std::ostream& out,std::uint32_t n) {put16(out,static_cast<std::uint16_t>(n&65535));put16(out,static_cast<std::uint16_t>(n>>16));}
void wav(const fs::path& path,const std::vector<Stereo>& samples) {
    std::ofstream out(path,std::ios::binary);
    check(bool(out),"open WAV");
    const auto n=static_cast<std::uint32_t>(samples.size()*8);
    out.write("RIFF",4);put32(out,36+n);out.write("WAVEfmt ",8);put32(out,16);
    put16(out,3);put16(out,2);put32(out,48000);put32(out,48000*8);put16(out,8);put16(out,32);
    out.write("data",4);put32(out,n);
    for(auto v:samples)for(double x:{v.l,v.r}) {
        const float f=static_cast<float>(x);std::uint32_t bits=0;std::memcpy(&bits,&f,4);put32(out,bits);
    }
    check(bool(out),"write raw IEEE float WAV");
}
void binary(const fs::path& path,const Bytes& data) {
    std::ofstream out(path,std::ios::binary);
    for(auto v:data)out.put(static_cast<char>(v));
    check(bool(out),"write authored state");
}
void workshop_tests() {
    std::string status;
    auto s=poly_preset(4);
    const auto original=encode_score(s);
    check(edit_command(s,"slice 0 0 1 duration 20",status),"workshop resize");
    check(original!=encode_score(s),"resize changes authored bytes");
    auto first=s.lanes[0].phrase.performance[0].durationMs;
    check(edit_command(s,"slice 0 0 1 right",status),"workshop move");
    check(s.lanes[0].phrase.performance[1].durationMs==first,"performance moves with phone");
    check(edit_command(s,"slice 0 0 2 repeat",status),"workshop repeat");
    check(s.lanes[0].phrase.phones[0]==s.lanes[0].phrase.phones[2],"repeat phone order");
    check(edit_command(s,"slice 0 0 2 reverse",status),"workshop reverse");
    check(edit_command(s,"slice 0 0 1 pitch 100",status),"workshop pitch");
    check(edit_command(s,"slice 0 0 1 stress 10",status),"workshop stress");
    check(edit_command(s,"slice 0 0 1 scale 1.1",status),"workshop duration scale");
    auto bytes=encode_score(s);Score decoded{};
    check(decode_score(bytes,decoded)&&encode_score(decoded)==bytes,"workshop score save/reopen");
    check(!edit_command(s,"slice 0 0 999 repeat",status)&&encode_score(s)==bytes,"oversized range transactional refusal");
    check(!edit_command(s,"slice 0 0 1 duration -4000",status)&&encode_score(s)==bytes,"invalid duration transactional refusal");
    auto before=poly_preset(4),after=before;
    check(edit_command(after,"slice 0 0 2 pitch 500",status),"audible pitch edit");
    auto one=std::make_unique<Polyphoneme>(),two=std::make_unique<Polyphoneme>();
    check(one->adopt_stopped(before,48000)&&two->adopt_stopped(after,48000),"adopt edited score");
    check(one->note_on({1,0,60},0,.9)&&two->note_on({1,0,60},0,.9),"trigger edited lane");
    double difference=0;
    for(unsigned i=0;i<48000;++i)difference+=std::abs(one->tick().l-two->tick().l);
    check(difference>1e-6,"native edit changes rendered signal");
    auto d=semantic_preset(4);const auto phrase=encode_phrase_wire(d.events[0].phrase);
    check(edit_command(d,"retime 1 1500",status),"retime by stable ID");
    check(d.events[1].id==1&&encode_phrase_wire(d.events[1].phrase)==phrase,"retime preserves phrase and stable ordering");
    check(edit_command(d,"style 0 4",status)&&d.roles[0].style==Style::Abstract,"style-only edit");
    auto db=encode_scenario(d);Scenario restored{};
    check(decode_scenario(db,restored)&&encode_scenario(restored)==db,"workshop scenario save/reopen");
    check(!edit_command(d,"retime 999 200",status)&&encode_scenario(d)==db,"unknown event transactional refusal");
    for(unsigned i=4;i<8;++i) {
        auto score=poly_preset(i);CompiledScore cp{};
        check(compile_score(score,48000,cp),"workshop poly preset compiles");
        auto scenario=semantic_preset(i);auto dialogue=std::make_unique<Dialogue>();
        check(compile_dialogue(scenario,48000,*dialogue)&&dialogue->count>0,"workshop semantic preset compiles");
        if(i==5)check(dialogue->receipts[1].decision==Decision::Unresolved,"missing target retained");
        if(i==7)check(dialogue->receipts[2].decision==Decision::Rejected,"wrong source retained");
    }
}
void workshop_specimens(const fs::path& dir) {
    const auto bank=dir/"workshop";
    fs::create_directories(bank);
    std::ofstream index(bank/"index.csv");index<<"instrument,preset,name,frames,peak,rms\n";
    const auto emit=[&](const char* instrument,unsigned preset,const std::string& name,const std::vector<Stereo>& buf) {
        double peak=0,energy=0;
        for(auto v:buf){safe(v);peak=std::max({peak,std::abs(v.l),std::abs(v.r)});energy+=v.l*v.l+v.r*v.r;}
        check(energy>1e-6,"workshop specimen contains signal");
        index<<instrument<<','<<preset<<','<<name<<','<<buf.size()<<','<<peak<<','<<std::sqrt(energy/(2.*static_cast<double>(buf.size())))<<'\n';
        wav(bank/(name+".wav"),buf);
    };
    for(unsigned i=0;i<4;++i) {
        const auto p=poly_preset(i+4);auto e=std::make_unique<Polyphoneme>();
        check(e->adopt_stopped(p,48000),"workshop poly render");
        for(unsigned j=0;j<p.count;++j)check(e->note_on({static_cast<std::int32_t>(j),0,static_cast<std::uint8_t>(48+3*j)},j,.85),"workshop poly onset");
        std::vector<Stereo> buf;buf.reserve(48000*9);
        for(unsigned frame=0;frame<48000*9;++frame){if(frame==48000*8)e->all_notes_off();buf.push_back(e->tick());}
        const std::string name=workshopPolyNames[i];
        emit("poly",i+4,name,buf);binary(bank/(name+".pp01"),encode_score(p));
        const auto scenario=semantic_preset(i+4);auto d=std::make_unique<SemanticVoices>();
        check(d->adopt_stopped(scenario,48000),"workshop semantic render");
        d->play();buf.clear();
        for(unsigned frame=0;frame<48000*9;++frame)buf.push_back(d->tick());
        const std::string sn=workshopSemanticNames[i];
        emit("semantic",i+4,sn,buf);binary(bank/(sn+".sv01"),encode_scenario(scenario));
        std::ofstream receipts(bank/(sn+"-receipts.csv"));receipts<<"event,target,decision,rule\n";
        for(unsigned j=0;j<d->compiled().receiptCount;++j) {
            const auto& r=d->compiled().receipts[j];receipts<<r.id<<','<<r.target<<','<<static_cast<unsigned>(r.decision)<<','<<r.rule<<'\n';
        }
    }
}
void specimens(const fs::path& dir) {
    fs::create_directories(dir);
    std::ofstream metrics(dir/"specimens.csv");metrics<<"name,frames,peak,rms\n";
    auto emit=[&](const std::string& name,const std::vector<Stereo>& buf) {
        double peak=0,energy=0;
        for(auto v:buf) {safe(v);peak=std::max({peak,std::abs(v.l),std::abs(v.r)});energy+=v.l*v.l+v.r*v.r;}
        check(energy>0,"specimen signal");metrics<<name<<','<<buf.size()<<','<<peak<<','<<std::sqrt(energy/(2.0*static_cast<double>(buf.size())))<<'\n';
        wav(dir/(name+".wav"),buf);
    };
    for(unsigned mode=0;mode<4;++mode) {
        auto s=score(mode==2||mode==3);auto e=std::make_unique<Polyphoneme>();
        const unsigned count=mode==0?2:mode==1?4:8;
        for(unsigned i=0;i<count;++i) {
            s.lanes[i].delayMs=mode==0?i*1800:mode==1?0:mode==2?i*145:i*80;
            if(mode==3) {
                s.lanes[i].patch.rate=.65+.25*i;s.lanes[i].patch.excitation=Excitation::Breath;
                s.lanes[i].phrase=make_phrase_document("a shi ka ru",1,PhrasePlaybackMode::Loop);
            }
        }
        check(e->adopt_stopped(s,48000),"specimen score");
        for(unsigned i=0;i<count;++i)check(e->note_on({static_cast<std::int32_t>(i),0,static_cast<std::uint8_t>(55+i*3)},i,.9),"specimen note");
        std::vector<Stereo> buf;buf.reserve(48000*8);
        for(unsigned i=0;i<48000*8;++i){if(i==48000*7)e->all_notes_off();buf.push_back(e->tick());}
        const std::array<std::string,4> names{{"poly-call-response","poly-recitation","poly-counterpoint","poly-abstract"}};
        emit(names[mode],buf);binary(dir/(names[mode]+".pp01"),encode_score(s));
    }
    auto s=scenario();
    for(unsigned style=0;style<2;++style) {
        if(style==1) {s.roles[0].style=Style::Rhythmic;s.roles[1].style=Style::Abstract;s.roles[2].style=Style::Cue;}
        auto e=std::make_unique<SemanticVoices>();check(e->adopt_stopped(s,48000),"dialogue specimen");
        e->play();std::vector<Stereo> buf;buf.reserve(48000*10);
        for(unsigned i=0;i<48000*10;++i)buf.push_back(e->tick());
        const std::string name=style?"semantic-reexpression":"semantic-revision";
        emit(name,buf);binary(dir/(name+".sv01"),encode_scenario(s));
        std::ofstream receipts(dir/(name+"-receipts.csv"));receipts<<"event,target,decision,rule\n";
        for(unsigned i=0;i<e->compiled().receiptCount;++i) {
            const auto& r=e->compiled().receipts[i];
            receipts<<r.id<<','<<r.target<<','<<static_cast<unsigned>(r.decision)<<','<<r.rule<<'\n';
        }
    }
}
void profile(const fs::path& dir) {
    std::ofstream out(dir/"profile.csv");out<<"voices,block,sample_rate,p50_us,p99_us,max_us,deadline_us,misses\n";
    for(unsigned n:{1u,2u,4u,8u})for(unsigned block:{32u,64u,256u}) {
        auto s=score();auto e=std::make_unique<Polyphoneme>();check(e->adopt_stopped(s,48000),"profile setup");
        for(unsigned i=0;i<n;++i)check(e->note_on({static_cast<std::int32_t>(i),0,60},i,1),"profile notes");
        double sum=0;std::vector<double> times;times.reserve(512);
        for(unsigned i=0;i<512;++i) {
            auto start=std::chrono::steady_clock::now();
            for(unsigned j=0;j<block;++j){auto v=e->tick();sum+=v.l+v.r;}
            auto end=std::chrono::steady_clock::now();
            times.push_back(std::chrono::duration<double,std::micro>(end-start).count());
        }
        check(std::isfinite(sum),"profile finite checksum");
        std::sort(times.begin(),times.end());const auto deadline=1000000.0*block/48000;
        const auto misses=std::count_if(times.begin(),times.end(),[&](double t){return t>deadline;});
        out<<n<<','<<block<<",48000,"<<times[256]<<','<<times[506]<<','<<times.back()<<','<<deadline<<','<<misses<<'\n';
        std::cout<<"profile voices "<<n<<" block "<<block<<" max us "<<times.back()<<" misses "<<misses<<'\n';
    }
}
void publication_tests() {
    struct Witness {std::uint32_t generation=0;std::array<std::uint32_t,128> data{};};
    auto box=std::make_unique<PlanMailbox<Witness>>();
    Witness one{};one.generation=1;one.data.fill(1);
    Witness two{};two.generation=2;two.data.fill(2);
    check(!box->publish(one),"initial publication not superseded");
    const auto* old=box->publish(two);
    check(old&&old->generation==1,"actual displaced publication");
    const auto* consumed=box->consume();
    check(consumed&&consumed->generation==2,"latest publication");
    check(!box->publish(one),"consumed publication not superseded");
    (void)box->consume();
    // Keep the last consumed front stable during concurrent producer writes.
    constexpr std::uint32_t last=100000;
    std::thread producer([&]{
        for(std::uint32_t g=3;g<=last;++g) {
            Witness w{};w.generation=g;w.data.fill(g);box->publish(w);
        }
    });
    std::uint32_t seen=2;
    while(seen<last) {
        if(const auto* w=box->consume()) {
            check(w->generation>seen,"mailbox monotonic generations");
            seen=w->generation;
            for(auto v:w->data)check(v==seen,"mailbox coherent payload");
        } else std::this_thread::yield();
    }
    producer.join();
    ParameterSnapshot snapshot;
    snapshot.publish({{{0.,0.,0.,0.}},0});
    std::thread writer([&]{
        for(std::uint32_t g=1;g<=last;++g) {
            const double v=double(g)/last;
            snapshot.publish({{{v,v,v,v}},g});
        }
    });
    std::uint32_t generation=0;
    while(generation<last) {
        const auto state=snapshot.read();
        check(state.restoreEpoch>=generation,"snapshot monotonic epochs");
        generation=state.restoreEpoch;
        const double expected=double(generation)/last;
        for(double v:state.params)check(v==expected,"snapshot coherent parameters and epoch");
    }
    writer.join();
    std::cout<<"PASS: concurrent mailbox publication and coherent parameter snapshots\n";
}
void workshop_m2_tests() {
    std::string status;
    auto s=poly_preset(4);
    auto items=timeline_items(s);
    check(!items.empty()&&items.front().row==0&&items.front().index==0,"proportional timeline items");
    const auto i=items.front();
    const double width=912.;
    TimelineWindow w{};
    check(std::abs(w.time(w.x(1250.,width),width)-1250.)<1e-9,"timeline inverse mapping");
    check(timeline_resize_delta(w,i,w.width(width)/w.span*100.,width)==100,"reference duration drag");
    w.cycle_snap();w.cycle_snap();
    check(w.snap==125&&w.quantize(186.)==125.&&w.quantize(188.)==250.,"125ms grid");
    check(timeline_move_target(items,i,(items[2].begin+items[2].end)*.5)==2,"drag crosses phone units");
    auto original=s;
    EditHistory<Score> history;
    check(edit_command(s,"move 0 0 2",status),"arbitrary phone reorder");
    check(s.lanes[0].phrase.phones[2]==original.lanes[0].phrase.phones[0]&&
          s.lanes[0].phrase.performance[2].durationMs==original.lanes[0].phrase.performance[0].durationMs,
          "phone move retains exact performance tuple");
    history.accept(HistoryStep::Record,original);
    Score restored{};
    check(history.prepare(HistoryStep::Undo,s,restored)&&restored.generation>s.generation,"fresh undo generation");
    auto normalized=restored;normalized.generation=original.generation;
    check(encode_score(normalized)==encode_score(original),"undo restores exact author content");
    check(history.available(HistoryStep::Undo)&&!history.available(HistoryStep::Redo),"prepare does not mutate history");
    history.accept(HistoryStep::Undo,s);
    Score redo{};
    check(history.prepare(HistoryStep::Redo,restored,redo)&&redo.generation>restored.generation,"fresh redo generation");
    normalized=redo;normalized.generation=s.generation;
    check(encode_score(normalized)==encode_score(s),"redo restores edited content");
    history.accept(HistoryStep::Redo,restored);
    history.clear();check(!history.available(HistoryStep::Undo)&&!history.available(HistoryStep::Redo),"history reset on project load");
    const auto phones=encode_phrase_wire(s.lanes[0].phrase);
    check(edit_command(s,"lanepatch 0 2 -.25 .6 1.2 .5 750 1 2",status),"patch-only authoring");
    const auto& p=s.lanes[0].phrase;
    auto same=p;same.generation=original.lanes[0].phrase.generation+1;same.mode=original.lanes[0].phrase.mode;
    check(encode_phrase_wire(same)==phones&&s.lanes[0].patch.rate==.5,"patch preserves all phone tuples");
    items=timeline_items(s);
    check(items.front().begin==750.&&items.front().end-items.front().begin==2.*p.performance[0].durationMs,"rate-aware lane geometry");
    const auto bytes=encode_score(s);
    check(!edit_command(s,"lanepatch 0 0 0 1 1 0 0 0 0",status)&&encode_score(s)==bytes,"invalid patch transactional refusal");
    check(edit_command(s,"lanephrase 0 | a door | A D O R",status)&&s.lanes[0].phrase.count==4&&s.lanes[0].patch.rate==.5,
          "phrase-only override preserves patch");
    auto d=semantic_preset(5);
    auto previous=d;
    const auto originalPhrase=encode_phrase_wire(d.events[0].phrase);
    check(edit_command(d,"eventmeta 1 0 150 0 2 0",status),"metadata-only contextual authoring");
    check(d.events[0].id==1&&d.events[0].atMs==150&&encode_phrase_wire(d.events[0].phrase)==originalPhrase,
          "metadata preserves ID and exact override");
    std::uint32_t high=0;
    for(unsigned j=0;j<d.count;++j)high=std::max({high,d.events[j].id,d.events[j].target});
    check(edit_command(d,"eventnew 0 200 0 1 0",status),"add authored event");
    bool found=false;
    for(unsigned j=0;j<d.count;++j)if(d.events[j].id==high+1)found=true;
    check(found,"new ID never reuses surviving targets");
    check(edit_command(d,"eventphrase 1 | new light | N U L A I T",status),"explicit event override");
    check(edit_command(d,"clearphrase 1",status)&&!d.events[0].overridePhrase,"return to rule");
    const auto beforeRole=d.roles[0].patch.excitation;
    check(edit_command(d,"rolepatch 0 65 2 -.3 .5 1.1 .75 4",status)&&d.roles[0].patch.excitation==beforeRole,
          "role inspector preserves unmapped excitation");
    auto cp=std::make_unique<Dialogue>();
    check(compile_dialogue(d,48000,*cp),"dialogue compiler for visual receipt geometry");
    auto events=timeline_items(d,cp.get(),0);
    check(events.front().id==1&&events.front().begin==150.,"event geometry preserves ID");
    TimelineWindow sw{};
    check(timeline_event_time(sw,events.front(),sw.width(width)/sw.span*100.,width)==250,"event drag reference time");
    check(timeline_event_time(sw,events.front(),-10000.,width)==0,"negative drag clamps to zero");
    const auto db=encode_scenario(d);
    check(!edit_command(d,"eventmeta 999 0 200 0 0 0",status)&&encode_scenario(d)==db,"missing event transactional refusal");
    EditHistory<Scenario> dialogueHistory;dialogueHistory.accept(HistoryStep::Record,previous);
    Scenario undo{};
    check(dialogueHistory.prepare(HistoryStep::Undo,d,undo),"contextual history prepare");
    undo.generation=previous.generation;
    check(encode_scenario(undo)==encode_scenario(previous),"history retains unresolved authored events");
    std::cout<<"WORKSHOP_M2_NATIVE_PASS timeline, rate, snap, range move, metadata, history, refusal\n";
}
void historical_ratio_scope_tests() {
    // Compile the same authored phrase through both policies. The explicit
    // default and compile_score must keep the division path, dialogue the
    // proven historical reciprocal path. No state or parameter ID changes.
    for(double sr:{8000.,44100.,48000.,96000.,192000.}) {
        auto s=score(false);
        auto d=scenario();
        d.events[0].overridePhrase=true;
        d.roles[0].patch.pitch=-3.25;
        d.roles[0].note=55;
        for(int cents:{-1200,-37,0,37,1200}) {
            auto& lane=s.lanes[0];
            check(edit_phone(lane.phrase,0,lane.phrase.phones[0],120,20,static_cast<std::int16_t>(cents)),"historical pitch fixture");
            d.events[0].phrase=lane.phrase;
            auto poly=std::make_unique<CompiledScore>();
            auto dialogue=std::make_unique<Dialogue>();
            check(compile_score(s,sr,*poly)&&compile_dialogue(d,sr,*dialogue),"scoped ratio compilation");
            check(dialogue->count>0&&dialogue->utterances[0].id==d.events[0].id,"first authored event");
            const auto& u=dialogue->utterances[0];
            check(poly->lanes[0].units[0].ratio==std::exp2(double(cents)/1200.0),"POLYPHONEME division retained");
            check(u.lane.units[0].ratio==std::exp2(double(cents)*0x1.b4e81b4e81b4fp-11),"SEMANTIC historical cents");
            check(u.pitchHz==440*std::exp2((d.roles[0].note+d.roles[0].patch.pitch-69)*0x1.5555555555555p-4),"SEMANTIC historical role pitch");
        }
        auto engine=std::make_unique<SemanticVoices>();
        check(engine->adopt_stopped(d,sr),"corrected dialogue adoption");
        check(engine->set_transpose(-5)&&engine->set_transpose(7),"historical transpose range");
        check(!engine->set_transpose(std::numeric_limits<double>::quiet_NaN())&&
              !engine->set_transpose(std::numeric_limits<double>::infinity())&&
              !engine->set_transpose(49),"transpose finite and range guards");
        engine->play();
        for(unsigned i=0;i<4096;++i)safe(engine->tick());
    }
    std::cout<<"HISTORICAL_RATIO_SCOPE_PASS five rates; poly division, semantic reciprocal and finite guards\n";
}
void temperament_tests() {
    std::string status;
    auto s=poly_preset(4);
    const auto original=s;
    check(edit_command(s,"temperament 37 19 -2 1",status),"sparse temperament command");
    unsigned rank=0;
    for(unsigned i=0;i<s.count;++i) {
        check(s.lanes[i].patch.pitch==((37u&(1u<<i))?-2.+12.*rank++/19.:original.lanes[i].patch.pitch),"selected pitch order");
        check(encode_phrase_wire(s.lanes[i].phrase)==encode_phrase_wire(original.lanes[i].phrase),"unchanged phonetic tuple");
    }
    const auto encoded=encode_score(s);
    for(const char* bad:{"temperament 0 19 0 1","temperament 256 19 0 1","temperament 255 4 0 1",
                         "temperament 255 19 24 1","temperament 255 19 nan 1","temperament 255 19 0 1 extra","preset 10"})
        check(!edit_command(s,bad,status)&&encode_score(s)==encoded,"transactional temperament rejection");
    for(unsigned preset:{8u,9u}) {
        PluginState<PolyTraits> state{};
        check(edit_command(state.author,"preset "+std::to_string(preset),status),"new temperament preset");
        const auto bytes=encode_plugin(state);PluginState<PolyTraits> restored{};
        check(!bytes.empty()&&decode_plugin(bytes,restored)&&encode_plugin(restored)==bytes,"exact FV01 temperament round trip");
        for(double rate:{8000.,44100.,48000.,96000.,192000.}) {
            auto engine=std::make_unique<Polyphoneme>(), replay=std::make_unique<Polyphoneme>();
            check(engine->adopt_stopped(state.author,rate)&&replay->adopt_stopped(restored.author,rate),"temperament compiled");
            for(unsigned i=0;i<8;++i) {
                const auto key=Identity{int(i+1),static_cast<std::uint8_t>(i),60};
                check(engine->note_on(key,i,.7)&&replay->note_on(key,i,.7),"eight lane voices");
            }
            double energy=0;
            for(unsigned j=0;j<static_cast<unsigned>(rate*.6);++j) {
                auto a=engine->tick(),b=replay->tick();safe(a);
                check(a.l==b.l&&a.r==b.r,"exact restored render");energy+=a.l*a.l+a.r*a.r;
            }
            check(energy>1e-8&&engine->steals()==0,"nontrivial eight-voice sound");
            engine->all_notes_off();
            for(unsigned j=0;j<static_cast<unsigned>(rate*.03);++j)safe(engine->tick());
            const auto silent=engine->tick();
            check(engine->active()==0&&silent.l==0&&silent.r==0,"release to silence");
        }
    }
    std::cout<<"TEMPERAMENT_NATIVE_PASS sparse retuning, exact state/replay, five rates and bounded release\n";
}
void canon_specimen_tests() {
    for(const auto& recipe:canonSpecimens) {
        PluginState<PolyTraits> state{};
        std::string status;
        check(edit_command(state.author,"preset "+std::to_string(recipe.preset),status),"canon recipe base");
        check(edit_command(state.author,recipe.canon,status),"canon recipe timing");
        check(edit_command(state.author,recipe.shape,status),"canon recipe shaping");
        auto bytes=encode_plugin(state);
        PluginState<PolyTraits> restored{};
        check(decode_plugin(bytes,restored)&&encode_plugin(restored)==bytes,"canon recipe exact state");
        std::array<bool,25> held{};
        unsigned active=0,ons=0,offs=0;
        std::uint32_t last=0;
        for(const auto& e:canon_specimen_notes(recipe)) {
            check(e.frame>=last&&e.frame<canonSpecimenFrames&&e.channel<8&&e.pitch<128&&e.velocity<128&&e.id>0&&e.id<held.size(),"canon score bounds/order");
            last=e.frame;
            if(e.on) {
                check(!held[e.id]&&e.velocity>0&&state.author.lanes[e.channel].delayMs<3000,"canon score onset");
                held[e.id]=true; ++active; ++ons;
                check(active<=8,"canon score polyphony");
            } else {
                check(held[e.id]&&e.velocity==0&&active>0,"canon score balanced release");
                held[e.id]=false; --active; ++offs;
            }
        }
        check(active==0&&ons==24&&offs==24,"canon score balanced completion");
    }
    std::cout<<"CANON_SPECIMEN_NATIVE_PASS two authored performance recipes and balanced schedules\n";
}
void canon_tests() {
    std::string status;
    PluginState<PolyTraits> state{};
    state.author=poly_preset(8);
    const auto original=state.author;
    auto& s=state.author;
    check(edit_command(s,"canon 37 120 4 1 2",status),"sparse canon");
    check(edit_command(s,"shape 37 .25 .75 -1 1",status),"sparse expressive shape");
    unsigned rank=0;
    for(unsigned i=0;i<s.count;++i) {
        const auto& l=s.lanes[i];const auto& old=original.lanes[i];
        if(37u&(1u<<i)){
            check(l.delayMs==125.*(1+rank*2),"canon grid delay");
            check(l.patch.gain==.25+.25*rank&&l.patch.pan==-1.+rank,"shape interpolation");
            ++rank;
        } else check(l.delayMs==old.delayMs&&l.patch.gain==old.patch.gain&&l.patch.pan==old.patch.pan,"unselected lanes unchanged");
        check(l.patch.pitch==old.patch.pitch&&l.patch.rate==old.patch.rate&&l.patch.character==old.patch.character&&l.patch.excitation==old.patch.excitation&&
              encode_phrase_wire(l.phrase)==encode_phrase_wire(old.phrase),"canon preserves phonetics and temperament");
    }
    const auto bytes=encode_plugin(state);
    for(const char* bad:{"canon 0 120 4 0 1","canon 256 120 4 0 1","canon 255 19 4 0 1","canon 255 120 0 0 1",
                         "canon 255 120 4 0 -1","canon 255 120 4 12800 1","canon 255 120 4 1 2 extra",
                         "shape 0 0 1 -1 1","shape 255 0 1.01 -1 1","shape 255 0 1 -2 1","shape 255 0 1 -1 nan"})
        check(!edit_command(s,bad,status)&&encode_plugin(state)==bytes,"transactional canon/shape rejection");
    PluginState<PolyTraits> restored{};
    check(decode_plugin(bytes,restored)&&encode_plugin(restored)==bytes,"canon exact FV01 round trip");
    for(double rate:{8000.,44100.,48000.,96000.,192000.}) {
        CompiledScore compiled{};
        check(compile_score(s,rate,compiled),"canon compilation");
        check(compiled.lanes[0].delay==static_cast<unsigned>(std::llround(.125*rate)),"compiled grid delay");
        auto engine=std::make_unique<Polyphoneme>(), replay=std::make_unique<Polyphoneme>();
        check(engine->adopt_stopped(s,rate)&&replay->adopt_stopped(restored.author,rate),"canon adoption");
        const auto key=Identity{1,0,60};
        check(engine->note_on(key,0,.7)&&replay->note_on(key,0,.7),"delayed lane note");
        double energy=0;
        for(unsigned j=0;j<static_cast<unsigned>(rate*.75);++j){
            const auto a=engine->tick(),b=replay->tick();safe(a);
            check(a.l==b.l&&a.r==b.r,"canon exact restored audio");
            if(j<compiled.lanes[0].delay)check(a.l==0&&a.r==0,"no premature canon audio");
            energy+=a.l*a.l+a.r*a.r;
        }
        check(energy>1e-8,"nonzero delayed voice");
        engine->all_notes_off();
        for(unsigned j=0;j<static_cast<unsigned>(rate*.03);++j)safe(engine->tick());
        check(engine->active()==0,"canon release");
    }
    std::cout<<"CANON_NATIVE_PASS authored grid, lane shape, exact restored audio and release at five rates\n";
}
int main(int argc,char** argv) {
    canon_specimen_tests();
    canon_tests();
    temperament_tests();
    historical_ratio_scope_tests();poly_tests();pressure_voice_tests();dialogue_tests();performance_tests();wire_tests();publication_tests();workshop_tests();workshop_m2_tests();
    std::cout<<"PASS: polyphony, ownership, stealing, lifecycle, determinism, dialogue provenance, authored-state round trips and refusal\n";
    if(argc==2) {const fs::path dir=argv[1];specimens(dir);workshop_specimens(dir);profile(dir);}
    return 0;
}
