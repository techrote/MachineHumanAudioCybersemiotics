# Foundry-003 independent corrective audit — 29 November 2026

Draft/HOLD. Reviewed exact application `6b13897578d1842d195540b4ae7828d85be89ce6`, tree
`92d349ce140afd394a5a0853d73180c0e4e07700`, from #833, frozen #826
`d5bd6a130bb07ab5347f1ca54442b9949fb03b33`. Single independent model session,
no subagents or human reviewer. Main observed 495a98ca12bae467a507031f04931aa4254b1866.
No branch of another worker changed. #823/#824 remain open.

## Original package evidence (independently downloaded)

Windows 15316054483: 14,454,999 bytes; outer
cd143195e82b13fc92a6921e6e7e911ee68391f3f52d8c967e21c80a44ae912b; inner
9734b852c6b530cd3cfc3928e023a3b7acbe728dce467157500ea3ad42e9c3cd.
Linux 15316621867: 13,666,211 bytes; outer
c86620bcf06ce4120a2f597d45d1aa54dac79b342db6cceb8ca11296135ae5fa; inner
e3e31c35a5f9d690f55b734a773df15e081941640b17ba2b4050295eb25e84eb.
All four SHA-256 values matched downloaded original bytes. Both outer/inner
ZIP CRC/path/casefold/regular-file checks pass, exact manifests 44 Windows
and 40 Linux payloads pass. PE32+ x64 and ELF64 x86-64 confirmed. Original
SDK lock and recursive pins are recorded in source.json; tree independently
matched Git commit API. Archived actual SDK factory enumerations match
both class pairs and built/final-extracted host logs; all eight validator
logs record 47 pass/0 fail. Six extracted logs per platform, external to inner
archive; no separate first-extracted campaign claimed. Original bytes and
native float WAVs preserved, PCM16 module smoke copies not raw stereo.
Both UI descriptions' normalized Git blob hashes match exact source.
Original campaign 46277294722 jobs 141391330583/141391330754/141391330835;
46277294756 jobs 141391305643/141391305800; integrity 46277294634 job
141391377560 all success. Job log exact checkout and PACKAGE_PASS checked.

## Findings ledger

| ID | Severity / classification | Causal source witness | Disposition / required regression |
|---|---|---|---|
| F3-R01 | High, both | vst3.cpp snapshot_locked/automate/adopt: scalar saved reads can combine automation points across a block; pending restore can be adopted while a later producer builds its packet, and restoreParams may replay it over subsequent automation | Corrective candidate uses coherent completed-block seqlock snapshot, audio-owned restore epoch and explicit producer restore epoch. Only nonaudio readers retry. Concurrent witness; active restore interleaving SDK test still required. |
| F3-R02 | Medium, both | vst3.cpp notify tests applied epoch after publication: producer cannot infer whether dirty slot was actually displaced; audio may have taken prior slot before publishing applied epoch | Candidate uses exact displaced dirty slot from mailbox exchange. Deterministic supersession tests plus concurrent stress. |
| F3-R03 | Medium, Poly | start_score uses legal explicit host IDs 2000000000+i on channel 15. Same host key can retrigger or release internal voice | Candidate adds distinct runtime identity domain (no wire change). Native regression for simultaneous host/internal ownership and release. Same reused host ID and same pitch remain inherently indistinguishable. |
| F3-R04 | Medium, both | reset_runtime did not clear transportSuppressed_; cancel during play then lifecycle stop/restart with no stopped block can suppress future transport | Candidate clears suppression on runtime reset; SDK cancel/lifecycle witness remains to be expanded. |
| F3-R05 | Medium, both | read_bytes reads FV01 declared size but silently ignores suffix beyond it | Candidate checks trailing byte at state chunk EOF; SDK trailing rejection and unchanged accepted state regression. Host stream EOF behavior remains a compatibility gate. |
| F3-R06 | Medium, packaging | README says native M0, no CIDs/DAW despite actual modules; moduleinfo optional and set-only comparison permits duplicates | Candidate reconciles status/dependencies and requires exactly two SDK moduleinfo CIDs. Package replay required. |
| F3-Q01 | Missing qualification | Baseline mailbox not stressed; bounded plan copy, allocation instrumentation, dense process timing and active restore interleavings not proven by native profile | Candidate adds mailbox and snapshot stress; no full RT guarantee; measure actual SDK process and adoption costs before closure. |
| F3-Q02 | Missing qualification | Linux artifact imports libxcb-cursor.so.0 absent in audit container; Windows VC runtime imports present; no actual local independent factory load possible | Archived factory receipts verified; target dependency installation documented. Local factory re-execution and attached Linux editor remain open. |
| F3-Q03 | Bounded design / workshop | Steals, same-role replacement, abrupt cancel, spectral modulation aliasing; restart-on-seek is documented | Workshop owns aesthetics/authoring; measure adverse discontinuity and do not misstate context semantics. MIDI all-notes-off mapping open. |
| F3-Q04 | Missing qualification | Actual module capture stores only left-channel PCM16; raw native specimens are different render path | Preserve originals, label conversion; add actual stereo float capture in later focused qualification if required. |
| F3-Q05 | Missing qualification | Controller receipt ordering and editor destruction under async host delivery, malformed queues, restore stream host variation, full contextual edge corpus, independent hosts | Require targeted SDK regressions; no proof from prior validator alone. |

The native 48kHz eight-voice 256-frame profile (512 blocks) reports Windows
p50 108.5/p99 117.4/max 334.4 us and Linux p50 150.021/p99 170.91/max
185.508 us, deadline 5333.33 us, zero misses. This is native tick-only on
hosted runners (windows-2022 and ubuntu-latest), no dense automation or
prepared-plan adoption; no hard-real-time claim. Native float specimens
finite, peaks 0.018677–0.189267; actual PCM16 smoke copies peaks
0.016174–0.145111. No intelligibility or naturalness claim.

## Candidate status

Corrective source and tests are a new stacked Draft/HOLD candidate;
not qualified until exact-head Linux/Windows/native/sanitizer/module and
extracted campaign completes and independent delta review closes remaining
material witnesses. No native SDK checkout or independent local full build
was available in this session (container GitHub DNS inaccessible).
No merge or promotion. Workshop should preserve CIDs, PP01/SV01/FV01,
use distinct internal identities and completed-block automation snapshots,
and consume exact displaced-generation receipts. #832 and #834 should
retain original baseline provenance and wait for a qualified successor.
