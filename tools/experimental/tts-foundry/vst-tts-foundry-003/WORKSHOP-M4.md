# PHONETIC PERFORMANCE WORKSHOP — M4 initial implementation

Draft/HOLD, continuation of #837. M3 frozen application b0ad3689c256aea4c210af00354d8dcb99e5263d, tree c36672b5024257dcb2af4ca4f68f929243bfed0e.
No merge or catalogue promotion. This is a candidate, not qualified delivery.

## Acoustic contract
POLYPHONEME: 8 owned voice slots plus one identity-free stereo declick residue per
slot. SEMANTIC VOICES: 4 current speakers plus one identity-free residue per
role. Residues retain only the last emitted stereo sample, fade via a 4 ms
smoothstep and never execute a phone, contextual event or MIDI identity.
Repeated replacement captures the last composite rather than stacking tails.
New onset ramps over 4 ms; explicit native cancel, state restore, plan adoption
and lifecycle reset remain hard silence. Live semantic note-off/transport stop
revokes the timeline immediately and reports a 4 ms acoustic tail. Poly note
release retains its 20 ms bound. Existing UI command cancellation remains hard.
Phone boundaries blend pitch, gain, excitation and resonator coefficients
(Poly) or spectral carriers (Semantic) over up to 4 ms and no more than 20%
of the current phone. Natural end has a 6 ms wall-time taper (limited by the
remaining phone); new onset is fresh after seek. Harmonic partials roll off
before Nyquist; semantic modulation reserves sideband headroom. Not ideal
bandlimiting, and no perceptual/linguistic claim.

## Timing contract
Compiled units use rounded reference-rate frames, authored milliseconds and
lane rate. At tempo sync reference tempo is 120 BPM; speed is BPM/120.
Host valid musical position at transport start or sample-position discontinuity
maps to reference frames as beat * sampleRate / 2. Unsynchronised transport
maps absolute project samples. Negative positions clamp to zero; absent or
invalid musical position in sync mode explicitly restarts at zero. No
invented tempo history. Continuous play accumulates speed per sample; an
in-block tempo-sync automation change applies at its sample offset, transport
toggle still applies at block boundary. Tempo from context applies for that
block; intra-block host tempo ramps are not reconstructed.
The bounded cursor removes delayed-lane overshoot, seeks within one-shot
phones and modulo-reduces loops. Semantic seek applies all due compiled
events in authored order, including cancellation/replacement, with each
surviving role located at the current authored offset. Oscillator, filter and
noise history is not reconstructed; seeking uses fresh acoustic state and
attack, and a transport discontinuity hard resets host-note ownership as in M3.
A sample-position discontinuity is the seek trigger; musical-only discontinuity
with continuous sample counters, pre-roll scheduling, click-free hard seek,
automation smoothing of master gain and independent-host semantics remain open.
No work proportional to elapsed time; bounded scans of 8 x 96 phones and
32 x 96 phones. No new wire field, parameter, CID, heap allocation or mutex
on the newly added render/seek path.

## Qualification
New native witnesses for residue continuity/revocation, rapid retrigger,
remaining delayed onset, bounded loop offset, past-end seek and five sample
rates. SDK probe extends its existing actual module transport test with
irregular block lengths, dense gain automation, a tempo change and a far
musical seek after dialogue end. Reports actual process duration p50/p99/max,
max per-block budget ratio and misses as observations, not hard RT proof.
Existing M3 gates, eight compositions, and frozen comparative archives
unchanged. Run exact-head native (including sanitizer), SDK/extracted and
integrity; retain all adverse logs. No local repository/SDK access or actual
physical audition in this session. No independent reviewer/subagent.

## Remaining
Actual comparative M3/candidate archive analysis, refined Folded Light /
Glass Door edition, live gain/pitch trajectory tuning, release/interruption
and transport adverse captures, cumulative drift measurements, actual-host
restore interleavings/controller lifecycle/multiple instances, genuine
screenshots and independent Element/Bespoke review remain open. First-wave
tracks conditional; no fabricated audio. The first-wave distribution and
host programme are not modified. No scientific, semantic or intelligibility claim.
