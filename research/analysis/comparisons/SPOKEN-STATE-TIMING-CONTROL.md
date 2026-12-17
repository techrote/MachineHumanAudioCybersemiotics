# Spoken state versus timing: synthetic listening fixture (Draft/HOLD)

Refs #5 and #6; not a screening decision, admitted study, change to protocol, or recruitment plan.

## Evidence boundary

Live main was 495a98ca12bae467a507031f04931aa4254b1866 on 2026-12-15 UTC. On that pin, `research/registry/generated/evidence-flow.json` (blob 89b9c58761ad20ce67daad1119114118a2bd503d) reports 22,761 hits, 313 runs, 242 publication identities, 241 usable sources, 4 unavailable publications; 9 TA (6 advance, 3 uncertain) and 9 FT (5 pending, 3 awaiting text, 1 excluded); 0 included publications/studies, 0 experiments/samples, 0 selected theoretical publications. The auditory-lane coverage memo (blob b32a0a9113f08da09139f25ebaf367c8b9895262) records 585/585 for EQ4, but EQ1 and citation chaining remain partial. Frozen Track E v1 cutoff: 2026-10-04 (freeze record blob 79821fc788a9d441f462993025dab9e74792ac62).

One supplementary web query, not a database rerun: `human robot spoken uncertainty voice experiment synthesized speech uncertainty trust pauses full text Kuhne 2020 robot speech uncertainty`. The peer-reviewed primary 2024 article [10.3389/fpsyt.2024.1347913](https://www.frontiersin.org/journals/psychiatry/articles/10.3389/fpsyt.2024.1347913/full) is pre-cutoff; publisher HTML methods and discussion were accessible; PMC HTML returned a browser check on direct verification. No source bytes or custody claimed. The methods vary pause, hesitation and intonation in synthetic German single-word recognition answers; the authors explicitly say that their fictional machine purpose was too vague to assess contextual appropriateness. This motivates a narrow design gap: does explicit uncertainty alter **which context-appropriate action is chosen**, beyond what a delay alone implies? The paper is neither proof of a gap across the literature nor evidence of an action effect. No discovery or screening records changed; DOI reconciliation and checks against frozen eligibility are follow-up only.

## Four-cell replay

A fictional parcel sorter suggests a chute. Instruction shown once: forward a confirmed suggestion; inspect a provisional one. For each of Cedar/Maple/Birch/Willow and each true state, generate four cells crossing explicit versus ambiguous speech with 250 ms versus 1,250 ms pre-speech silence. Speech is “Chute [name]. Status confirmed.” / “Chute [name]. Status provisional.” versus “Chute [name]. Status reported.” In the ambiguous cells both true states **must** use identical audio; this is a no-information control, not a cue to inspect. All sounds use the same offline TTS engine, voice and gain recipe. The source study's hesitation and pitch manipulations are not reproduced. Hold post-trigger response deadline constant at 5 seconds, but log onset/end times: a future timing effect can include lost decision time and is not pure interpretation of hesitation. Report RT since trigger and speech end separately. Keep silence and voice gain fixed across all conditions; archive engine version and distinct source WAV hashes; do not regenerate speech independently for the delay variants.

No voices, participants, data collection, or perceptual results in this tranche. For a mechanical bench replay on a machine with eSpeak NG, Python 3 and a WAV player (commands not executed here), use:

```sh
mkdir -p /tmp/mhac-listening && cd /tmp/mhac-listening
espeak-ng --version
for name in Cedar Maple Birch Willow; do
  for status in confirmed provisional reported; do
    espeak-ng -v en-us -s 150 -w "$name-$status.wav" "Chute $name. Status $status."
  done
done
sha256sum ./*.wav
python3 - <<'PY'
import itertools, wave
for name, status, delay in itertools.product(
    ("Cedar", "Maple", "Birch", "Willow"),
    ("confirmed", "provisional", "reported"), (250, 1250)
):
    stem = f"{name}-{status}"
    with wave.open(stem + ".wav", "rb") as src:
        assert src.getsampwidth() == 2 and src.getnchannels() == 1
        params = src.getparams()
        frames = src.readframes(src.getnframes())
        n = src.getframerate() * delay // 1000
        assert n + len(frames)//2 < 5 * src.getframerate()
    with wave.open(f"{stem}-{delay}.wav", "wb") as out:
        out.setparams(params)
        out.writeframes(b"\0\0" * n + frames)
    with wave.open(f"{stem}-{delay}.wav", "rb") as out:
        assert out.readframes(out.getnframes()) == b"\0\0" * n + frames
PY
```

Play the resulting WAVs with a local player, using the same file for both hidden states when status is reported. Review clip duration and clipping before any subsequent review; lexical wording is the intended manipulation, but different words also change envelope and duration. Physical timing (onset, deadline, delivery) needs validation in the future player, not merely the file check.

Primary outcome for a future separately approved study: **balanced policy accuracy** (mean of forward on confirmed and inspect on provisional; timeout counts as error), with the primary contrast explicit versus ambiguous within each timing level. Delay-only contrast is secondary; also report state-separated action rates so a shift toward inspecting is not mistaken for better state discrimination. Secondary check: chute-name accuracy to flag intelligibility differences. For any later approved test, use counterbalanced orders, avoid immediate repeat of a chute, and randomise hidden state independently of delay. Do not claim effect if only confidence or overall inspect rate changes. An always-inspect or always-forward simulated policy must return balanced accuracy 0.5 with all trials answered; a label oracle returns 1.0 in explicit cells, while a cue-only parser must not recover hidden state above 0.5 across the exact ambiguous pairs. These are fixture invariants, not listener predictions.

## Executed machine replay — 2026-12-16 UTC

The verified runner is [`spoken_state_fixture.py`](spoken_state_fixture.py), SHA-256 `fb77ef27ecfbb2e3dcd479feaccb42d5332ec443c446c7217acfe786c057e17c`. It expands the four cells per chute into explicit hidden-state trials and a deliberate ambiguous pair referring to the **same file**. With eSpeak NG already available on PATH:

```sh
python3 research/analysis/comparisons/spoken_state_fixture.py /tmp/mhac-fixture-a
python3 research/analysis/comparisons/spoken_state_fixture.py /tmp/mhac-fixture-b
cmp /tmp/mhac-fixture-a/manifest.json /tmp/mhac-fixture-b/manifest.json
python3 research/analysis/comparisons/spoken_state_fixture.py /tmp/mhac-fixture-a --verify
```

Actual run: Debian 13 amd64, eSpeak NG 1.52.0 (Debian `1.52.0+dfsg-5`, binary SHA-256 `55307f0c6ba2ab4e18d546708072f72fc63716dce2f5f1b3391ef1cc2360d7ee`). Debian release signature and package index verified, binary and data packages checked against the signed index and extracted into a disposable directory. No host installation. Rendered 12 sources, 24 distinct 22,050 Hz mono 16-bit PCM stimuli and 32 logical trials. Two fresh renders matched byte-for-byte at manifest SHA-256 `8e21df04e215002e4d6689ff6589560653bf1ff854f5e09310c46ba0658ea95c`; this exact manifest also contains the engine-reported voice-data path, so compare PCM hashes for replays in different directory layouts. One changed PCM byte was rejected by bundle verification.

- Stimuli ran 2.974–4.079 s and had zero clipped samples; sample offsets were 249.977 and 1,249.977 ms, exactly 1,000 ms apart. Both delays use identical source PCM for each phrase.
- Source-segment RMS was −23.685 to −21.804 dBFS; this is a level measurement, not perceptual loudness matching. No audible playback, listener or hardware timing was tested.
- At both delays: explicit cue oracle 1.0, either constant action 0.5, ambiguous PCM lookup ceiling 0.5, and all timeouts 0.0. For example, both hidden states for Cedar/reported/250 share PCM SHA-256 `df06efc7408fbb18d01253ba7a18cf0b47ff223a674bcfd38d168b6a9a01126d`. These are contract checks, not listener results.
- Keep the primary task and comparator unchanged. Before a listening claim, test actual player onset and input latency, loudness, and a separate lost/ambiguous-referent control with explicit abstention semantics. Keep scorer metadata out of any future player exposed to listeners.

Access refresh for #6: no original full text recovered for Edworthy 2014 from the [institutional record](https://researchportal.plymouth.ac.uk/en/publications/learning-three-sets-of-alarms-for-the-same-medical-functions-a-pe/), or for Romeo 2023 from the [Chalmers publication record](https://research.chalmers.se/en/publication/539223). The author-linked [Zenodo supplement](https://zenodo.org/records/8042317) lists an utterance-script PDF, not the full manuscript; its public download returned HTTP 403. No file read, new claim about sample overlap, or eligibility change. Current main ledger blob remains `89b9c58761ad20ce67daad1119114118a2bd503d`.

## Virtual playback clock and supplemental controls — 2026-12-16 UTC

After rendering, run `python3 research/analysis/comparisons/spoken_state_clock.py /tmp/mhac-fixture-a > replay.json`. The companion pins the fixture generator and verifies existing WAV bytes before emitting replay events. It uses exact PCM frame times, not voice-activity detection or sound-card timestamps. Both trigger-relative and source-end-relative RT are logged; an input before source end is tagged early (not silently dropped), exactly 5,000 ms is accepted with response before the deadline at the tie, and 5,000.001 ms is late. Silence or missing transport does not create a source-relative RT. The scripted action is an event-clock control, not a scored listener policy.

The 32 existing primary trial records and all original PCM are unchanged. Four separate controls replay the same visible evidence for two ambiguous referents (inspect in both), and compare deliberate abstention on wholly missing audio with no response. `replay.json` contains scorer labels and must not be shown to listeners.

Executed using the signed Debian eSpeak NG 1.52.0 package (binary SHA-256 as above): baseline 32/32 preserved, six response-boundary classifications and four supplemental controls passed; two replay outputs were byte-identical (`a1a4a742c265797337b666eeb4c853dfe3f67de332f665cd9608cd6c45f36aef`, fixture manifest `82f0cbac79c5179a802f2056a94dfb61c7830cdf52621044884fd75b5e75bf35` for this extraction path). A one-byte PCM edit stopped the runner before any replay was emitted. No actual playback, observed input latency, retention measure or human outcomes. Before any listener trial, verify real output/input timing and perceptual level matching and define a separate retention probe.

## Private reviewer join — synthetic verification, 17 Dec 2026 UTC

`spoken_state_reviewer_join.py` rejoins a verified 32-position operator packet and its neutral response receipt to the separate private key. It independently regenerates the expected packet/key, checks ordered WAV bytes, regenerates the exact receipt from the original capture, and requires the separately retained receipt SHA-256. A digest copied from the received file at review time does not establish custody, and even an independently retained digest does not authenticate playback or who made the capture.

```sh
python3 -B research/analysis/comparisons/spoken_state_reviewer_join_test.py
# Reviewer-only scratch directory; keep the key and output out of the operator packet.
umask 077
python3 -B research/analysis/comparisons/spoken_state_reviewer_join.py \
  BUNDLE PRIVATE_SEED OPERATOR_DIR PRIVATE_KEY RAW_CAPTURE NEUTRAL_RECEIPT \
  TRUSTED_RECEIPT_SHA256 > private-review.json
```

The output retains exact trigger time and observed capture extent. It distinguishes no event, invalid input and explicit abstention, and labels delivery unknown throughout. Nominal source-relative times use padded PCM frame boundaries, not physical playback timestamps. The original inclusive 5,000 ms trigger verdict is unchanged. The separate +2,000 ms padded-end diagnostic cannot promote a late event into a timely primary result; the fixture tests this case one microsecond past the primary deadline. Do not infer a late response was impossible merely because observation ended, or infer lost audio from absence of input.

Root replayed the real pinned packet/capture/clock tools with synthetic PCM only. The 32-row test passed eight boundary/control rows and refused all ten adverse mutations, including substituted event payloads with a newly generated receipt but the original custody digest. A separate 32-row fixture at 22,050 Hz reproduced exact fractional frame offsets and byte-identical joined output on two runs. No keys, captures, WAVs or private scorer output are published. No listener outcomes, actual transport, eligibility or corpus changes; a real playback/input-clock witness remains required before any human-use claim.

## Synthetic playback/capture clock witness — 17 Dec 2026 UTC

Run `node --test research/analysis/comparisons/spoken_state_playback_capture_witness.cjs`. This fixture is separate from the private reviewer join and does not modify the primary scorer, fixture PCM, deadline or 32 trial positions. It treats scheduled onset and a mock software-output marker as different observations. Paired anchors must bound the trigger/deadline and observations and agree on their fixture clocks and constant offset. At the exact trigger-relative five-second boundary the synthetic response is timely despite a 17 μs software-marker lag; one tick later is late, but a one-tick disagreement between the anchors refuses classification of the same boundary input instead of labelling it late. No extrapolation, planned-onset fallback or duplicate-marker acceptance.

All fifteen assertions ran in V8 via a compact test/assert shim, not the Node CLI. Two synthetic anchors are not real clock calibration, even when they agree. Real use still needs an independently validated clock/session binding and qualified output and input timing evidence, including in-span drift bounds and a way to observe physical delivery. Every fixture outcome leaves delivery unknown. No audio was played, no listener or transport was tested, and no evidence was admitted into the corpus.
