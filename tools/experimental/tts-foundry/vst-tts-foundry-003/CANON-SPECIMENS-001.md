# POLYPHONEME — canon performance bank

Refs #823 #870. Creative musical specimens, not perceptual evidence. Based on exact producer head 15b229181d914eaa5d13dbc9ee1cfca60309fca9. Separate from historical and temperament banks; no DSP, class or state-format changes.

| Preset file | Base | Editor grid | Lane shape | Musical progression |
|---|---|---|---|---|
| tidal-staircase.vstpreset | preset 8 (19 EDO) | canon 255 120 4 0 1 | shape 255 .30 .65 -.85 .85 | MIDI 60, 57, 62 |
| glass-reversal.vstpreset | preset 9 (31 EDO) | canon 255 90 3 7 -1 | shape 255 .65 .30 .85 -.85 | MIDI 55, 62, 58 |

The twelve-second stereo specimens use three four-second phrases, each with eight simultaneous MIDI channel note-ons, three seconds held, one second released. The authored grid staggers audible lane onset, maximum 875 ms or 1555.56 ms respectively. Note identities are distinct; lanes receive small velocity accents. Onset timing is authored, not DAW-following. To play in a host, load the named standard VST3 preset into POLYPHONEME, send notes on MIDI channels 1–8, and allow the delayed voices to enter; start at low monitoring gain.

The SDK probe exports the ordinary state, imports the actual standard preset, checks component bytes and controller gain, renders 48 kHz stereo using the actual module, checks finite/bounded nontrivial output and stopped-state equality, and verifies exact extracted-package replay. The two presets and WAVs live in ModuleSpecimens/CanonPresets and ModuleSpecimens/CanonRaw; unmodified historical and temperament gates remain mandatory.

Local header and existing canon helper were compiled with GCC/Clang O0/O3 and GCC UBSan, both recipes and 48-event schedules passed in each configuration. Header blob 30717c04c6df621c41b45ce3aea1bd73ec417316. New actual SDK/native suite pending; no new native render or subjective audition claimed before execution. AI-assisted engineering.
