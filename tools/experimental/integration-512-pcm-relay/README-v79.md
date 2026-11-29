# MHAC v79 — comparative session export (Refs #512)

Synthetic-only, read-only adapter over v78 (parent be6d4b1ebad442a972b267ce8adb7c39effbe862). No protocol or scheduler change. Stop dispatching before capturing. Use a fresh output directory for every command. The capture uses explicit loopback HTTP GETs, checks WAV bytes and format, and checks that state is unchanged between the beginning and end. It does not guarantee a concurrent snapshot or independent decoder verification. Preserve partial output if filesystem writes fail.

Start the v78 laboratory as documented in README-v78.md. After a scenario completes, run in another terminal:

```
node compare-v79.cjs capture http://127.0.0.1:8765/ captureA
node compare-v79.cjs compare captureA captureB comparisonAB
```

Capture B from a separate session with the same scenario and budget. The comparison recognizes matched arbitration job definitions or repair scenarios with matching first five jobs and at least seven identical recorded entries in enqueue order. It does not prove causal equivalence for arbitrary user-edited traces. The JSON separates requester reports from evaluator-only effects, conservative charges from recorded wire samples, and pending reservations/deliveries from completed effects. The HTML embeds verified WAV bytes for portable side-by-side audition, starts at 12% digital volume, and pauses other audio on play. Start with low device volume; playback is manual. SHA256 verifies bytes against supplied trace metadata, not authenticity or semantic truth. No participant evidence.

Native reproduction: `node build-live-v78.cjs`, `node test-scenarios-v78.cjs NEW_FIXTURES`, `node test-compare-v79.cjs NEW_FIXTURES NEW_RESULTS`. Browser test `python test-browser-v79.py` expects comparison79-results/repair/comparison.html; ordinary file navigation attempted first. Linux Node 22.16.0: v78 199 assertions and 30/30 archived files reproduced; v79 24 assertions twice, matching outputs. Chromium 144 ordinary file and localhost navigation blocked by environment; injected offline HTML playback and v78 native HTTP bridge functional tests passed. Windows, physical listening, concurrent writers, browser enforcement and independent acceptance remain HOLD. One AI-assisted implementer. No external imports or new license grant.
