// Exact native APST codec oracle for the standalone patch regression.
#include "spectral_state.hpp"
#include <iostream>
#include <iterator>
#include <vector>
using namespace mhac::tts::aperture_engine;
int main(int argc,char** argv) {
    if(argc!=2)return 2;
    std::string mode=argv[1];
    if(mode=="samples") {
        for(auto t:{SpectralTargets{0,.5},SpectralTargets{.125,.875},SpectralTargets{1,0},SpectralTargets{.7,.3}}) {
            SpectralState b{}; if(!encode_spectral(t,b))return 3;
            for(auto v:b)std::cout<<"0123456789abcdef"[v>>4]<<"0123456789abcdef"[v&15];
            std::cout<<'\n';
        }
        return 0;
    }
    if(mode!="validate")return 2;
    std::vector<std::uint8_t> b; std::string s;
    while(std::cin>>s) {
        b.clear(); if(s.size()%2)return 2;
        for(std::size_t i=0;i<s.size();i+=2)b.push_back(static_cast<std::uint8_t>(std::stoul(s.substr(i,2),nullptr,16)));
        SpectralTargets t{.33,.66}; SpectralState out{};
        if(!decode_spectral(b.data(),b.size(),t)) { if(t.colour!=.33||t.opening!=.66)return 3; std::cout<<"REFUSE\n"; continue; }
        if(!encode_spectral(t,out))return 3;
        for(auto v:out)std::cout<<"0123456789abcdef"[v>>4]<<"0123456789abcdef"[v&15];
        std::cout<<'\n';
    }
}
