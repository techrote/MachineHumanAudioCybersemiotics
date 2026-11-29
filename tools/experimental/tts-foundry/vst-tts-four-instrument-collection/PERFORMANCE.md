# Folded Light / Glass Door — four-engine performance candidate

16 bars, 4/4, 120 BPM; 480 PPQ; 50 frames/tick at 48 kHz. Same original
M3 notes and tempo map; preserve M3's untouched original score and stems under
Upstream/second-wave/WorkshopSession. This derived score adds actual first-wave
authored phrases and retains the exact second-wave presets. No external composition.

| Track | Musical role | Actual authored choice |
|---|---|---|
| LOGOS | Melodic spoken motif, opening/refrain | "fold the light", F O L D TH AH L A I T, one-shot; five-phone cyclic pitch contour -280 to +280 cents; stress +35 and 170 ms at phones 2 and 8 |
| ARTICULUM | Sustained resonant countervoice | "a door of glass", automatic loop; seven-phone contour -315 to +315 cents, exact AR03 trajectory, aspiration .10, nasal .09 |
| POLYPHONEME | Eight delayed contrapuntal lanes | exact M3 paper-canon preset, channel-to-lane assignment, authored delay |
| SEMANTIC VOICES | Fictional contextual re-expression | exact M3 glass-door preset; editable event relationships and role styles |

Import folded-light.mid into a VST3 DAW at embedded 120 BPM. Each named
track goes to its matching VST3 bundle; load Presets/<track>.vstpreset.
For second wave, disable tempo sync/transport restart as in original M3.
Use the actual editor to change phones, tract geometry, lane timing or
event ledger; save new presets rather than overwriting the reference.
AuthoredState contains the exact actual component state bytes; the presets
are actual standard SDK containers. Event CSVs are the authoritative frame schedule.
The four tracks render independently in fresh processes. Original raw stereo
float32 stems have 1,536,000 frames; no normalization or limiter. Reference
mix uses fixed gains .20 LOGOS, .15 ARTICULUM, .25 POLYPHONEME and .20
SEMANTIC VOICES, total .80. A separate level-matched-audition.wav equalizes
full-session RMS to .015 per track before a common headroom trim if needed;
its per-platform linear gains and peak bound are in render-receipt.json.
It does not alter the raw stems or reference mix. Start monitoring at low gain. No DAW latency
compensation added; actual latency and tail appear in per-track SDK receipts.
This is not a human listening, graphical-editor or independent DAW qualification.

Direct replay (from collection root, Windows; use the actual matching names):
```powershell
.\Utilities\mhac_collection_render.exe '.\MHACLogos.vst3' logos '.\Composition\logos.csv' '.\Composition\Presets\logos.vstpreset' '.\logos-replay.wav' '.\logos-replay.bin' load
```
For Linux use ./Utilities/mhac_collection_render and slash-separated paths,
chmod +x if your extractor does not restore permissions. Follow original Linux
runtime prerequisite guide. Run separately for articulum, polyphoneme, and
semantic-voices with corresponding bundles, schedules and presets.
Compare raw hashes with Composition/render-receipt.json; final validation
and fresh extraction replay are external receipts.
