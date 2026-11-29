# Element Linux campaign 009: graphical-session failure and bounded correction

Disposition: **Draft/HOLD**. This record preserves an adverse native run and proposes an environment correction. It grants no plugin, editor, stock-application or physical-audition qualification.

## Actual run and preserved evidence

The native target is MHAC implementation **1bb01ff70aad3fd08aaebcd3379be2529982da35**, tree **a6e210aee713ad436eb1d22067fe7cbd0e6cfdc0**. Element Linux [job 141460596295](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46299303099/job/141460596295) built the pinned instrumented host and passed its deliberately missing-module startup diagnostic. Its authentic POLYPHONEME case then failed.

The original artifact is **15325568762**, 440,680 bytes, SHA-256 **9fb9cc62685b16382c73337de408909ad6f832aa0be598857456291bf0992aa2**. Read-only diagnostic [46301528822 / 141467297189](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46301528822/job/141467297189), at inspector **b4fa778b6de0e02550def5920fce17dfaa992b96**, authenticated that archive. Its 10 admission, 7 diagnostic-boundary and 9 Element-audit tests passed. Diagnostic success means that inspection ran; the native module case remains **FAIL**.

Case **polyphoneme-default-score-linux-48k-256-active-state** exited during save with code 1 after 0.16423478199999408 seconds, without a timeout or save/adapter.json. Restore and deliberate controls did not run. The 329-byte process log has SHA-256 **cab0dab2e3827be088f9a02d1e80bb228d826e0307ee5e1127e0fbc4fe7ac228** and Git blob **7f85f0772ac4d87d9c018bef7eac9d89ac1ff5a8**. It records an ALSA sequencer-device warning, then a fatal X11 BadAtom from X_ChangeProperty, atom 0x0, request serial 80/current serial 91. It does not identify the atom's name or provide a stack trace.

The authenticated archive contains these partial outputs beneath the case directory:

| Member | Bytes | SHA-256 |
|---|---:|---|
| audition.els | 2,785 | f06e80d313ef8a8663b079461c059601dedee4241b353b478ce2b36c0dc7e1f5 |
| save/session-inspect.xml | 20,275 | b49fbfa7c4532032af826622b2f9caf59de4de66151121e24ae5eda780dac6f8 |
| save/render.wav | 768,104 | a3600a14f681611274a8d90bdb3c43fc8f5f72bcedfccac058ea40f87a436a9e |
| save/state-setup/render.wav | 2,152 | 34c1595598f81d58a52c50a9b350f53930f899b9f1000bc0ee1406175ccc39a1 |

These file identities are not completed phase receipts. The independent auditor correctly refused the absent adapter report. Subsequent authenticated Windows9 inspection [46303170257 / 141472467310](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46303170257/job/141472467310) independently measured that platform's Poly save/restore WAV and found the same entire-file SHA-256 as the Linux partial primary specimen. The Windows file has 96,000 finite stereo frames at 48 kHz, RMS 0.0022505825929826167 and peak 0.016681190580129623. Matching authenticated hashes corroborate the partial Linux waveform bytes. They do not supply the missing Linux runtime identity/callback receipt, fresh-process restoration or successful editor/cleanup.

## Source-supported diagnosis

The exact Element adapter, Git blob **9c6db50538467cba98e6966226bc625db697161a**, saves the native session and inspection XML, renders/checks audio, and then calls editorSmoke. That function creates a real JUCE DocumentWindow around Element's node-editor factory result. This ordering is consistent with the observed files preceding graphical failure.

Pinned [JUCE XWindowSystem source](https://github.com/juce-framework/JUCE/blob/7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2/modules/juce_gui_basics/native/juce_XWindowSystem_linux.cpp), Git blob **98e5e3ca514ff2af3f5761ba2919348009c5daf0**, initializes WM_PROTOCOLS through an only-if-existing atom lookup. Window creation then uses that cached atom in XChangeProperty without a nonzero guard. A bare X server can therefore provide None where this path expects a window-manager protocol atom.

The exact reusable workflow, Git blob **540e3d75c7d12b93f46fb87dbc3d81272a516e4d**, invokes both graphical commands under bare xvfb-run. It installs and starts no window manager; specialist C independently confirmed that configuration. This is a source-supported cause candidate for the observed zero-atom error. The log alone cannot prove that WM_PROTOCOLS was the rejected atom. The next actual run must decide whether supplying the missing facility resolves the failure.

The correction supplies a real window manager. It does not add an X error handler, ignore native errors, manufacture atoms, skip the editor attempt, modify the distributed plugin, or change a historical fixture.

## Bounded graphical-session helper

The review candidate at orchestration/linux_graphical_session.py has Git blob **1126ca754f8059796adec00176597eca091d7b69**. Inside existing Xvfb it starts actual system Openbox with --sm-disable and --config-file. It does not invoke a session/autostart script or use --replace.

Before the unchanged wrapped command launches, the helper requires a live child whose /proc executable path and SHA-256 match the recorded Openbox; root _OPENBOX_PID equal to that child; a nonzero root _NET_SUPPORTING_WM_CHECK with the corresponding child self-reference and Openbox name; and existing nonzero WM_PROTOCOLS, WM_DELETE_WINDOW and WM_TAKE_FOCUS observed through xlsatoms. It repeats the full observation after the command. The report separates environment readiness from the wrapped return code and always denies qualification/promotion credit.

WM/probe processes get an explicit environment allowlist and private HOME/XDG/temp directories. Artifact tokens, session-bus addresses and injected loader settings are absent. The wrapped command retains its original environment, including the artifact-acquisition token. Native host children keep the orchestrator's existing strict isolation.

Existing bounded-process helpers enforce probe and command deadlines. Startup is at most 30 seconds, individual probes at most two seconds, and probe text reads are bounded. The wrapped command deadline is explicit and at most 7,200 seconds. Cleanup signals only the owned WM process group, waits five seconds, then uses a bounded kill if necessary. Existing bounded-command cleanup remains responsible for its command process group. Before launching any child, the wrapper enables and verifies Linux child-subreaper status. This closes a concrete containment gap: a native host can start its own session inside the campaign, outlive a terminated campaign process group, and otherwise lose the process that enforces its inner deadline.

After the wrapped command and manager finish, the wrapper reads only its own per-thread child inventories under /proc/self/task. It uses waitpid(WNOHANG) to prove current parentage before signalling a live child, reaps completed children, and repeats as descendants become orphaned. An unreaped waitable child cannot have its PID reused; a PID that is no longer waitable is recorded and never signalled. Cleanup has a ten-second deadline, records every observed child and remaining PID, and forces FAIL if containment cannot be completed. It does not scan or terminate unrelated system processes. Fresh evidence directories retain WM/probe/command logs, PID/executable/configuration identities, readiness observations and cleanup status.

Example wrapper; the campaign arguments remain those of the existing owner entry point:

~~~sh
xvfb-run -a -s '-screen 0 1440x900x24 +extension GLX' \
  python tools/experimental/vst-host-qualification/orchestration/linux_graphical_session.py \
  --output host-evidence/campaign-display --timeout 3600 -- \
  python tools/experimental/vst-host-qualification/orchestration/campaign.py <existing arguments>
~~~

Specialist C owns adding openbox and x11-utils before the provenance fingerprint and wrapping startup/campaign commands. This record does not claim the new helper has executed.

Supported facilities were checked against primary documentation/source:

- [Openbox command-line parser](https://sources.debian.org/src/openbox/3.6.1-12/openbox/openbox.c/) documents both options.
- [Openbox screen initialization](https://sources.debian.org/src/openbox/3.6.1-12/openbox/screen.c/) writes its process PID and root/child supporting-window properties.
- [EWMH supporting-window specification](https://xdg.pages.freedesktop.org/xdg-specs/wm/latest-single/) requires the child self-reference, allowing clients to distinguish live supporting-window identity from stale root metadata.
- [Ubuntu's shipped xlsatoms manual](https://manpages.ubuntu.com/manpages/noble/man1/xlsatoms.1.html) documents -name as an existing-atom lookup that reports absence.
- [X.Org xprop manual](https://xorg.freedesktop.org/releases/X11R7.5/doc/man/man1/xprop.1.html) documents root/window selection and named-property inspection.
- [Linux PR_SET_CHILD_SUBREAPER](https://man7.org/linux/man-pages/man2/PR_SET_CHILD_SUBREAPER.2const.html) documents orphan adoption by the nearest living subreaper. [PR_GET_CHILD_SUBREAPER](https://man7.org/linux/man-pages/man2/PR_GET_CHILD_SUBREAPER.2const.html) confirms the setting. Linux v6.8 include/uapi/linux/prctl.h, Git blob **370ed14b1ae0928ce23312ac8a882db89a78dfdc**, defines the exact SET=36 and GET=37 constants used.

## Fail-closed pre-editor checkpoint

Root approved a separate evidence correction justified by the fatal native exit: prospective Element main.cpp blob **57c6a91e93e2551d7d94e6c1b0a492dfe633e400** writes collected core fields before entering the editor. This checkpoint explicitly says FAIL and CORE_COMPLETE_EDITOR_PENDING, with an incomplete-phase error. Only normal completion of editor handling and graph cleanup removes that error and sets COMPLETE/PASS. A fatal exit therefore retains partial observations without granting case or editor success.

The same prospective main includes the separately authorized native-initial-MIDI mode. Element requires an explicit empty per-host expectation, keeps the actual zero-input-MIDI assertion, and derives its reported empty sequence from that observed zero count. It never echoes a requested sequence as a runtime observation. Original setup modes, fixtures, parameter observations and native callback ordering remain unchanged.

## Review limits and next evidence

Nine tests in orchestration/graphical_tests/test_linux_graphical_session.py, Git blob **b58a7f8c3d01d120bc642206e8f3aae21bbb417e**, cover exact readiness, stale/foreign identity, missing/zero/duplicate/aliased atoms, incorrect/ambiguous property types, credential/profile isolation, structured launch failure, kernel subreaper refusal and waitable-child ownership. The ninth platform boundary has different explicit coverage: on Linux it launches a real intermediate process and detached-session child, requires kernel adoption, then verifies SIGKILL and reaping; on Windows it asserts refusal before any helper child can launch and records that Linux native containment was not exercised. Neither branch is silently skipped. The mocked launch-error test separately mocks Linux kernel operations, so Windows cannot accidentally attempt libc.prctl.

Specialist C independently reviewed the final helper and all nine tests without a remaining source-level blocker. They remain source-reviewed at this checkpoint; actual CI must execute them. The three next native-workflow suites are 52 common tests, 11 software-GL provider tests and 9 graphical-session tests, with native platform coverage reported separately from method counts.

The full Linux case must still complete save, fresh-process restoration, audio comparison and deliberate controls. Custom-editor scope remains unchanged: a visible returned wrapper is a lifecycle attempt; native IPlugView attachment and authored-control interaction remain **BLOCKED** without direct witnesses. Stock-application qualification and physical owner audition are unperformed. Historical campaign9 remains immutable adverse evidence.
