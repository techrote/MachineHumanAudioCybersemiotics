# Bespoke native project framing — independent Element specialist review

## Scope and source

This read-only review supports the separate Bespoke campaign-009 artifact audit. It establishes a bounded parser for the exact three-module qualification patches; it does not claim that the native campaign passed, decode every host UI control, or establish stock-application or owner acceptance.

Host source is BespokeSynth/BespokeSynth e5195c38fdb2a7de5372a5e6d86fc63a0e433450, tree 507d53c3a9be38ac6eb246434f8a58feaa76b035. The reviewed qualification patch in infrastructure 1bb01ff70aad3fd08aaebcd3379be2529982da35 is Git blob bf1aeff83f09ec96630ff8ce981d5954e284b4a6.

| Pinned source | Git blob |
|---|---|
| Source/FileStream.cpp | b502cd771997aeb05f6e5eca53482326a8b5bcef |
| Source/ModularSynth.cpp | c084992c5b50076713b4c4f653d6b8344add6b8c |
| Source/ModularSynth.h | 156d4f754d0e30aa6eb026f649f580af6d7baaba |
| Source/ModuleContainer.cpp | 561d2bdc2ea7de4a55ed6f60ea9a3819d5e93a92 |
| Source/ModuleContainer.h | 55c75e44201d2342384e1398c0e0b4dc45aa30f2 |
| Source/VSTPlugin.cpp | 160326115af4c6704952dba252baac444391633d |
| Source/VSTPlugin.h | bc209c97ac0934a9dc57a543b657d09858451e12 |
| Source/IDrawableModule.h | bfae4f17621316814693032a68c29316392ae54b |
| Source/IDrawableModule.cpp | 37dc77d14cd4a589ed0965d333bc29058a0b3892 |
| Source/KeyboardDisplay.cpp | b12c59b23f32ec9554f9cdc1fff5a5b089b1dd84 |
| Source/KeyboardDisplay.h | 4e0d2b1afcd42dbfdd4c031d760112268f4b6930 |
| Source/OutputChannel.h | ab98557ec28d78fe9df3ff0c3e83b197724bd935 |
| Source/InputChannel.h | 7964e1b6742e0f79b2b4b59264b82dd12320aa58 |

## Exact framing

FileStreamOut uses an ordinary truncating JUCE FileOutputStream and flushes on destruction. There is no compression layer. Primitive fields use native sizeof writes; for the two qualified target architectures this means little-endian 4-byte int, 1-byte bool, 4-byte float and 8-byte double. Strings explicitly use a uint64 length followed by exactly that many bytes. This is a target-specific statement, not a portable-format guarantee for arbitrary architectures.

The complete native project consists of:

- A length-prefixed literal bskfile.
- Signed file revision 427 and signed screenshot byte count, followed by those screenshot bytes.
- A length-prefixed layout JSON string.
- Main ModuleContainer revision 427 and the count of saveable modules, expected three for the exact qualification patch.
- Each module's length-prefixed name, module-defined state, then exactly 13 raw bytes ryanchallinor, without a NUL.
- UI ModuleContainer revision 427 and expected count zero, followed by EOF.

The JSON layout sorts modules lexicographically by name. Binary ModuleContainer::SaveState iterates its original mModules order. An independent reader should compare the exact module-name set and observed order, without assuming that binary order must match the sorted layout array.

A separator-based reader is suitable only for this exact bounded fixture: require precisely the expected module envelopes and unambiguous separator inventory, reject embedded/extra separators, bind names to the saved layout, and retain opaque tail hashes. It must not be presented as a universal Bespoke deserializer.

## VST and host-control state boundaries

VSTPlugin's module revision is 5. Its prefix is the signed revision, canonical has-plugin bool, signed plugin-state size and state bytes, signed program-state size and bytes, then signed exposed-parameter count and signed indices. Every length/count needs a tight independent bound before slicing. The plugin-state bytes can be independently decoded through the pinned JUCE XML wrapper and actual component format.

The pinned JUCE source at 4f43011b96eb0636104cb3e433894cda98243626, modules/juce_audio_processors/format_types/juce_VST3PluginFormat.cpp blob be22c7daaab685ab8aeb8fdc587bcb26bf67c2f4, explicitly makes the current-program state empty for VST3 and its corresponding setter a no-op. The independent parser should therefore require program-state length exactly zero for these fixtures. It must not apply the generic AudioProcessor default, which serializes the full state. An unexpected nonzero section is preserved as a source/protocol discrepancy.

The subsequent native fields are two bools for embedded UI/user sizing and two floats for desired size, followed by IDrawableModule state and the length-prefixed last-loaded-preset path. Retaining the exact remaining bytes and hash is appropriate when the audit does not fully interpret host control semantics.

KeyboardDisplay has revision 3 and writes its own revision before calling IDrawableModule::SaveState, which writes revision 3 again and base revision 4. KeyboardDisplay then writes its octave configuration. OutputChannel and InputChannel do not override GetModuleSaveStateRev; their inherited revision is **-1**, not zero. Their base state begins with that signed -1 and base revision 4.

A meaningful application-level distinction is present in the unmodified VSTPlugin::ApplyPendingState. It first restores the component/program state, then applies saved mHasPendingValue native slider values. The synchronous native load follows the analogous order through IDrawableModule controls. Bespoke can therefore restore configured host parameters even if an embedded frozen plugin component snapshot still contains defaults. The audit should report component values and actual pre-callback host values separately; it must not assume Element's stopped-state outcome applies to Bespoke.

This behavior is native upstream restoration, not a qualification adapter secretly reapplying requested parameters. Actual archived fresh-process evidence remains necessary to establish that it occurred for a case.

## Screenshot qualification and limits

The narrow qualification helper calls SaveState, clears the wait-for-screenshot flag, and immediately invokes the native CompleteQueuedSaveState on the message thread. It does not clear an existing screenshot buffer.

The field starts as nullptr. The pinned code allocates screenshot pixels only in PostRender while a save is queued and waiting for a screenshot. The qualification profile disables autosave and starts in a fresh isolated process; its synchronous first save therefore supports an expected zero screenshot count. That expectation should not be generalized to stock application saves or later saves after a previous thumbnail. A reader must bound and preserve any observed screenshot field, and distinguish a source/protocol mismatch from malformed framing.

The component decoder, native layout, exact full project hash, save/restore phase-time hashes and actual runtime topology/parameter observations provide complementary evidence. Opaque UI/control tails and receipt-attested earlier filesystem bytes remain explicit limits. No saved project alone proves audio processing, fresh-process restoration or human listening acceptance.
