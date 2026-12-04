"""Stage host-linear Formant Insert from #881, retaining the native step API."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

PINS = {
    'automation.hpp': 'c99f53b2a297e7cf1e8cc057772c4771815397e4',
    'vst3.cpp': '839a3f6ed06949e3368f906570b4d9cbe2afe0cd',
    'live_state.hpp': 'f6b2683850e92aa5269cb99a94f488a0f68537e5',
    'stage_live.py': '79cfdccc2a66e9edd5ccefd163fe145df0a8336b',
    'formant_morph.cpp': '688968b965009896b377595ed3656be6b774ab20',
    'insert.hpp': '5e792a920036990072f269b9481c4930a790448b',
}


def blob(b):
    return hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('non-unique transformation: ' + old)
    return s.replace(old, new)


def stage(source, output, baseline=False):
    inputs = {name: (source / name).read_bytes() for name in PINS}
    for name, expected in PINS.items():
        if blob(inputs[name]) != expected:
            raise ValueError('source identity mismatch: ' + name)
    output.mkdir(parents=True, exist_ok=False)
    for name in ('insert.hpp', 'live_state.hpp'):
        (output / name).write_bytes(inputs[name])
    (output / 'formant_core.hpp').write_bytes(b'#pragma once\n' + inputs['formant_morph.cpp'].split(b'void require(', 1)[0])
    subprocess.run([sys.executable, str(source / 'stage_live.py'), str(source / 'vst3.cpp'), str(output / 'vst3.cpp')], check=True)
    if blob((output / 'vst3.cpp').read_bytes()) != 'fb174308e618fe9cc82889b367e09daea52c9fe0':
        raise ValueError('unexpected generated #881 wrapper')
    s = inputs['automation.hpp'].decode('utf-8')
    if not baseline:
        s = once(s, 'struct Meter {float peak=0; std::uint32_t rails=0;};', '''struct Meter {float peak=0; std::uint32_t rails=0;};
// Host queues encode linear curve segments; native clients retain step targets.
// Bypass (parameter 0) is discrete under either contract.
enum class AutomationMode : std::uint8_t { Step, HostLinear };
class CurveCursor {
    Queue q_{};
    std::int32_t next_=0, previousAt_=-1, targetAt_=0;
    double previous_=0, target_=0;
    bool available_=false;
    void load() noexcept {
        available_=next_<q_.size;
        if(!available_)return;
        targetAt_=q_.points[next_].offset;
        do {target_=q_.points[next_++].value;}
        while(next_<q_.size&&q_.points[next_].offset==targetAt_);
    }
public:
    void begin(Queue q,double previous) noexcept {
        q_=q;next_=0;previousAt_=-1;previous_=previous;load();
    }
    void sample(std::int32_t frame,double& value) noexcept {
        if(!available_)return;
        if(frame==targetAt_) {
            value=previous_=target_;previousAt_=targetAt_;load();
        } else {
            value=std::clamp(previous_+(target_-previous_)*double(frame-previousAt_)/double(targetAt_-previousAt_),0.,1.);
        }
    }
};''')
        s = once(s, '    // Exact event offsets; step target then donor\'s own smoothing. Duplicates: last point wins.',
                 '    // Native steps or host-linear continuous targets, followed by unchanged donor smoothing. Duplicates: last point wins.')
        s = once(s, 'const Queue* q,unsigned nq,Meter& meter) noexcept {',
                 'const Queue* q,unsigned nq,Meter& meter,AutomationMode mode=AutomationMode::Step) noexcept {')
        s = once(s, '''        std::array<std::int32_t,count> pos{};
        auto apply=[&](std::int32_t frame) {
            for(unsigned k=0;k<nq;++k)
                while(pos[k]<q[k].size&&q[k].points[pos[k]].offset==frame) values_[q[k].id]=q[k].points[pos[k]++].value;
        };''', '''        std::array<std::int32_t,count> pos{};
        std::array<CurveCursor,count> curves{};
        const bool linear=frames!=0&&mode==AutomationMode::HostLinear;
        if(linear)for(unsigned k=0;k<nq;++k)
            if(q[k].id!=0)curves[k].begin(q[k],values_[q[k].id]);
        auto apply=[&](std::int32_t frame) {
            for(unsigned k=0;k<nq;++k) {
                if(linear&&q[k].id!=0)curves[k].sample(frame,values_[q[k].id]);
                else while(pos[k]<q[k].size&&q[k].points[pos[k]].offset==frame)
                    values_[q[k].id]=q[k].points[pos[k]++].value;
            }
        };''')
        wrapper = (output / 'vst3.cpp').read_text(encoding='utf-8')
        wrapper = once(wrapper, 'core_.process(l,r,ol,or_,d.numSamples,qs.data(),nq,m)',
                       'core_.process(l,r,ol,or_,d.numSamples,qs.data(),nq,m,AutomationMode::HostLinear)')
        (output / 'vst3.cpp').write_bytes(wrapper.encode('utf-8'))
    (output / 'automation.hpp').write_bytes(s.encode('utf-8'))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path, help='directory with six exact pinned source files')
    p.add_argument('output', type=Path, help='new staging directory')
    p.add_argument('--baseline', action='store_true')
    a = p.parse_args()
    stage(a.source, a.output, a.baseline)
