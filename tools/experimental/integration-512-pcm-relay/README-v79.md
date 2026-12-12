# MHAC v79 — comparative session export (Refs #512)

Synthetic-only, read-only adapter over v78 (parent be6d4b1ebad442a972b267ce8adb7c39effbe862). No protocol or scheduler change. Stop dispatching before capturing. Use a fresh output directory for every command. The capture uses explicit loopback HTTP GETs, checks WAV bytes and format, and checks that state is unchanged between the beginning and end. It does not guarantee a concurrent snapshot or independent decoder verification. Capture and comparison now stage and verify the complete output in a sibling temporary directory before renaming it to the fresh destination. On a recoverable synchronous write or publication failure, retry using the same destination after removing the cause; existing destinations are refused and preserved. Do not run concurrent writers or assume power-loss durability. If staging cleanup itself fails, preserve the remaining staging directory for inspection.

Start the v78 laboratory as documented in README-v78.md. After a scenario completes, run in another terminal:

```
node compare-v79.cjs capture http://127.0.0.1:8765/ captureA
node compare-v79.cjs compare captureA captureB comparisonAB
```

Capture B from a separate session with the same scenario and budget. The comparison recognizes matched arbitration job definitions or repair scenarios with matching first five jobs and at least seven identical recorded entries in enqueue order. It does not prove causal equivalence for arbitrary user-edited traces. The JSON separates requester reports from evaluator-only effects, conservative charges from recorded wire samples, and pending reservations/deliveries from completed effects. The HTML embeds verified WAV bytes for portable side-by-side audition, starts at 12% digital volume, and pauses other audio on play. Start with low device volume; playback is manual. SHA256 verifies bytes against supplied trace metadata, not authenticity or semantic truth. No participant evidence.

Native reproduction: `node build-live-v78.cjs`, `node test-scenarios-v78.cjs NEW_FIXTURES`, `node test-compare-v79.cjs NEW_FIXTURES NEW_RESULTS`. Browser test `python test-browser-v79.py` expects comparison79-results/repair/comparison.html; ordinary file navigation attempted first. Linux Node 22.16.0: v78 199 assertions and 30/30 archived files reproduced; v79 24 assertions twice, matching outputs. Chromium 144 ordinary file and localhost navigation blocked by environment; injected offline HTML playback and v78 native HTTP bridge functional tests passed. Windows, physical listening, concurrent writers, browser enforcement and independent acceptance remain HOLD. One AI-assisted implementer. No external imports or new license grant.

## Standalone publication-recovery successor (12 December 2026; Draft/HOLD)

This source-only successor preserves the historical contextual candidate `918ceeb8dcceff93fc86e0dad4e4df46e55af619` and all cumulative evaluator copies, pins and manifests. The corrected module is Git blob `c779b728e311072d12544e35e67b5cf4a5db3753`; the exact differential probe is `cc62d167a40ee374475be29446ab74b6edb8f4b0`. See [original execution and adverse controls](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/512#issuecomment-7657212451).

For reproduction with Node 22.16.0: in a fresh writable work directory, copy the matching original Integration source directory (original comparison blob `219372752fe11f0968f0adfb75618b489e2104ff`) to `base/`, duplicate to `corrected/`, replace only the latter's comparison module with the corrected blob, and copy `delivery-qualification/comparison-publication-recovery/probe.cjs` to the work directory. The originally executed environment was the authenticated extracted 071A package (artifact 16350491938, outer SHA256 `3b9dd63ec04f59aff104c8662afe289faf7b826365ca9292c89d3ef04963d02d`). Run from the work directory:

```
node base/test-scenarios-v78.cjs fixtures
node corrected/build-live-v78.cjs
node corrected/test-compare-v79.cjs fixtures regression
node corrected/test-compare-paths-v79.cjs fixtures
node probe.cjs evidence > differential.json
```

Use fresh output directories. Prior exact-module execution: five original partial-publication failures, nine corrected recoveries and six preserved destination conflicts; recovered JSON/HTML/PCM byte-identical to unobstructed reference. The original scenario suite passed 199 assertions, the corrected comparison suite 24 and path-portability suite 10. The probe uses process-local injected filesystem failures and POSIX symlinks; it does not demonstrate actual disk exhaustion, concurrent writers or power-loss recovery. This is previously executed Linux author evidence, not a fresh full-branch, Windows, browser or independent acceptance result. Mergedown owns cumulative adoption.
