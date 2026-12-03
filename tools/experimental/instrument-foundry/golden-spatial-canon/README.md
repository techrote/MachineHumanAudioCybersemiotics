# Golden Receipt — four-lane spatial canon (Draft/HOLD)

Refs #446 and #447, exact parent eb78ea3b7a08a646910e66235724f259aeeb8190.
Pinned native engine Git blob 482ffd924042f201c513a5e68c1b3e6a95c54999.
Creative extension of the original normalized timing fingerprint instrument,
whose formal source is #428 / draft #429 (07fb2f67a5a2cf26312699410f00152033cae843).
No new formal or perceptual claim.

Four separate donor engines, fixed 16 voice slots each, per-lane shape,
deletion, span, pulse width, gain, static linear stereo pan and 5–96 EDO.
Degree zero is A4; nearest MIDI key + fractional cents preserve the tuning
subject to the donor's frequency cap. Linear pan uses channel weights
(1 +/- pan)/4 for conservative mix headroom. Explicit globally unique
positive note IDs in the score renderer; excess notes cause a failed
render, not silent stealing. Native Rack uses fixed arrays. The offline
score reader, event list and rendered samples do allocate memory; no
claim of realtime host execution. External Rack clients must use unique
IDs within each lane and serialize setup.

Build from this directory with GCC or Clang:
    c++ -std=c++17 -O3 -fno-fast-math -ffp-contract=off canon.cpp -o canon
    ./canon test
    ./canon render constellation.txt constellation-output
    ./canon render shadow.txt shadow-output

MSVC intended (not tested): cl /std:c++17 /EHsc /O2 /fp:precise canon.cpp
then canon.exe test and render commands. Output directory must be new.
The CLI produces stereo PCM16 at 48 kHz. Edit the text scores, retain four
lane definitions and one or more notes. Lane columns: index 0–3, EDO,
pan -1..1, then five donor normalized parameters. Shape below .5 means
golden; deletion selects 0..4 by rounding normalized value times 4.
Note columns: start ms, hold ms, lane, signed EDO degree, velocity (0,1].
Up to 1024 notes and 60 seconds authored horizon; parser validates score
before rendering. The offline renderer adds 100 ms silence/decay margin.
Score order does not have to be chronological. Note-off precedes note-on
at equal sample positions. Note IDs assigned in score order. A note may
finish its motif naturally before the requested note-off.

Author execution 2026-12-03: GCC/Clang O0/O3, GCC UBSan, all PASS native
tests at 16, 44.1, 48, 96, 192 kHz. Exact stereo doubles across partitions,
golden deletion alias pair, mirrored pan and isolated hard-left donor
scaled by .5; 64 voices admitted, 65th refused in saturated lane, lane
release isolated. Incomplete score and existing destination rejected.
Constellation 261120 frames SHA256
b4eb19387cae8ccd20337a81d2d05912b04f30756d66ed367342fd0b9f1e7853;
Shadow 216000 frames SHA256
a1b2ddd43911d6094c9cbcd8bed7890a215822a7969332a0cc715463d1a6f61b.
Both WAVs identical between optimized GCC, optimized Clang and UBSan,
with final 100 ms silence in PCM16. Conservative mix peaks .06064 and
.04132 FS; do not mistake their quietness for a listening result.

No modifications to the frozen donor, its VST3 wrapper, class IDs, GR01,
workflows or catalogue. Not a new plugin, DAW, MIDI-device or SDK build.
Prior exact #447 Windows/validator qualification remains separate.
SDK 3.8.0 required for any eventual adapter; local network DNS unavailable.
Independent review, Windows and subjective audition outstanding.
AI-assisted author implementation; no participant or human evidence.
