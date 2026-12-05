#!/usr/bin/env python3
"""Generate a disjoint derivative from pinned Polyphoneme source; never writes donor files."""
import argparse, hashlib, pathlib, subprocess, shutil
ROOT='tools/experimental/tts-foundry/'
REF='c675ecaf64e76e6565e485f21aa0a45e25aa8a8e'
PINS={
'vst-tts-foundry-003/foundry.hpp':('d3a8f05cd8ff0c10c4dbb0134ef166c2c2013c44','700507313dcfd54307f00dcb0cf32b0e1a5fd86f'),
'vst-tts-foundry-001/phrase_authoring.hpp':('4f43e3f0e8255109765a115d052c5f7e50b1d67d','cf312bd8965def8d032ba1525f79fd974cf0090a'),
'vst-tts-foundry-001/phonetics.hpp':('c55717526416df77b73b3d75ee88a738af9a1db1',)*2,
'vst-tts-foundry-003/note_tuning.hpp':('40fc62d425c22efba171ff2d83413e7094587fd5',)*2,
'vst-tts-foundry-003/voice_pressure.hpp':('dc6ed2a4db363cd009f42b4752e9e0bbb1fdc5ab',)*2,
}
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def once(s,a,b):
    if s.count(a)!=1:raise ValueError('nonunique source anchor: '+a)
    return s.replace(a,b)
def prefix(path,b):
    if path.endswith('/foundry.hpp'):return b.split(b'// Context semantics')[0]+b'} // namespace mhac::tts::foundry3\n'
    if path.endswith('/phrase_authoring.hpp'):return b.split(b'inline std::string_view phone_name')[0]+b'} // namespace mhac::tts\n'
    return b

def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=pathlib.Path);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--checkout',type=pathlib.Path);g.add_argument('--verified-prefixes',type=pathlib.Path);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    for path,(full,sub) in PINS.items():
        if a.checkout:
            b=subprocess.check_output(['git','-C',str(a.checkout),'show',REF+':'+ROOT+path])
            if blob(b)!=full:raise ValueError('full source identity mismatch: '+path)
            b=prefix(path,b)
        else:b=(a.verified_prefixes/path).read_bytes()
        if blob(b)!=sub:raise ValueError('source identity mismatch: '+path)
        dst=a.output/path;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(b)
    if a.checkout:
        b=subprocess.check_output(['git','-C',str(a.checkout),'show','71f86c1bf47a0eda5323afe8de3e82ebfa042259:'+ROOT+'harmonic-aperture-001/excitation.hpp'])
    else:b=(a.verified_prefixes/'excitation.hpp').read_bytes()
    if blob(b)!='6b55f22e4da103874694505a9d1a612a8d5ef729':raise ValueError('aperture donor identity mismatch')
    (a.output/'vst-tts-foundry-003/excitation.hpp').write_bytes(b)
    src=(a.output/'vst-tts-foundry-003/foundry.hpp').read_text()
    # The standalone derivative uses the actual host rate, not a clamped clock.
    # Only the authenticated staged copy is modified; the donor remains frozen.
    src=once(src,'r>=8000&&r<=192000','r>=1000&&r<=1250000')
    (a.output/'vst-tts-foundry-003/foundry.hpp').write_text(src)
    cls=src.split('class Polyphoneme {')[1].split('} // namespace mhac::tts::foundry3')[0]
    cls='class AperturePolyphoneme {'+cls
    cls=once(cls,'    CompiledScore score_{};','    aperture_engine::Aperture aperture_{};\n    CompiledScore score_{};')
    cls=once(cls,'        double harmonic=std::sin(angle);\n        harmonic+=.45*harmonic_weight(f*2,sr_)*std::sin(2*angle);\n        harmonic+=.2*harmonic_weight(f*3,sr_)*std::sin(3*angle);\n        harmonic/=1.65;', '''        double harmonic=0;
        const double colour=aperture_.colour();
        if(colour!=1) {
            harmonic=std::sin(angle);
            harmonic+=.45*harmonic_weight(f*2,sr_)*std::sin(2*angle);
            harmonic+=.2*harmonic_weight(f*3,sr_)*std::sin(3*angle);
            harmonic/=1.65;
        }
        if(colour!=0&&l.excitation!=Excitation::Breath) {
            const double rich=aperture_.rich(v.phase,f,sr_);
            harmonic=colour==1?rich:(1-colour)*harmonic+colour*rich;
        }''')
    cls=once(cls,'        reset();score_=prepared;sr_=prepared.sampleRate;','        reset();score_=prepared;sr_=prepared.sampleRate;aperture_.reset(sr_);')
    cls=once(cls,'    void reset() noexcept { voices_={};residues_={};serial_=0;steals_=0; }','    void clear_notes() noexcept { voices_={};residues_={};serial_=0;steals_=0; }\n    void reset() noexcept { clear_notes();aperture_.reset(sr_); }\n    bool set_aperture(double colour,double opening) noexcept {return score_.generation!=0&&aperture_.set(colour,opening);}')
    cls=once(cls,'    Stereo tick() noexcept {\n        Stereo out{};','    Stereo tick() noexcept {\n        aperture_.advance();\n        Stereo out{};')
    (a.output/'vst-tts-foundry-003/aperture_polyphoneme.hpp').write_text('#pragma once\n#include "foundry.hpp"\n#include "aperture_runtime.hpp"\nnamespace mhac::tts::foundry3 {\n'+cls+'} // namespace mhac::tts::foundry3\n')
    shutil.copyfile(pathlib.Path(__file__).with_name('aperture_runtime.hpp'),a.output/'vst-tts-foundry-003/aperture_runtime.hpp')
if __name__=='__main__':main()
