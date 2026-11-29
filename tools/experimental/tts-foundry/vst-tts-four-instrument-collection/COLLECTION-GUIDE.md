# MHAC — four-instrument speech composition collection

Draft/HOLD. The inner ZIP is the owner candidate; the outer GitHub Actions
ZIP includes final extraction replay, validator and digest receipts. No
catalogue promotion, release, independent application-host or owner listening
PASS is claimed. Assembly-README.md preserves the earlier assembly-only guide.

## Start here
1. Extract the complete inner ZIP to a fresh local path, retaining all four
   root .vst3 bundles and resource trees. Do not install duplicate copies of
   identical class IDs. Windows: a compatible x64 VST3 host and MSVC runtime;
   install or scan from the host's configured VST3 folder (commonly
   C:\Program Files\Common Files\VST3). Linux: configured VST3 path, e.g.
   ~/.vst3; consult Upstream/first-wave/Documentation/DISTRIBUTION-GUIDE.md
   for system libraries and executable permission guidance.
2. Audition Composition/reference-mix.wav, then the separate
   Composition/level-matched-audition.wav. Begin at low monitor gain.
   Composition/Stems contains unchanged raw stereo float32 actual module
   captures. The audition copy is linear gain only; no limiter or clipping.
3. Read Composition/README.md. Import Composition/folded-light.mid into the
   host at 120 BPM, assign the four named tracks to their matching modules,
   load the matching Composition/Presets/*.vstpreset. The exact CSV event
   schedules are the authoritative replay source; the MIDI is editable.
4. Edit LOGOS phonetic timing/stress/pitch; ARTICULUM tract geometry and
   trajectories; POLYPHONEME lane timing and audition; SEMANTIC VOICES event
   ledger, fictional context and role styles. Save to a new preset and
   restore with playback stopped. Retain the original reference.
5. For command-line replay without a DAW, follow the exact invocation in
   Composition/README.md. For original instrument guides and banks, consult
   Upstream/first-wave and Upstream/second-wave. The original M3 session
   and second-wave stems remain under Upstream/second-wave/WorkshopSession.

## Verification
Use the outer receipt to check the inner ZIP SHA-256 and the manifest digest.
COLLECTION-MANIFEST.json enumerates every other inner file; compare the
platform-specific hashes. Admission/input-lock.json and Admission/inputs.json
pin the original upstream sources and producing artifacts. Composition/render-receipt.json
records the schedules, preset and authored-state hashes, stems, reference
mix and separate level-matched audition. Evidence/ preserves upstream receipts.
The final SDK validators and actual fresh-extraction replay witnesses are in
the outer artifact, not inferred from the initial-render receipts in the inner
archive. Independent graphical editing/DAW and physical listening are still open.
