# PHONETIC COMPOSITION WORKSHOP — M3: performance and creative delivery

Draft/HOLD. Predecessor M2 bf9b3cf449a561f9dc7c261b1c1eec9008bf3765,
tree 354982c1b6140f8aa52475115ace3e471ad4c9b4. All six jobs passed:
native 46287923957, modules/extracted 46287924025, integrity 46287924017.
Windows artifact 15320858004, outer SHA256
30faa5edc3c0ddeb138f1eb9fb66ef0dae173a6006848c4a136ef200b856657d,
inner logged 431021077438222533146d1939826d17ba0da5710e7ffb3b36f06412f9b1dd3c.
Linux artifact 15320463857, outer
d1e04a55b1ea8f4b10dc5533efba592777443a7a9f1f04a840f4376a6ff61f40,
inner logged 152f125d3773c6de7a890a4d15f00088e7cfe9979a72cf78cabc86b240c815cb.
Metadata/log digests, not independent downloaded-byte audit.

## Selected lane performance

POLYPHONEME's Audition lane action previews only the selected lane with its
authored delay, pitch/character/rate and the same isolated internal note
identity domain. It does not alter FV01, PP01, generation or edit history.
Preview uses the existing bounded prepared-plan mailbox; no new audio-thread
allocation or compilation. A current-generation guard refuses stale requests.
Cancel stops the preview. When host transport is already playing, explicit
lane preview suppresses automatic score restart until the next stopped
transport block; later transport start may restart the full score as before.

MIDI ch1 lane requests the existing host-automatable channel-1 mapping through
the actual beginEdit/performEdit/endEdit path. Processor adoption depends on
the host sending the parameter change; the status says requested, not an
unverified adoption. Other MIDI channels retain modulo mapping. The actual
Windows probe selects delayed lane 8, verifies exact silence until its delay,
nonzero signal afterwards and unchanged authored state, then verifies route
request and delivery of host automation to processor. No new parameter IDs.

## Folded Light / Glass Door

Original 16-bar, 4/4, 120 BPM workshop composition. Source is
workshop-score.json; generated distribution WorkshopSession/ contains an
editable score.json, a standards-compliant format-1 MIDI with tempo track and
four named instrument tracks, frame-exact event CSVs and a portable Python
standard-library generator/validator. At 48 kHz each 480-PPQ tick represents
50 frames. The generator checks unique active MIDI keys, monophonic and
eight-voice capacities, note release and reconstructs actual emitted MIDI
events from bytes. No native Element/Bespoke session is claimed.

| Track | Performance instructions |
|---|---|
| LOGOS | Melodic folded-light motif. Conditional: start from qualified first-wave 03-Melodic-Recitation, compile fold the light with explicit F O L D TH AH L A I T, one-shot; shape phone pitch/stress. |
| ARTICULUM | Resonant vocal-tract motif. Conditional: start from first-wave 04-Tract-Song, plan a door of glass, loop with automatic trajectory, shape aspiration/closure and vowels. |
| POLYPHONEME | Load paper-canon.vstpreset; channel 1 lane 0, channels 2–8 lanes 1–7; authored delays and independent pitches, trigger eight notes at the scheduled entries. |
| SEMANTIC VOICES | Load glass-door.vstpreset; hold single trigger through contextual events; role styles and explicit acknowledgement/re-expression relationships. |

First-wave #826 previously passed its own module campaign, but the separate
#828 and #830 delivery correction campaigns still fail (46266844837,
46266968482). Their conditional tracks deliberately contain MIDI and patch
instructions only. No fabricated first-wave stems or claim of current
four-engine hosting. Preserve #826/#828/#830; reuse #832 application-host
adapters only when independently qualified.

## Owner reproduction

Install intact x64 bundles into the host's VST3 search path (see README).
Load each standard second-wave preset in its matching module. In a DAW,
import folded-light.mid at its embedded 120 BPM, route named tracks to
their instrument instances, and turn Tempo sync/Transport restart off for
the two second-wave tracks (the timing schedule already uses 120 BPM).
Use channel 1 mapping zero on POLYPHONEME. Render from time zero through
32 seconds; do not add normalization or latency compensation to the
reference stems. The actual module probe renders second-wave CSV schedules
at 48 kHz with sample-offset events. A DAW may differ in host behavior.
When first-wave packages are qualified, follow the conditional patch
instructions and add those tracks separately. To revise the score, edit
score.json and regenerate into a new directory:

python workshop_session.py --source score.json --out RevisedSession
python workshop_session.py --out RevisedSession --verify

## Raw evidence and visual guide

The SDK probe writes eight original stereo float32 48 kHz WAVs from actual
loaded VST3 modules in ModuleSpecimens/WorkshopRaw, using the eight genuine
standard presets, not native-engine surrogates or normalized mono PCM16.
WorkshopSession/Stems/ contains two time-aligned 32-second raw module stems.
The clean-extracted qualification re-renders and requires byte-identical WAVs
on each platform; this does not require cross-platform bit identity. Native
float originals and earlier PCM16 smoke copies remain separate and intact.
Package gates require all eight preset receipts and raw captures plus one
session stem per module. No human listening or perception claim.

The Windows SDK editor probe attempts actual attached-child HWND screenshots
using PrintWindow, then child GetDC BitBlt. Only nonblank captures with the
actual panel/timeline palette are admitted, otherwise an explicit unavailable
receipt is recorded. No synthetic screenshot or desktop capture. See
Documentation/Screenshots when present; interaction qualification is separate.
Linux remains headless editor construction.

## Remaining gates

No owner physical/DAW audition, independent combined delta review, attached
Linux editor, independent Element/Bespoke session, full async host lifecycle
stress, smooth voice stealing/interruption or absolute musical-position seek.
The restart-on-seek fallback remains explicit; no sample-phase reconstruction
claim. First-wave distribution remains separately blocked. M3 is an actual
candidate only after exact-head CI; all earlier evidence is frozen. No automatic
merge, catalogue promotion, issue closure or scientific claim.
