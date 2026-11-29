# Element native projects

The following files were written by Element's real `Session::writeToFile` in
Windows campaign 006, not synthesized by an external XML/template generator.
Both active-state cases passed fresh-process restoration, exact primary audio
comparison and all four declared negative controls. Their original paths, bytes
and hashes are preserved in [COLLECTION.json](COLLECTION.json).

| Project | Actual graph | Evidence disposition |
|---|---|---|
| [Golden Receipt](golden-receipt-active-state.els) | Native MIDI input → Golden Receipt → stereo audio output. | Declared active-state instrumented case PASS; stock application and owner audition remain BLOCKED. |
| [Freeze Socket](freeze-socket-active-state.els) | Stereo audio input → Freeze Socket → stereo audio output, with native MIDI routing. | Declared active-state instrumented case PASS; stock application and owner audition remain BLOCKED. |

[Reports, setup/primary WAVs, negative controls and editor screenshots](../../reports/evidence/campaign-006/element-windows/campaign/)
show exactly what ran. Both fresh-process primary renders matched sample for
sample. Both original stopped-save cases still failed in the same campaign;
their earlier native files remain in campaign-004 evidence. The principal review explains the
[stopped-state failure](../../reports/PRINCIPAL-REVIEW.md#actual-element-windows-processing-and-stopped-state-failure).
The original stopped-save files remain adverse witnesses, not accepted
state-faithful presets. The active-state result does not supersede that failure.

For a local copy, use the common runner with the reviewed manifest and authentic
artifact. The runner constructs the native graph without manual patching and
writes `audition.els` in the case output directory. Separately named
`golden-receipt-windows-48k-256-active-state` and
`freeze-socket-windows-48k-256-active-state` cases declare one measured silent
setup block; their actual campaign result determines whether that narrower
state scenario passed. They do not replace the stopped-state cases.

Open the locally generated project using a separately built matching stock
Element application, select the owner's audio/MIDI devices and explore a copy.
The optional adapter builder `--build-stock-app` produces a separate unmodified
application build; its build/open/play witness must be recorded independently.
The console qualification target does not itself provide the full workbench UI.
No stock-application opening or human listening acceptance is inferred here.
