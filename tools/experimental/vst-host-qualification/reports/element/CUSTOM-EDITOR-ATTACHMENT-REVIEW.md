# Element custom-editor attachment review

## Finding and narrow correction

The pinned JUCE8.0.13 source, commit `7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2`, keeps native VST3 attachment success inside `VST3PluginWindow::attachedCalled`. [attachPluginWindow](https://github.com/juce-framework/JUCE/blob/7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2/modules/juce_audio_processors/format_types/juce_VST3PluginFormat.cpp) calls `IPlugView::attached`, warns on failure, and marks the private flag only for `kResultOk`. The wrapper can remain visible after a failed native attachment. Its `AudioProcessorEditor::isShowing()` is therefore not an independent attachment-success witness.

The previous Element qualification code attempted a real custom editor but reported custom lifecycle PASS from wrapper visibility alone. The prior frozen Golden Receipt/Freeze Socket instances have no custom editor, so their actual generic-editor/control witnesses do not rely on this inference. The newly proposed POLYPHONEME instance does expose a VSTGUI editor, which makes the gap material before running it.

Candidate adapter blob `9c6db50538467cba98e6966226bc625db697161a` replaces `adapters/element/main.cpp` blob `519143d8e30f3a35c4194637110e54e58df519cf` from implementation `bcb255c7ae1ad5a862f35d6ed60459a70fd80ed8`. It makes only the following changes inside `editorSmoke`:

- Captures the actual wrapper visibility boolean, retaining the existing required visibility assertion.
- When the plugin advertises a custom editor, records `editor.custom_editor_advertised`, kind `advertised_custom_editor_wrapper`, `editor.wrapper_showing` and an explicit `editor.native_attachment.status = BLOCKED` with the private-return observation limit.
- Preserves creation/show/focus/repaint/snapshot/close through Element's real node editor factory, while describing the observation as an advertised custom-editor wrapper lifecycle attempt. The factory rechecks `hasEditor()`; its returned wrapper is not assumed to prove a native custom view.
- Sets `checks.editor` and `checks.custom_plugin_editor` to BLOCKED for the custom path. Plugin-owned control interaction remains BLOCKED without a recipe.
- Leaves the generic editor's PASS checks, exact slider mutation/restoration logic and existing report structure unchanged.

No plugin, JUCE, Element engine, scanner, MIDI/audio processing, parameter, native session or state-setup behavior is changed. No private JUCE hook is introduced. The snapshot remains an actual JUCE component snapshot with its pre-existing native-child-pixel limitation; it cannot establish native editor contents.

## Common contract and qualification effect

The existing common validator requires PASS only for the case's explicitly required checks. The six functional checks remain required: discovery, identity, processing, parameters, state and topology. A case with optional editor lifecycle retains the actual editor BLOCKED result in each phase and in its optional-check summary. Its functional case may pass if those six checks, state/audio comparison and all deliberate negatives pass; that never promotes the editor witness or the already-blocked M1 milestone.

A future case declaring editor mandatory will correctly fail the required-check gate until native attachment is independently observed. The four original fixtures, their stopped failures, active-state setup and audio tolerances are unchanged.

## Validation status

The change was constructed as an exact anchored source edit and independently reviewed against the pinned JUCE implementation, pinned Element `src/ui/nodeeditorfactory.cpp` and current `orchestration/run.py` validator. Root and the Bespoke specialist independently reviewed the initial correction without a concrete blocker; root's final wording check prompted the explicit advertised-editor scope. The generic report structure is unchanged because new evidence fields exist only inside `if (custom)`.

The local executor remains unavailable. No new compile, native editor execution or platform PASS is claimed for this candidate. Root/Bespoke cross-review and the next genuine host campaign are the validation authority. The current campaign8 artifacts continue to refer to the prior immutable adapter; this correction belongs to the proposed successor campaign.
