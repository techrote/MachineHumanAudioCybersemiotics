# PHONETIC PERFORMANCE WORKSHOP — M5 performance edition

Draft/HOLD, continuing #837. Frozen M3 b0ad3689c256aea4c210af00354d8dcb99e5263d
tree c36672b5024257dcb2af4ca4f68f929243bfed0e. First M4 application
6b722a5ba594cd5c1be6994daa366ed97ac4bdbd, tree 313a7191b9bde7cd2cf5d53326c0440dc6e664c4; native 46312586412 (3/3),
module 46312586390 (2/2), integrity 46312586401 (1/1). Independently
downloaded Windows 15330383618 outer
1eb3af3fac8508639d3feb12990b5eb67d580cea46480586e113703f480dcc07,
inner 8af42e4a28cae0d20658bc1d281af1bb65c0a82498e12d21ddfd38c4cb88175b,
manifest 95/95; Linux 15330806529 outer
af125680148f5a5055bd13edc73107098214ca86d1fd59f9a40198c410f21517,
inner 1feef65752d6b6409001e53f29dcca1b31fadd0df5c22c7813b050359359fe00,
manifest 91/91. M3 outer/inner hashes also independently reproduced.

## Refinement

Convex residue blending supersedes M4's additive mix to bound repeated
same-sign retirement, even when interrupted before fade completion. Old
residue is identity-free and cannot regain timeline authority. Onset is
intentionally gentle (new-voice attack and convex transition). No changes
to authoring schema, parameter or class identity, original preset files,
original score or first-wave conditional tracks.

The native witness accumulates an independent authored clock through
irregular tempo boundaries at five rates; completion must be within one
reference-rate increment. The actual SDK probe adds a known sustained
vowel and a sample-offset retrigger equality witness, then publishes an
active restore and delivers later sample-offset host gain automation
in the adoption block. This is sequential interleaving, not proof of
concurrent arbitrary DAW callbacks. Both built and extracted modules
must pass. Raw actual module recordings additionally report per-block
processing timing (including all eight-note captures); misses are retained.

## Audition

WorkshopSession/ is the unchanged 16-bar original authored schedule and
candidate module render. WorkshopSessionRefined/ is the performance
edition: staggered onsets, live retakes and transpositions in the existing
eight-lane canon, two interrupted/retriggered contextual performances,
and a final lower-register response. Reuses the authentic standard
paper-canon and glass-door presets. No new instrument or synthetic audio.
Both have editable score.json, SMF1 MIDI, event CSVs, and two actual
32-second stems rendered and byte-replayed from the extracted package.
The LOGOS/ARTICULUM MIDI and patch instructions are unchanged conditional
tracks. No claim of a rendered four-instrument session.

Load the same two VST3 presets in the owner host; use the matching edition's
folded-light.mid at 120 BPM, sync/transport disabled as in M3. Original and
refined editions use a shared clock and unnormalized stems. To regenerate:
python workshop_session.py --source score.json --out regenerated
python workshop_session.py --out regenerated --verify

## Comparative procedure

Retain M3 packages as immutable raw reference. Run the packaged analysis
utility with Python 3 and NumPy (pip install numpy):
python performance_compare.py M3-Windows.zip candidate-Windows.zip comparison --audition
Use a same-platform pair of outer Actions ZIPs. Verify exact outer hashes
against published receipts; the utility verifies nested CRC, path/case
safety, inner hash, manifest, source identity and equality of all original
authored files. It analyses eight stereo captures and both original
stems, including peak/RMS, adjacent-sample metrics, event-boundary metrics,
Hann-window 12kHz+ energy and exact raw hashes. Optional A/B copies concatenate
unchanged M3 and candidate float samples separated by 0.5s of silence; no
normalization. Refined stems get separate metrics. Broad spectral energy
is not an isolated alias measurement; no intelligibility claim.

First M4 original material: 10 pairs per platform, 28 exact authored files
each. Windows actual Two Lanterns revision boundary step .00782424 to 0;
Unsent Atlas interruption .02831733 to .00071739; Tide of Clocks interrupt
.00085276 to .00030090; second revision both zero. Composite boundary
values include other voices; global adjacent difference and high band
metrics are mixed, not uniformly improved. M4's actual irregular SDK
callbacks reported 0/2048 budget misses across built/extracted platforms;
these are hosted observations, not hard real-time guarantees. M5 must
be independently measured, not inherit M4 numeric evidence.

## Explicit remaining limitations

No local SDK checkout, owner audition, guaranteed graphical screenshot,
concurrent active-restore stress, controller asynchronous lifecycle and
multi-instance actual host stress, independent Element/Bespoke acceptance
or first-wave package qualification. Fresh acoustic state after seeks;
negative preroll clamped, sync missing beat position restarts, musical-only
discontinuities with continuous sample counters not detected; master-gain
automation remains sample-offset stepped. Keep all adverse evidence.
No merge, catalogue promotion or scientific claim; independent review and
owner acceptance remain required.
