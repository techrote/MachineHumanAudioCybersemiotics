# MHAC VST mainline integration
Refs #607, #626, #632. This directory is the optional integration/release layer; original independent CMake and DSP source paths are retained. The immutable input catalogue records the 14 source subtrees (15 authorized PR snapshots including Three Winters parent), 16 factories, historical qualification runs, seven official SDK gitlinks and source-specific caveats. New packages must identify their actual combined-tree checkout, never an older source PR.

The source freeze is 387 additive paths relative to main 495a98ca12bae467a507031f04931aa4254b1866. The 374 source/lab files are transplanted with exact tree identities. The 12 individual Windows workflows retain their original tests and now also respond to a deliberate full release request; Golden Receipt and Freeze Socket have an explicit validator ERROR gate, and SDK notice collection includes all seven parts where the original used four. The original historical #633 workflow is preserved byte-for-byte, including negative witnesses. A new fresh Trace Bell/Shuttle qualification workflow reuses its independent native/SDK/host/package tail without requiring expiring historical downloads. The full release pipeline consumes only exact-head artifacts from the 13 bounded Windows build workflows. Ordinary research/documentation commits do not request a full VST build.

Version caveat: Erasure Loom XL's module root metadata is 0.2.0 and its classes are 0.1.0; this explicit expected mismatch preserves existing IDs/latency. Afterimage Choir keeps its historical MHACAfterimage bundle and class identities. Three Winters is the corrected 0.2.1 stack. #749 is pinned to ae5010fb7, not the advancing budget-control candidate.

A new release is explicitly requested by changing release-request.json with a reviewed catalogue. Main push qualification is triggered by this file only. No current mainline acceptance, independent review, human audition, scientific acceptance or DAW compatibility is implied by this source freeze. All historical artifact links in catalogue.json are regression evidence, not a new distribution. Preserve the original Foundry PRs and catalogues; no schedule settings changed.

Native and Windows build/host instructions and final packaging will be provided by the release layer. Do not install an unqualified candidate or bypass independent review.

## Cumulative successor staging

See [CUMULATIVE-SUCCESSOR.md](CUMULATIVE-SUCCESSOR.md) for the staged 17-plugin successor and its still-required exact-head gates. Historical foundation evidence remains separate.
