# POLYPHONEME — authored canon and expressive shape

Refs #823 #868. Creative musical extension, not perceptual evidence. Frozen base 7e31618b1c99d984e7cdddae953b3dec196767b6.

In the existing command field use:

- `canon 255 120 4 0 1` — eight ascending sixteenth-note entries at 120 BPM.
- `canon 255 90 3 7 -1` — reverse entry order, eighth-note triplet grid.
- `shape 255 .35 .75 -.9 .9` — distribute gain and stereo position across selected lanes.
- `preset 8` then the first and third commands: a 19-EDO tidal phonetic canon. Play MIDI 60 on channels 1–8, or use the existing Audition command path. Try `preset 9` for 31-EDO.

Canon arguments are lane mask, authored BPM (20–400), ticks per beat (1–32), starting tick (0–12800), signed stride in ticks (±12800). A selected lane's delay in milliseconds is 60000*(start+rank*stride)/(BPM*grid). Reject the entire operation if any selected delay falls outside 0–60000 ms. This is an authored beat grid converted to the existing delay fields; not live host tempo following. Shape arguments are lane mask, start/end gains (0–1), start/end pans (−1 to 1); one selected lane takes the start values. Ascending selected lane indices determine rank. Unselected lanes and all phonetic/pitch/rate fields are preserved. Both commands use the existing transactional compilation, Apply/Audition and undo mechanism; ordinary PP01/FV01 state, no new parameters or IDs. Existing presets remain unchanged.

Exact helper blob ecc6201352babcc99d8e6178492ef3b305b7208c standalone GCC/Clang O0/O3 and GCC UBSan tests passed, 36144 valid combinations per configuration plus refusal probes; new actual engine native tests authored for sparse masks, refused edits, exact state/audio replay, five sample rates, delayed onset and release. Native/SDK qualification pending. No change to historical or temperament preset bank/replay requirements.
