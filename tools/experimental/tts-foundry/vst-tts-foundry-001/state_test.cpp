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
    need(decode_articulum(e,f)&&f==d,"ARTICULUM roundtrip");
    e[1]='X'; need(!decode_articulum(e,f),"ARTICULUM corrupt magic refusal");
    LogosProjectState p{};p.patch[0]=.71f;p.phrase=make_phrase_document("project custom phrase",42,PhrasePlaybackMode::Loop);need(edit_phone(p.phrase,1,p.phrase.phones[1],333,47,-620),"project edit");
    const auto encoded=encode_logos_project(p);need(encoded.size()==kLogosProjectStateBytes,"project byte size");LogosProjectState q{};need(decode_logos_project(encoded,q),"project decode");
    need(q.patch==p.patch&&q.phrase.generation==42&&q.phrase.mode==PhrasePlaybackMode::Loop&&q.phrase.textBytes==p.phrase.textBytes&&q.phrase.performance[1].durationMs==333&&q.phrase.performance[1].stress==47&&q.phrase.performance[1].pitchCents==-620,"project roundtrip");
    auto corrupt=encoded;corrupt[0]='X';need(!decode_logos_project(corrupt,q),"project corrupt magic refusal");corrupt=encoded;corrupt[40]=3;need(!decode_logos_project(corrupt,q),"project invalid mode refusal");
    const auto legacy=logos_project_from_legacy(a);need(legacy.phrase.valid()&&legacy.patch==a,"legacy project migration");
    std::cout<<"VST-TTS-FOUNDRY state PASS: legacy + authored project roundtrip\n";
}
