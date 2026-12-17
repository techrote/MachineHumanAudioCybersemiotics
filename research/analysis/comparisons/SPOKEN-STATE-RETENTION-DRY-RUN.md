# Delayed target response: synthetic scorer check

Run against an already rendered `spoken_state_fixture.py` bundle:

```sh
python3 spoken_state_retention.py BUNDLE_DIRECTORY > synthetic-retention.json
```

This calls the pinned virtual-clock verifier, verifies the PCM bundle, and leaves all 32 primary trials unchanged. The synthetic follow-up appears 2,000 ms after the scripted initial action; the inclusive response deadline is another 1,000 ms later. Those amounts are design inputs, not measured hearing, latency or memory. No playback.

The scorer receives a hidden designated slot only after the fixed script emits one reply for each matched pair. Display labels (Cedar / Cedar), the visible observation and the reply are identical for both keys. Correct/wrong in this pair exercise scoring, not inferential accuracy: the intended slot is unrecoverable. Loss leads to explicit abstention, not a correct slot response or timeout. Missing, early, late and invalid (including status-cue recall in place of target recall) are recorded separately. The exact deadline remains inclusive. For a later retention experiment, use identifiable target cues in the positive condition and leave unidentifiable and lost cues as separate controls; do not pool these rows into a retention rate.

Verified against eSpeak NG 1.52.0 (Debian signed index, binary SHA-256 `55307f0c6ba2ab4e18d546708072f72fc63716dce2f5f1b3391ef1cc2360d7ee`). Two byte-identical dry-runs yielded 14 rows: two each correct, wrong, explicit abstention, missing, early, late and invalid. A one-byte PCM change refused before output; a mismatched ambiguity pair was rejected; a boolean slot, fractional early/late boundaries, exact deadline and abstention were tested directly. Virtual-clock source and original fixture remain byte-identical. On the verified local bundle, manifest SHA-256 `6274f446020c4af38d769e965ccdf81a68bb14f63b46527e96ac39a67948bd47`, CSV/WAV capture not added, JSON receipt SHA-256 `befc984de7e50b56754183a0cb1d2e1a4581fb38369412c79cade733ff8dfbcc` (manifest commits to local render provenance). Source SHA-256 `86170c602c2f5ee3591f4565f8377bbc1f803a4fe1d468d9e73c17981f4c8cb8`. No corpus or protocol admission, no human result.
