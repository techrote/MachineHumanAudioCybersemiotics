# v79 portable storage corrective evaluation — HOLD

Refs #512. 29 Nov 2026. **This is an isolated evaluation, not runtime adoption.** The live Integration v79 source pin 074e148d2344759b2a49aa19216dc7c8b550f49f and existing delivery-qualification harness 371d0823e62143f645107a05f436617addd02842 remain unchanged; Interaction 68690f7fb88e033a9afff551a11c758a1dbb71ec remains separately assessable. Original Windows failure https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46244423647 and the prior adverse SQLite missing-current result https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/512#issuecomment-7253881145 remain retained.

The overlay keeps SQLite PERSIST + synchronous FULL, original payloads, independent witness and commit order. For current/candidate only, when the other record has been verified against the witness, missing or structurally damaged containers may be recreated. Preserve damaged files and sidecars in a fresh quarantine directory; other I/O errors refuse. Never reconstruct the witness or reporter from this mechanism. New synthetic sessions only; no migration of original files, no human/device work, no merge. Single writer, no physical power-loss or initial namespace durability claim.

Linux Node 22.16.0 / SQLite 3.49.1, targeted JS directory-fsync EPERM fault injection: 49 storage-cut + 122 storage-repair assertions, 199 scenario + 24 comparison + 9 path + 20 live replay = 423 checks. 40/40 generated scenario/comparison files byte-identical to archived baseline (SHA256 50eb77101bfd68549344a7b0808071023da3ec8326384285aa42ba8abb5f0e68). Actual process termination at four commit cuts, six repair cuts and four provision cuts, plus one uncommitted SQL transaction. Invalid witness, stale candidate, both corrupt, nonregular file refuse; orphan sidecar preserved. This is development-agent evidence, not independent acceptance. Linux fault injection is not Windows VFS or power-cut qualification.

Focused Windows workflow verifies 49 original source placements and five exact overlay blobs, then runs storage checks first, followed by existing native tests only if those pass. No new browser installation or redundant Interaction regression in this job. The old strict evaluator and its original failed witness are unchanged. Ordinary Windows browser playback/export and physical namespace/durability equivalence remain outstanding even if this focused job passes.

For a clean local Git checkout with the evaluation commit as HEAD and permitted origin access:

    python tools/experimental/integration-512-pcm-relay/storage-evaluation-v79/stage-and-run.py --git-repo . --output "../MHAC storage evaluation"

The command stages a fresh disposable directory, writes actual logs/receipts and returns nonzero on incomplete native evaluation. It does not alter the checkout. Do not confuse the narrow native PASS with delivery or independent acceptance.
