#pragma once
#include "authoring.hpp"
namespace mhac::tts::foundry3 {
struct PolyTraits {
    using Author=Score;using Plan=CompiledScore;using Engine=Polyphoneme;
    static Author defaults(){return poly_preset(0);}
    static bool compile(const Author& a,double sr,Plan& p){return compile_score(a,sr,p);}
    static Bytes encode(const Author& a){return encode_score(a);}
    static bool decode(const Bytes& b,Author& a){return decode_score(b,a);}
};
struct SemanticTraits {
    using Author=Scenario;using Plan=Dialogue;using Engine=SemanticVoices;
    static Author defaults(){return semantic_preset(0);}
    static bool compile(const Author& a,double sr,Plan& p){return compile_dialogue(a,sr,p);}
    static Bytes encode(const Author& a){return encode_scenario(a);}
    static bool decode(const Bytes& b,Author& a){return decode_scenario(b,a);}
};
template<class Traits> struct PluginState {
    typename Traits::Author author=Traits::defaults();
    std::array<double,4> params{{.8,0,0,0}};
};
template<class Traits> Bytes encode_plugin(const PluginState<Traits>& state) {
    for(double p:state.params)if(!in(p,0,1))return {};
    auto author=Traits::encode(state.author);
    if(author.empty()||author.size()>maxStateBytes-40)return {};
    Writer w{};w.magic("FV01");w.u32(static_cast<std::uint32_t>(author.size()+32));
    for(double p:state.params)w.real(p);
    w.data.insert(w.data.end(),author.begin(),author.end());
    return w.data;
}
template<class Traits> bool decode_plugin(const Bytes& bytes,PluginState<Traits>& result) {
    if(bytes.size()>maxStateBytes)return false;
    Reader r{bytes};if(!r.magic("FV01"))return false;
    auto size=r.u32();if(!r.ok||size<32||size!=bytes.size()-8)return false;
    PluginState<Traits> s{};
    for(double& p:s.params){p=r.real();if(!in(p,0,1))return false;}
    if(!r.ok)return false;
    Bytes authored(bytes.begin()+static_cast<std::ptrdiff_t>(r.pos),bytes.end());
    if(!Traits::decode(authored,s.author))return false;
    result=std::move(s);return true;
}
} // namespace mhac::tts::foundry3
