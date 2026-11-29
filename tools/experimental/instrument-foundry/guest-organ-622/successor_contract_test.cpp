#include "control.hpp"
#include "state_bridge.hpp"
#include "inactive_aux.hpp"
#include <iostream>
#include <thread>
#include <stdexcept>
using namespace guest::control;
void need(bool b){if(!b)throw std::runtime_error("successor contract");}
int main(){
    using mhac::mainline::acceptsOutputShape;
    unsigned shapes=0;
    for(int bus=-1;bus<=3;++bus)for(bool active:{false,true})for(int expected=0;expected<=3;++expected)for(int supplied=-1;supplied<=3;++supplied)for(bool nullArray:{false,true}){
        const bool legal=bus>=0&&bus<=2&&expected>=1&&expected<=(bus==0?2:1)&&supplied>=0&&supplied<=(bus==0?2:1);
        const bool oracle=legal&&(supplied==expected||(bus>0&&!active&&expected==1&&supplied==0&&nullArray));
        need(acceptsOutputShape<2>(bus,active,expected,supplied,nullArray)==oracle);++shapes;
    }
    Engine e;mhac::mainline::StateBridge<Params> state{e.parameters()};
    auto A=defaults,B=A,C=A,D=A;A[5]=.25;B[5]=.75;C[5]=.125;D=B;D[5]=.5;
    for(unsigned i=0;i<1000;++i){
        Params p{};state.request(A);need(state.take(p));e.restore(p);state.publish(e.parameters());
        state.request(B);std::atomic<bool> admitted{false},resume{false};bool took=false;
        std::thread audio([&]{Params v{};took=state.take(v);e.restore(v);admitted.store(true);while(!resume.load())std::this_thread::yield();e.parameter(5,.5);state.publish(e.parameters());});
        while(!admitted.load())std::this_thread::yield();
        const bool visible=state.snapshot()==B;
        if(i%3==1)state.request(C);
        if(i%3==2)state.request(B);
        resume.store(true);audio.join();need(took&&visible);
        const auto expected=i%3==0?D:i%3==1?C:B;
        need(state.snapshot()==expected);
        if(state.take(p))e.restore(p);
        state.publish(e.parameters());need(state.snapshot()==expected);
    }
    std::cout<<"GUEST_SUCCESSOR_CONTRACT_PASS shapes="<<shapes<<" restore=1000\n";
}
