# LOGOS + ARTICULUM — Draft/HOLD distribution and owner audition

This is a two-instrument corrective candidate, not a release, catalogue
promotion or listening qualification. Preserve the complete original ZIP,
external SHA-256 receipt and the original Specimens/ and ModuleSpecimens/.
The frozen #826 archive is separate; do not overwrite it.

## Verify and extract

Compare the external package SHA-256 (not the enclosing Actions artifact
digest) before extraction. Unzip the inner MHAC-VST-TTS-FOUNDRY-002.zip into
a new directory, preferably one whose path is short but may contain spaces.
Keep each entire .vst3 directory intact. PAYLOAD-MANIFEST.json hashes every
other file; it does not hash itself. The external manifest SHA-256 and
inner ZIP SHA-256 receipts in the Actions archive are the non-circular
verification anchors. Provenance/source.json includes literal source SHA,
tree, SDK root and recursive pins, component identity and resource digests.
Provenance/Validation contains built and first extracted replay receipts;
the final extracted replay and clean Linux dependency replay are separate
outer qualification receipts, not self-referential claims inside the ZIP.

Windows PowerShell:
```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\MHAC-VST-TTS-FOUNDRY-002.zip'
```

Linux:
```sh
sha256sum MHAC-VST-TTS-FOUNDRY-002.zip
```

## Runtime prerequisites

Windows x64: Windows 10/11 with a 64-bit VST3 host and supported Microsoft
Visual C++ 2015–2022 x64 redistributable if the system does not already
have the required MSVC runtime. No DAW is required for the audition utility.

Linux x86-64: use a compatible glibc/libstdc++ distribution (the hosted
runner's Ubuntu release is the tested baseline; older distributions are
not implied compatible). The SDK-linked VSTGUI modules require X11/XCB,
font and GTK-related shared libraries even for offline direct hosting.
In particular, libxcb-cursor.so.0 is provided by libxcb-cursor0 on Ubuntu.
The clean-runtime gate uses the same list as below on the runner's Ubuntu
release; package names can differ on other distributions.

```sh
sudo apt-get update
sudo apt-get install -y libstdc++6 libgcc-s1 libx11-6 libx11-xcb1 libfreetype6 libwayland-client0 libxcb1 libxcb-util1 libxcb-cursor0 libxcb-keysyms1 libxcb-xkb1 libxkbcommon0 libxkbcommon-x11-0 libglib2.0-0t64 libcairo2 libpango-1.0-0 libpangocairo-1.0-0 libfontconfig1 libgtkmm-3.0-1t64
```

Check the package's ldd receipts and your own ldd output for unresolved
dependencies on both module binaries and the audition executable. Do not
copy arbitrary system shared libraries into the bundles. For graphical
DAW/editor use, an appropriate display/session is also required.

The SDK LICENSE.txt in each bundle is copied from the verified SDK
checkout; SDK-LOCK.txt is the repository's exact lock. The SDK licence
does not establish a new licence for MHAC source or scientific material.
No repository-level project licence was identified at the conventional
LICENSE, LICENSE.txt or LICENSE.md paths; no new licence is asserted.

## Audition commands

From the newly extracted package root (replace the example path with
your real extraction directory):

```powershell
Set-Location -LiteralPath 'C:\Downloads\MHAC audition package'
.\Utilities\mhac_tts_audition.exe '.\MHACLogos.vst3' logos 'the word grows a mouth' '.\logos.wav' 57 3
.\Utilities\mhac_tts_audition.exe '.\MHACArticulum.vst3' articulum 'the word grows a mouth' '.\articulum.wav' 57 3
```

```sh
cd '/path/to/MHAC audition package'
chmod +x Utilities/mhac_tts_audition
./Utilities/mhac_tts_audition ./MHACLogos.vst3 logos 'the word grows a mouth' ./logos.wav 57 3
./Utilities/mhac_tts_audition ./MHACArticulum.vst3 articulum 'the word grows a mouth' ./articulum.wav 57 3
```

The utility renders original-level audio. Start playback at low gain.
AuditionCopies/ contains separate fixed 0.5-gain (-6.02 dB) PCM16 copies
of near-full-scale witnesses. gain-only.json links each original and
copy by SHA-256; original files are unchanged. These copies are not
qualification witnesses and no DSP normalization policy has changed.

## DAW audition and owner acceptance

Copy both complete VST3 bundles to a user-configured scan directory.
Typical Windows system location: C:\Program Files\Common Files\VST3.
Typical Linux user location: ~/.vst3. Use a temporary directory or remove
older duplicate copies with the same class IDs from the scan path.
Rescan in a compatible x64 DAW, create one instrument track per plugin,
and use a MIDI note (e.g. A3) and each editor's Apply/Audition controls.
Begin with low monitor gain and no mastering limiter. Test overlapping
notes, release/tail, arbitrary phrase text, phoneme override, manual
tract manipulation, one-shot/loop, presets, and stopped-host edit/save/
reload without requiring a further audio block. See EDITOR-GUIDE.md
for editor details and LG01/LG02, AR01/AR02/AR03 state semantics.

Record DAW name/version, OS, plugin scan/load, audio interface and
buffer/rate, observed state restoration, faults and actual listening
observations. Hosted Steinberg validator, SDK host/editor and direct WAV
rendering are not a substitute for a real owner DAW audition.
The independent #826 Pedalboard scan failed; no independent local host
or listening PASS is implied. Retain that negative result and report
new results separately. No intelligibility, naturalness or physiological
claim is made by these package gates.
