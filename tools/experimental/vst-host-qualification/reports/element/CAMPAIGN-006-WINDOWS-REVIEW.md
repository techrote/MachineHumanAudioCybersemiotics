# Element Windows: campaign 6 independent evidence review

The two explicitly declared **active-save** cases pass their functional
qualification contract. Both original **stopped-save** cases still fail
restoration. The Element Windows campaign therefore remains **FAIL/HOLD**;
these scoped positive results do not complete M1 or authorize promotion.

## Exact campaign and provenance

- [Actual GitHub Actions campaign](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46285046658), Element Windows job `141415649066`.
- Implementation commit `5e8e907fdb40d266d6aa8dcb35472b42a50b8aad`, tree `5b8f407e0cb9d09677d6ec65a4d6aa6afa702bab`.
- Artifact `15320312128`, SHA-256 `c71712b8fdc13ef8c6be5eec8ca94f93285a0c8bf24af85407dcb7cd6494c722`; downloaded bytes were verified before safe extraction.
- Element source `b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac`, tree `43549483a09e5cd925e7aeeaeb6d2ad134c92164`.
- Actual Windows adapter executable SHA-256 `c55f686af5e90bdbcdd9476da1fb194a4346eb316803f2cc86cf1939eccda9a8`.
- Authentic MHAC distribution artifact `15268920483`, produced by run `46157580690` from source `df0175aa80487423d3dc9048e98b5de3c2bb1ad5`, tree `0bcde274891e2f7c4b2e28ee795376e418866d96`.

The [machine-readable independent review](campaign-006-independent-review.json)
preserves decoded state, actual parameter inventories, independent waveform
measurements, native rejection evidence and file hashes. Windows `.cpp` and
`.cmake` checkout bytes use CRLF: their receipt hashes exactly match CRLF
conversion of the published content. The raw platform-specific bytes are
recorded and cache-bound; this difference is explained and is not a substituted
source. The Python and Markdown adapter inputs remain LF.

## Per-case results

| Fixture | Native save | Fresh native restore | Whole declared case |
|---|---|---|---|
| Golden Receipt, original stopped save | PASS | FAIL: parameter 202 restores approximately 0.4 instead of 0.5 | FAIL |
| Freeze Socket, original stopped save | PASS | FAIL: parameter 101 restores approximately 0.8 instead of 0.5 | FAIL |
| Golden Receipt, explicitly declared active save | PASS | PASS | PASS, including four expected refusals |
| Freeze Socket, explicitly declared active save | PASS | PASS | PASS, including four expected refusals |

The improved stopped-case diagnostics preserve the complete actual inventory,
not only the first failed assertion. Golden Receipt also restores Gain to its
old approximately 0.7 value. Freeze Socket also retains old values for Mix and
Steps A, B and D. No callbacks, parameter reapplication or editor mutation are
inserted to conceal these failures.

## What the active cases establish

In each save process the complete requested parameter inventory is observed
before callback zero. Exactly one declared, silent, 256-frame native graph
callback then runs before native saving. In each separate restore process, the
native session loads and the complete parameter inventory is verified before
that process performs any callback. The same declared setup block follows.

Both phases report and preserve the exact operation order. Their separate setup
WAVs independently decode as 256 stereo frames at 48 kHz, entirely zero and
finite. The actual native observer records zero input MIDI events and exactly
one completed callback with 256 processed frames; no stimulus automation is
scheduled in setup. No counter reset hides earlier processing.

Independent decoding of the saved component state confirms these parameter
vectors, in the fixture's complete declared ID order:

| Plugin | Values actually saved in native component state |
|---|---|
| Golden Receipt, IDs 200–204 | `0, 0, 0.5, 0.5, 0.5` |
| Freeze Socket, IDs 100–109 | `0.5, 0.5, 0.5, 0, 0, 0.25, 0.5, 0.75, 1, 0` |

The main rendering then completes **375 actual plugin callbacks and 96,000
frames per phase**, separately from setup. Golden Receipt receives six actual
native input MIDI events; Freeze Socket receives none. Each main waveform has
192,000 finite float samples. Direct independent sample comparison gives a
maximum save/restore difference of **0.0 for both plugins**.

| Plugin | Independent main RMS | Main peak | Save/restore maximum sample difference |
|---|---:|---:|---:|
| Golden Receipt | approximately 0.006726826943 | approximately 0.039381284267 | 0.0 |
| Freeze Socket | approximately 0.062188204512 | approximately 0.100000001490 | 0.0 |

The actual native graph topology is identical after restoration. Post-render
parameter observations also confirm the declared automation: Golden Receipt
Gain reaches approximately 0.6 and Freeze Socket Rate reaches approximately
0.7 in both processes. These observations occur before any editor interaction.

Native `.els` bytes remain unchanged during fresh restoration:

| Project | SHA-256 |
|---|---|
| Golden Receipt active save | `2e51712a54c9a931dbfccc9659b53c91af59cd86d464102bf6fb3fcf9ae1909d` |
| Freeze Socket active save | `e5b988a4cc04d66a53284e534be9adf9af7050b26fb7bb94429ed84bd11a63fa` |

## Deliberate negative controls

Each active case establishes its positive baseline before running these four
controls. All eight controls produce native structured **FAIL**, exit code 1,
matching fresh invocation IDs and the intended diagnostic. The common control
result is PASS because the requested refusal occurred; this must not be confused
with the negative plugin invocation succeeding.

| Control | Actual native refusal in both plugin cases |
|---|---|
| Missing module | `Exact extracted module path does not exist` |
| Wrong processor identity | `Actual instantiated VST3 processor CID mismatch` |
| Malformed native state | `Malformed or incompatible native Element session` |
| Suppressed driving signal | `Output RMS below case-specific lower bound` |

The suppressed-signal controls retain their actual main waveforms. Independent
parsing confirms 96,000 finite stereo frames with RMS exactly zero in both.
No crash, timeout, absent report or unrelated startup error receives refusal
credit.

## Editor and project witnesses

Both active phases create, attach, show, focus and close the actual Element
parameter editor. The reported control interaction changes a real host slider,
observes the changed plugin parameter and restores it. The PNG specimens were
visually inspected: they contain the expected native control names and values,
including the post-render automation values above. This occurs only after
native state and audio observations.

These are **generic host parameter editors**. The frozen plugins provide no
custom editor, and their custom-editor check remains SKIP. The artifacts contain
real native `.els` sessions, XML inspection snapshots, main and setup WAVs,
editor PNGs and refusal logs. Their embedded module paths identify the Windows
CI extraction directory. Local execution should regenerate sessions against the
owner's verified local extraction; stock opening and physical listening are
separate, unperformed acceptance activities.

## Boundaries and successor work

The positive cases establish this source-specific, explicitly processed
parameter-state path for one instrument and one effect. They do not establish
arbitrary transient DSP-state continuation, stopped-before-first-callback
fidelity, a multi-plugin chain, parallel or sidechain routing, complete channel
and latency/tail coverage, speech-state fidelity, stock application acceptance
or human audition. Native processing remains genuine Element integration,
sharing JUCE's low-level VST3 implementation with the other host.

Keep the original stopped failures, retain the narrower positive fixtures, and
expand only through separately declared cases with independently verified
expectations. No mandatory promotion gate is authorized by this result.
