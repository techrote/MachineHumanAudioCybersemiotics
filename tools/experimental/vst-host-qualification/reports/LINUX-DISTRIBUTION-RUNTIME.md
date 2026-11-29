# Linux distribution runtime for the Foundry 003 candidate

## Admission and scope

The separate, read-only distribution intake [run 46296768376](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46296768376) authenticated the exact Windows and Linux distributions from [source b0ad3689c256aea4c210af00354d8dcb99e5263d](https://github.com/techrote/MachineHumanAudioCybersemiotics/tree/b0ad3689c256aea4c210af00354d8dcb99e5263d). The intake verified both nested archives, complete 95-file Windows and 91-file Linux payload manifests, processor/controller identities and copied UI-source identity. It parsed PE/ELF metadata without loading either module. Its [derived intake receipt](evidence/distribution-intake-001/package-intake-review.json) records the source, archive hashes, complete selected module payload maps and direct dependencies.

POLYPHONEME is admitted only as an additional, explicitly declared infrastructure witness under the producer's existing Draft/HOLD. This does not promote its package, change catalogue eligibility, grant human listening acceptance, or change the historical Linux BLOCKED results from campaigns 1–8. Those campaigns did not consume this candidate.

## Ubuntu 24.04 runtime packages

The inspected `MHACPolyphoneme.vst3/Contents/x86_64-linux/MHACPolyphoneme.so` has direct ELF imports for XCB utility, cursor and keyboard libraries, XKB, and Pango/Cairo. The [successful producer workflow at the same source](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/.github/workflows/mhac-vst-tts-foundry-003-vst3.yml) installs the corresponding VSTGUI development dependencies. The independent hosts consume the distributed module and need their runtime libraries.

The qualification workflow adds these runtime packages before computing its host/toolchain fingerprint:

| Runtime package | Inspected requirement supplied |
| --- | --- |
| [libxcb-util1](https://packages.ubuntu.com/noble/amd64/libxcb-util1/filelist) | `libxcb-util.so.1` |
| [libxcb-cursor0](https://packages.ubuntu.com/noble/libxcb-cursor0) | `libxcb-cursor.so.0` |
| [libxcb-xkb1](https://packages.ubuntu.com/noble/amd64/libxcb-xkb1/filelist) | `libxcb-xkb.so.1` |
| [libxkbcommon-x11-0](https://packages.ubuntu.com/noble/libxkbcommon-x11-0) | `libxkbcommon-x11.so.0` and its package dependency `libxkbcommon.so.0` |
| [libpangocairo-1.0-0](https://packages.ubuntu.com/noble/libpangocairo-1.0-0) | `libpangocairo-1.0.so.0`, with package dependencies for Pango, PangoFT2, Cairo, GLib and Fontconfig |

For an owner following the existing Linux host-build instructions on a fresh Ubuntu 24.04 system, install the complete direct-runtime package families rather than assuming the hosted runner's preinstalled libraries:

```sh
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  libxcb1 libxcb-util1 libxcb-cursor0 libxcb-xkb1 \
  libxkbcommon0 libxkbcommon-x11-0 libglib2.0-0t64 libcairo2 \
  libpangocairo-1.0-0 libpangoft2-1.0-0 libpango-1.0-0 libfontconfig1 \
  libexpat1 libstdc++6 libgcc-s1 libc6
```

The GLib package also supplies GObject; libc6 supplies libm. Apt resolves the declared transitive package dependencies. This supplements the existing compiler, JUCE, audio, graphics and Xvfb dependencies. The CI change is the narrow five-package addition above because the other direct-runtime families are already present in its authenticated campaign 8 package inventory. The workflow records the actual installed package/version listing and its digest in the host fingerprint. Distribution package repositories remain an external input; this addition does not claim a frozen Ubuntu package snapshot.

The full inspected direct ELF dependency list is:

```text
libxcb.so.1
libxcb-util.so.1
libxcb-cursor.so.0
libxcb-xkb.so.1
libxkbcommon.so.0
libxkbcommon-x11.so.0
libglib-2.0.so.0
libcairo.so.2
libpangocairo-1.0.so.0
libpangoft2-1.0.so.0
libpango-1.0.so.0
libfontconfig.so.1
libgobject-2.0.so.0
libexpat.so.1
libstdc++.so.6
libm.so.6
libgcc_s.so.1
libc.so.6
```

The inspected binary declares no RPATH or RUNPATH. Static direct-import inspection does not prove transitive resolution, successful dynamic loading or graphical behavior. The forthcoming actual Element and Bespoke processes remain the authority for those outcomes; all launch, discovery, audio, state and editor failures remain separate evidence.

## Native hosting boundary

The additive POLYPHONEME cases use the authentic extracted distribution, its default score, MIDI notes, a declared parameter change and one explicit silent processing block before native save. Fresh-process restore must observe the saved parameters before any callback; ordinary processing and audio comparison then run independently. They do not import authored presets or modify score text.

An actual custom-editor wrapper attempt is optional. Both adapters report the private JUCE native-view attachment result as unobserved/BLOCKED; visible wrapper creation is not evidence that the plugin's native editor attached successfully. Generic-editor controls and historical frozen-plugin evidence retain their own scope.

Use the common owner entry points with the reviewed campaign request and the exact infrastructure SHA. Do not copy the producer's development checkout into the host search path, replace the extracted module, or reinterpret data-only package intake as hosting qualification.
