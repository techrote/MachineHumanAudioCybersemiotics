# Comparative laboratory — evidence snapshot 2026-11-29

Draft/HOLD. Local Linux Python 3.13.5 / NumPy 2.3.5. Seven outer SHA-256 digests matched GitHub; 65 declared payload hashes verified. 111 original WAV members (109 unique SHA256), 34 derived CYD fixed-window rows, total 145. No original rail-clipped sample or wholly silent WAV. 17 shared ESP plans, all five explicit phone/stress sequences matched. No physical or human evaluation, no independent review, no Windows lab run.

## Source custody and coverage

- FM-1 #40: runs 46200086778 and 46200086801, archives 15284913996 and 15285810149. Six native specimens, 17 receipt rows per engine, 18 virtual-target WAVs. Embedded source and target pins verified. Current head differs; no equivalence inferred. #37 historical checkpoint 0b81b66530a9b1af496ec54e2187cc5b6b0cc1a6.
- CYD #25: run 46196156407 archive 15284555702. Workflow checkout 84a475484e5b86a080b68dd26b7c5727eb0755ce is synthetic PR merge but has identical tree to event head 6a3de390056c85b1fd93b8bdcdbfa1e7a47382cd. Two combined corpus WAVs and two separate specimens. 17 attempted, 13 valid/4 truncated parser cases; identities not logged. Source specifies 48000 frames plus 2400-frame gap at 24 kHz. Derived windows do not certify completion. Windows NO_ENDPOINT; physical NOT RUN.
- ESP32-S3 #30: run 46262599470 archive 15310697923. Explicit PR-head workflow checkout; no native embedded source receipt. 25 WAVs per engine including 17 shared cases. Original freeze e80988311bfea407d6890373a3244b7d446f9678 and failed 4927113c5d0f58e0ce7f03d45f19bdd5d186cd59 preserved. Target build PASS not physical.
- VST #826: run 46196184802 archives 15283807398 (18 native WAVs; workflow source verification, no embedded source file) and 15284255669 (6 module/utility WAVs, source-head and inner ZIP verified; no historical complete payload manifest). #828/#829/#830 separate distribution successors. Not the common corpus.
- FM-1 #43: run 46261223046 archive 15309962918, four CHIMERAVOX and five SEMANTIC HERALD WAVs; 17 CHIMERAVOX receipt cases. Source receipt checked; virtual-target archive not inspected. No candidate-only placeholders counted. 10/16 actual recovered engines, all eight first-wave plus two second-wave; six second-wave remain absent from this snapshot.

Corpus exact Git blob 6148846e3682acaea86df306d147e44e06832924, SHA256 5935af625197e3754fb3febda4a9632cbe63abe7aed522923c9f68ffb991fb69. Source 4927113c5d0f58e0ce7f03d45f19bdd5d186cd59. Expansion original provisional fixtures, not dialect authority.

## Findings / scoped owner handoffs

| Engine | Witness | Next correction |
|---|---|---|
| VOXFORM | 15284913996 tts-common-corpus.txt 17 receipt IDs; 15285810149 voxform.wav 1.47476 s exact zero tail | Export full per-item actual plans/WAVs/control map |
| GLOSSOLALIA | same archives, glossolalia.wav 0.58630 s exact zero tail | Separate text/explicit/generative modes and export per-case plans/WAVs |
| VOCALIS | 15284555702 vocalis-common-corpus.wav, 13 valid/4 truncated aggregate | Log per-item parser status and completion; capacity-boundary tests |
| PHONOGRID | 15284555702 phonogrid-common-corpus.wav fixed 2 s | Record accepted grid steps, completion, parser/import/render caps separately |
| MICROVOX | 15310697923 median >4 kHz power 0.0911%; 5/5 shared explicit plans; hello-world doubled L | Dialect-aware provisional G2P review; establish cross-host tolerance |
| LPC-SPEAK | 15310697923 median >4 kHz power 92.776%, centroid 17157 Hz vs MICROVOX 466 Hz; hello-world RMS 0.01252 vs 0.12898 | High-priority excitation/pole/frame-response and vocal-band investigation, not intelligibility verdict |
| LOGOS | 15283807398 nine native pairs; 15284255669 loaded spoken/musical | Execute 17 shared cases and actual phonetic plans; preserve module/state |
| ARTICULUM | 15283807398 question/melodic/sound-poetry and 15284255669 utility peak 0.998962, no rail clips | Investigate headroom/saturation, preserve original raw |
| CHIMERAVOX | 15309962918 chimera-0..3.wav and 17 receipts | Export full actual plans/WAVs and inspect target route |
| SEMANTIC HERALD | 15309962918 herald-0..4.wav fictional states | Randomized wrong/ambiguous/null cues, preserve competing interpretations |

Independent local Linux host replay from digest-pinned ESP GCC O2 artifact: 34/34 frame counts; 6/34 byte-identical, remaining 28 max 1 PCM16 LSB. Largest measured RMSE 0.0123 LSB. Numerical discrepancy remains; math library/runtime tolerance requires independent review. No fabricated bit-exact pass. Nine local unit tests PASS; Windows and extracted qualification not run. F0 candidates and spectral bands descriptive only, not validated formants/voicing.

## Next gates

Prioritize LPC high-frequency and ARTICULUM headroom; no cross-repo branch edits. Complete comparable actual source-build adapters, per-phrase complete media/plan receipts and dialect-aware oracle. Add validated formant/voicing analysis and optional pinned local ASR. Execute independent extracted Windows/Linux qualification. Physical target/capture and formal listening remain owner-gated. Prepared scores are not rendered cross-engine works. No merge/scientific promotion.
