# M5 exact final collection — independent host intake staging

Refs #831, #832, #843. Draft/HOLD, no application-host qualification. This disjoint staging branch starts at #832 eede8729672257721f853ef5367372ec1e6e0cbe, leaving #842 and #846 unchanged. No new PR yet to avoid rerunning the unrelated native diagnostic.

Reproduce with Python 3 standard library:
```sh
python audit.py github-actions-artifact-15367853489.zip github-actions-artifact-15369197038.zip > receipt.json
```
Use the actual final [Linux](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46398346821/artifacts/15367853489) and [Windows](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46398346821/artifacts/15369197038) outer ZIPs, not the PARTIAL artifacts. This exact-pin, read-only inspector never extracts or executes files; it is not a general untrusted ZIP extractor. Actual host acquisition still uses the existing safe extraction and live metadata verification contract. Output includes complete bundle payload SHA-256 maps for candidate host fixtures and separately pinned score/state/stem records for both editions. Never substitute donor or historical debugger artifacts by matching class ID.

Executed 1 Dec 2026 on the two downloaded final artifacts: both outer/inner/manifest identities, all 327 Linux and 330 Windows manifest member byte counts and hashes, eight native binary architecture headers and 16 platform/edition/track state/stem bindings pass. The producer's four actual jobs succeeded. No native application executed.

## New portability witness

Direct raw byte comparison of the actual Replay/{Original,Performance}/AuthoredState/*.bin found these differences **in each edition**, with equal lengths across platforms:

| Track | Bytes | Differing byte positions (zero based) |
|---|---:|---|
| LOGOS | 876 | none |
| ARTICULUM | 4744 | none |
| POLYPHONEME | 7257 | 1810, 2711, 3612, 4513, 5414, 6315, 6331, 7216, 7232 |
| SEMANTIC VOICES | 10541 | 187 |

Original and Performance raw authored-state hashes agree within each platform for each track. Cross-platform second-wave differences are observations, not evidence of semantic mismatch or a proven serialization defect. Preserve per-platform reference state and obtain a Foundry-coordinated semantic field-level explanation before claiming cross-platform state portability. No tolerance has been changed.

## Next host gate

Use this receipt to construct explicit 48 kHz/256-frame, isolated core save/restore cases with actual module identity, declared source-derived parameters and positive audio, negative controls and distinct editor lifecycle cases. Derive first-wave parameter inventory at 672c3384f9c0162eb4fb83f7ec4685e7aee2ab23 (logos_vst3.cpp blob 79020a26477712ea84f36da080e5920cec05894f; articulum_vst3.cpp e3163756e5b42360d5246b1a6a848ed174995d84). Second-wave source 7c7b538bc00dc23beabbd32ef0bfb3313fbb7ae0, vst3.cpp blob 8aabe5cc6b99b74ae5e6ef775860c72fce20b9fb: POLYPHONEME IDs 2300–2303, SEMANTIC VOICES 2400–2403. Core default-score and authored preset cases are distinct. Do not assume the existing adapters already import an arbitrary authored raw state; add a separately reviewed host-layer contract where necessary. Preserve actual stopped-save and native initial MIDI cases, and never equate a successful default-score case with native preset import or authored state fidelity. Existing #846 historical ELF fault evidence does not establish M5 editor behavior.
