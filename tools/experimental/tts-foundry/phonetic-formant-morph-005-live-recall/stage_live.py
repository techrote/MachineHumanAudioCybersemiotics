"""Stage a derivative of the exact #880 wrapper, leaving the pinned source intact."""
import hashlib
from pathlib import Path
import sys

source, out = map(Path, sys.argv[1:])
b = source.read_bytes()
if hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest() != '839a3f6ed06949e3368f906570b4d9cbe2afe0cd':
    raise SystemExit('unexpected #880 vst3.cpp blob')
s = b.decode('utf-8')
def replace(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit('non-unique wrapper transformation')
    s = s.replace(old, new)
replace('#include "automation.hpp"', '#include "live_state.hpp"')
replace('    std::array<std::atomic<double>,count> published_{};\n    std::atomic<std::uint64_t> version_{0};', '    LiveState state_;')
replace('''    void publish() noexcept {
        version_.fetch_add(1);const auto v=core_.values();
        for(unsigned i=0;i<count;++i)published_[i].store(v[i]);
        version_.fetch_add(1);
    }''', '    void publish() noexcept {state_.publish(core_);}')
replace('        core_.reset();running_.store(state!=0);return kResultOk;', '        core_.reset();running_.store(state!=0);\n        if(!state&&!state_.apply(core_,true))return kResultFalse;\n        publish();return kResultOk;')
replace('''        for(unsigned k=0;k<16;++k){const auto a=version_.load();if(a&1u)continue;
            Values v{};for(unsigned i=0;i<count;++i)v[i]=published_[i].load();
            if(version_.load()==a)return write(s,encode(v));}
        return kResultFalse;''', '        Wire w{};return state_.snapshot(w)?write(s,w):kResultFalse;')
replace('''        // Initial candidate supports stopped restore only, not concurrent state replacement.
        Wire w{};if(running_.load()||!read(s,w)||!core_.restore(w))return kResultFalse;
        publish();return kResultOk;''', '''        // Lifecycle calls and stopped restores must be serialized by the host.
        // Active state requests publish only to the control mailbox.
        Wire w{};if(!read(s,w)||!state_.request(w))return kResultFalse;
        if(!running_.load()&&!state_.apply(core_,true))return kResultFalse;
        return kResultOk;''')
replace('        Meter m{};if(!core_.process', '        if(!state_.apply(core_,!running_.load()))return kResultFalse;\n        Meter m{};if(!core_.process')
out.write_bytes(s.encode('utf-8'))
