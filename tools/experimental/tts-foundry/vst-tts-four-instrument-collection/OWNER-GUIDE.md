# MHAC speech composition collection — PARTIAL / Draft-HOLD

This archive is an artifact-driven collection assembly, not a newly built four-engine
host qualification, release, or listening witness. The four root VST3 directories
are byte-identical to the admitted upstream packages. Do not install duplicate
copies of the same class IDs. Keep each bundle intact. Windows: use your DAW's
VST3 scan directory (normally C:\Program Files\Common Files\VST3). Linux:
use a configured scan path such as ~/.vst3, on a compatible x86-64 distribution.
Follow the original first-wave Distribution Guide for MSVC and Linux libraries.

## Start the workshop
- Import Upstream/second-wave/WorkshopSession/folded-light.mid into a VST3 DAW
  at 120 BPM (16 bars, 32 seconds). Assign the four named tracks to LOGOS,
  ARTICULUM, POLYPHONEME and SEMANTIC VOICES, respectively.
- LOGOS: use the 03-Melodic-Recitation first-wave bank as starting point; enter
  "fold the light", one-shot, edit phone timing/stress/pitch; Apply and audition.
- ARTICULUM: use 04-Tract-Song as starting point; plan "a door of glass", automatic
  trajectory, then independently shape tongue/lips/aspiration and sustained vowels.
- POLYPHONEME: load paper-canon.vstpreset from the second-wave ModuleSpecimens/Presets.
  Preserve eight lane delays and channel routing (channel 1 maps lane 0). Disable
  transport restart and tempo sync for the frame-scheduled reference.
- SEMANTIC VOICES: load glass-door.vstpreset from the same directory; edit the
  explicitly fictional role/event ledger and event timing; disable transport
  restart and tempo sync. No claim of actual semantic understanding.

The first-wave bank contains eight genuine standard .vstpreset files (four per
instrument); load the matching preset from Upstream/first-wave/Presets/LOGOS or
ARTICULUM. No new authored session preset has yet been qualified in this branch.
Use low monitor gain. The first-wave fixed 0.5 gain audition copies are
separate from the originals. The M3 two raw stems and all existing authoring
files are preserved unchanged; LOGOS/ARTICULUM composition stems and the four-track
mix are missing. Do not treat unrelated first-wave specimens as session stems.

## Direct audition without a DAW
Run the original first-wave utility from the collection root; for example Windows
PowerShell (substitute the actual extracted path and output path):
```powershell
.\Upstream\first-wave\Utilities\mhac_tts_audition.exe '.\MHACLogos.vst3' logos 'fold the light' '.\logos.wav' 57 3
.\Upstream\first-wave\Utilities\mhac_tts_audition.exe '.\MHACArticulum.vst3' articulum 'a door of glass' '.\articulum.wav' 45 3
```
Linux: use chmod +x on Upstream/first-wave/Utilities/mhac_tts_audition and
invoke ./Upstream/first-wave/Utilities/mhac_tts_audition with the same argument
order and Unix paths. These are inherited utility commands, not yet tested from
the combined layout. No host is bundled; use a qualified or owner-installed DAW.

## Verification
Compare external collection receipt SHA-256 before extraction. The collection
manifest hashes every other member. Upstream manifests retain their original
names and bytes; their relative paths refer to their original upstream package
roots, not this namespaced assembly. Admission/input-lock.json and inputs.json
identify both exact producing sources and archives. Evidence/ preserves outer
receipts, not newly executed host evidence. Original source/archive links are in
the input lock. Installation, independent hosts, listening and catalogue
promotion require separate evidence.
