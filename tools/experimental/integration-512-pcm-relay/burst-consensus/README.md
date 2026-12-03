# Bounded multiresolution PCM acquisition — Draft/HOLD

Refs #512 and #873. Author-side synthetic comparison, not an admitted runtime or human experiment. Extends the earlier 3 x 320-sample consensus without changing its Python source or the frozen #513 receiver. The original v1/v2 modules are pinned to 8012c8f7aa9f6074c3fe39283dae266a54ec2f1f, relay.cjs blob 3ba457f85f496e4d57d9789a2dc3b7d68fe2c071 and bound-v2.cjs blob 2aa2905d4f4d756276814d5ca941c02c51e63f97.

The candidate uses the actual pinned v1 header search, six disjoint 160-sample decisions with at least three valid votes, and the earlier 320-sample observations as an additional contradiction veto. Coarse and fine observations overlap, so they are not pooled as independent votes. Contradictory symbols become erasures; the original two-erasure-per-block limit, canonical AST/field validation, exact pinned encoder comparison and public tag remain. The API accepts one bounded PCM16 capture only. No clock estimation, streaming association, sender authentication, context authority or ACK admission. The public-tag forged ACK remains deliberately recoverable as a packet, not authenticated.

## Reproduce

From the extracted owner package, use Node 22 or a compatible Node runtime:

```
node compare-v2.cjs pinned rebuilt
```

From this repository directory, use `node compare-v2.cjs .. rebuilt` with the exact pinned parent files. The script refuses mismatched Git blobs; the output directory must not exist. Listen to the original digital captures at a low playback setting; they are synthetic tone sequences, not speech or physical recordings. The fixture stores all outcomes, selected WAVs, and three scheduled capture concatenations. Each test sends identical samples to the actual pinned JS v2 receiver, coarse-consensus JS adapter, and fine-consensus JS adapter.

## Executed author evidence, 3 December 2026

Linux Node 22.16.0: 91 finite cases. The 27 primary 320-sample bursts (3 seeds, 9 positions, 3 symbols per field block) recovered 0/27 pinned, 9/27 coarse, 27/27 fine. A second packet with 12 additional body/tag cases yielded 0/12, 0/12, 12/12. Mixed 80/160/240/400-sample burst lengths yielded 1/12, 4/12, 11/12. Preserve the fine refusal at length 400/offset 280. Twelve competing-tone, three persistent interference, three three-erasure, truncated, wrong-tag, splice and silence cases all refused by all three. Eight clean synthetic resampling cases at +/-500..5000 ppm: 6/8, 8/8, 8/8; not a clock-tracking claim. Clean onset and public forged-ACK controls retain expected behavior. No wrong decoded packets relative to the offered packet in this finite matrix; the public forged-ACK weakness remains. In one bounded receiver-local workload (two distinct offered packets; at most one optional clean full-frame repair) both packets are recovered with 96000, 96000 and 64000 captured samples respectively. Not an authenticated bidirectional protocol or general throughput estimate.

Receipt SHA-256: 921cb7b2811ade73c5cc14821382db88ab066bead54059330f97b2dae5bca087. This is author-side evidence only. Runtime adoption requires separate qualification against the actual clock-aware/streaming path, independent review, and applicable Windows/browser gates. No physical or human evidence. No changes to frozen protocol, cumulative evaluator, contextual composer or VST.
