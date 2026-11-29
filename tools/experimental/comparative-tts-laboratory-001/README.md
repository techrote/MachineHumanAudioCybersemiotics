# MHAC — COMPARATIVE-TTS-LABORATORY-001

**Draft/HOLD.** Separate experimental lane: no production engine, frozen E/G, empirical registry, mainline catalogue or scientific claim changes; no merge, physical flash, external human study or external audio uploads. Original media not redistributed. Root redistribution rights not established. Retrieve source archives in the owner environment.

## Offline run

Python 3.11–3.13 and NumPy 2.3.5; tested locally on Linux Python 3.13.5. Use a trusted compatible NumPy wheel for offline installation. Download the seven exact artifact IDs in catalogue.json from their pinned run URLs (https://github.com/techrote/<repo>/actions/runs/<run>); save as github-actions-artifact-<id>.zip. Verify with the importer. No embedded binaries are executed by the importer.

    python -m pip install -r requirements.txt
    python -m unittest -v
    python lab.py /path/to/archives output --audition

Output directory must not exist. Omit --audition for metrics only. Open output/named.html for named searchable specimens, gain-only matched/raw variants, metrics and RMS trajectories. Open output/audition.html for shuffled blind exploratory trials, local JSON export; keep answer-key.json separate. No autoplay; start at low system volume. Comparisons are paired only within comparable native lanes, attenuate only, no level boost. CYD derived windows are fixed two-second selections, not complete utterances.

Optional explicit owner-invoked Linux host binary replay (not source rebuild or target execution; no device access):

    python replay_esp.py /path/to/github-actions-artifact-15310697923.zip replay --execute-verified-host-binary

No Windows execution of this laboratory yet. No automatic transcription, validated formant/voicing oracle or formal listener result.

## Prepared listening protocol

Separate conventional English, abstract/musical, fixed-window/truncated and robustness lanes. Compare identical content only for intelligibility-oriented tasks. Randomize and balance trial order, hide engine labels, keep answer key separate. Record transcription where applicable, confidence, comprehensibility, vocal character, expressivity and musical usefulness (1–5 with anchors 1 absent/unusable, 3 mixed, 5 clear/strong), raw/matched condition, playback/replay count, context and adverse observations. Allow abstention. Owner informal audition is descriptive, not population evidence. Existing human governance remains mandatory.

## Original expressive scores (unrendered)

Circuit Antiphon: alternate LOGOS/MICROVOX "The signal is ready" with PHONOGRID rhythmic fixed windows, GLOSSOLALIA invented syllables and pitched vowel sequences. Blind neutral vs exaggerated variants; unimplemented routes NOT RUN.

Archive of Ambiguous States: SEMANTIC HERALD fictional waiting/ready/failed cues, CHIMERAVOX stable/morphing timbral response, ARTICULUM tract gestures as competing interpretations. Include swapped, ambiguous and null state cues. Report errors rather than infer semantic identification.

See REPORT.md and the versioned corpus. Do not promote on test counts alone.
