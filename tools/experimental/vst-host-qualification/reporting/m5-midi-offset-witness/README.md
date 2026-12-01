# M5 native MIDI offset — source arithmetic witness (Draft/HOLD)

Refs #831 #832 #848. Preserve the exact #848 core matrix at 47dbfef9611b5d7bf5eaf4ad9ec05cec80e21458; no adapter, host lock, plugin, fixture, workflow, dependency or historical evidence changes.

## Finding

All eight actual platform/instrument manifests were read at the exact baseline and checked against their literal Git blob IDs. All schedule note-off for note 67 at frame 48000. The existing actual Bespoke trace recorded in [issue #831](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/831#issuecomment-7320937620) instead observes frame 47999, offset 127. This run does not redownload that archive.

Pinned qualification Render constructs note time with `gTime+(f-frame)*1000.0/rate` (adapter line 446). The pinned upstream VSTPlugin converts via `int sampleNumber = (note.time - gTime) * gSampleRateMs;` (source line 1648). NoteMessage time is double. SynthGlobals initializes rate/1000 and 1000/rate; ModularSynth advances gTime by gInvSampleRateMs * mIOBufferSize each callback (lines 2491–2492). For the declared 48 kHz / 256-frame case, the accumulated clock yields raw sample offset 127.99999999999818 at block start 47872. Integer truncation reproduces exactly the reported early event. The first five note coordinates reproduce without a shift. This is a source-supported causal mechanism for the Bespoke input offset, not proof that every waveform difference has that cause.

Element fixture dispatch uses the integer relative frame directly; its actual graphbuilder observer counts the input events before processBlock and completed callbacks afterward, not their ordered offsets/bytes. Therefore do not claim actual Element input timing from dispatch. Exact upstream graphbuilder seam is one non-bypassed call at line 349. A future opt-in bounded input witness must copy bytes/offsets before that call, preserve actual callback/frame counters, flag overflow, and retain separate setup and primary windows. No such change or native campaign is included here.

## Reproduce locally

```sh
node midi-offset-witness.cjs
g++ -std=c++17 -O0 -fno-fast-math -ffp-contract=off midi-offset-witness.cpp -o witness
./witness
g++ -std=c++17 -O2 -fno-fast-math -ffp-contract=off midi-offset-witness.cpp -o witness
./witness
```

The JavaScript model exhaustively samples 96000 frame coordinates in the accumulated M5 clock, then 152400 coordinates across five rates, seven block sizes and five fixed clock origins. These are arithmetic observations, not calls into either host. The candidate preserves the host's quantizer, nudging only an exact integer fixture coordinate whose binary64 reconstruction undershoots, by at most four representable timestamp increments, and refusing an unrepresentable input. All 248400 modeled coordinates recover their intended offsets; 68165 require one increment and no tested coordinate requires more. Nine invalid/unrepresentable controls refused. Independent compiled C++ arithmetic at two optimization settings reproduces all six historical frame predictions; no host app compiled or executed this run. The JSON receipt contains exact pins and outputs. The proposed fixture correction is not installed; it is not a recommendation to globally round arbitrary native event times.

## Next gate

Coordinate with the Element/Bespoke host owners and Mergedown. If accepted, use a separate diagnostic request (not historical qualification) on the same exact M5 distribution: capture actual Element input MIDI, and compare unchanged Bespoke baseline to a fixture-only representable-timestamp variant. Require complete ordered events and explicit overflow/count checks, both phases and raw audio comparisons. If both native inputs match and residual audio differences remain, investigate JUCE version/event translation with Foundry. Do not change plugin/dependency code, stopped-save or editor dispositions, tolerances, or original artifacts. Native host, stock-app, physical and release HOLDs unchanged. No automatic CI request in this branch.
