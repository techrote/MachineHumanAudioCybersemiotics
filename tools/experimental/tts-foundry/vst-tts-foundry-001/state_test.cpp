#include "state.hpp"
#include <iostream>
#include <stdexcept>
using namespace mhac::tts;
static void need(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
int main(){
    auto a=logosDefaults; auto b=encode_logos(a); LogosPatch c{};
    need(decode_logos(b,c)&&c==a,"LOGOS legacy roundtrip");
    b[0]='X'; need(!decode_logos(b,c),"LOGOS corrupt magic refusal");
    auto d=articulumDefaults; auto e=encode_articulum(d); ArticulumPatch f{};
    need(decode_articulum(e,f)&&f==d,"ARTICULUM legacy roundtrip");
    e[1]='X'; need(!decode_articulum(e,f),"ARTICULUM corrupt magic refusal");
    ArticulumProjectState ap{};ap.patch[1]=.77f;ap.phrase=make_phrase_document("articulated project phrase",77,PhrasePlaybackMode::Loop);ap.plan=plan_articulation(ap.phrase);ap.plan.frames[1].fricative=.93f;ap.plan.frames[1].tongueFront=.17f;ap.automatic=true;
    const auto apBytes=encode_articulum_project(ap);need(apBytes.size()==kArticulumProjectStateBytes&&apBytes[3]=='3',"ARTICULUM AR03 project byte size");ArticulumProjectState ap2{};need(decode_articulum_project(apBytes,ap2),"ARTICULUM AR03 project decode");
    need(ap2.patch==ap.patch&&ap2.automatic&&ap2.phrase.generation==77&&ap2.phrase.mode==PhrasePlaybackMode::Loop&&ap2.plan.valid()&&ap2.plan.count==ap2.phrase.count&&ap2.plan.frames[1].fricative==ap.plan.frames[1].fricative&&ap2.plan.frames[1].tongueFront==ap.plan.frames[1].tongueFront,"ARTICULUM AR03 exact trajectory roundtrip");
    auto apBad=apBytes;apBad[0]='X';need(!decode_articulum_project(apBad,ap2),"ARTICULUM project corrupt magic refusal");
    const auto apV2Bytes=encode_articulum_project_v2(ap);ArticulumProjectState apV2{};need(decode_articulum_project_v2(apV2Bytes,apV2)&&apV2.phrase.generation==77&&apV2.plan.valid(),"ARTICULUM AR02 migration");
    const auto apLegacy=articulum_project_from_legacy(d);need(!apLegacy.automatic&&apLegacy.patch==d,"ARTICULUM legacy project migration");
    LogosProjectState p{};p.patch[0]=.71f;p.phrase=make_phrase_document("project custom phrase",42,PhrasePlaybackMode::Loop);need(edit_phone(p.phrase,1,p.phrase.phones[1],333,47,-620),"project edit");
    const auto encoded=encode_logos_project(p);need(encoded.size()==kLogosProjectStateBytes,"project byte size");LogosProjectState q{};need(decode_logos_project(encoded,q),"project decode");
    need(q.patch==p.patch&&q.phrase.generation==42&&q.phrase.mode==PhrasePlaybackMode::Loop&&q.phrase.textBytes==p.phrase.textBytes&&q.phrase.performance[1].durationMs==333&&q.phrase.performance[1].stress==47&&q.phrase.performance[1].pitchCents==-620,"project roundtrip");
    auto corrupt=encoded;corrupt[0]='X';need(!decode_logos_project(corrupt,q),"project corrupt magic refusal");corrupt=encoded;corrupt[40]=3;need(!decode_logos_project(corrupt,q),"project invalid mode refusal");
    const auto legacy=logos_project_from_legacy(a);need(legacy.phrase.valid()&&legacy.patch==a,"legacy project migration");
    std::cout<<"VST-TTS-FOUNDRY state PASS: LOGOS/ARTICULUM legacy + authored project roundtrip\n";
}
