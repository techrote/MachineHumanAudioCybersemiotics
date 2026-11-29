# VST-INDEPENDENT-HOSTS-001 — initial reconciliation

Observed on 29 November 2026. This is an engineering admission and coordination
record, not catalogue promotion, a release, or listening acceptance.

## Authority and ownership

The owner mission and [issue #831](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/831)
authorize a separate experimental host-integration programme. They explicitly
override the repository's older research-only scope for these owned paths and
the default runbook's merge endpoint: this candidate remains **Draft/HOLD**.
Research records, DSP implementations, class IDs, parameter identities, frozen
predecessors and acceptance criteria are outside the change scope.

The implementation branch is `mhac-vst-independent-hosts-001`, based on accepted
main `495a98ca12bae467a507031f04931aa4254b1866`, tree
`abdfdf7cd7dd386c96a753df074f76165f85b35a`. Coordination is recorded on
[#607](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/607#issuecomment-7257428371)
and [#831](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/831#issuecomment-7257428571).
The existing mergedown lane retains package admission and promotion authority.

Three concurrent AI specialist workstreams implement Element, Bespoke, and
common orchestration. The principal agent integrates, audits package bytes,
cross-reviews the adapters and records final evidence. Their separate software
reviews do not constitute independent human review or physical audition.

## Input distributions

| Candidate | Exact source | Observed disposition |
|---|---|---|
| [Frozen catalogue #819](https://github.com/techrote/MachineHumanAudioCybersemiotics/pull/819) | `df0175aa80487423d3dc9048e98b5de3c2bb1ad5` | Successful Windows producer; usable only as an infrastructure witness with promotion HOLD retained. |
| [TTS package closure #828](https://github.com/techrote/MachineHumanAudioCybersemiotics/pull/828) | `74718c4b98e134cb2acdba63c6858bb2729d8f0e` | Packaging correction lineage remains Draft/HOLD. |
| [TTS identity successor #830](https://github.com/techrote/MachineHumanAudioCybersemiotics/pull/830) | `c277a78e212133f275b8f663bd574791b6df3f95` | [Campaign 46266968482](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46266968482) failed. Excluded from eligible host qualification. |

The initial input is the actual [Windows artifact 15268920483](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46157580690/artifacts/15268920483)
from successful [producer run 46157580690](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46157580690).

| Identity | Value |
|---|---|
| Producer source tree | `0bcde274891e2f7c4b2e28ee795376e418866d96` |
| Artifact name | `MHAC-VST3-Windows-x64` |
| Outer artifact ZIP size | 17,069,712 bytes |
| Outer artifact ZIP SHA-256 | `8c09f5de1dbafd403c95c88b253164202f023e4f45f909f6b5a85399068809ad` |
| Inner distribution ZIP | `MHAC-VST3-Windows-x64.zip` |
| Inner distribution ZIP SHA-256 | `d7861c8f4aefa01ab24158fcbb3ebcf54925688278919091f749cbd5495cb2d5` |

The principal agent downloaded this exact artifact and independently checked ZIP
CRC, path safety, case uniqueness, all 402 declared payload hashes, all 16 module
binary hashes, and all 32 processor/controller CID literals against the frozen
catalogue. This byte audit did not execute a plugin. The ordinary SDK-generated
`moduleinfo.json` files contain trailing commas; a strict JSON decoder rejects
them. The new package reader must accept that narrowly defined SDK syntax while
keeping canonical requests and result reports strict JSON.

No eligible Linux package was identified during admission. A Windows payload
cannot satisfy Linux qualification, and plugins are never rebuilt inside these
host tests. Linux host builds and infrastructure tests may proceed independently;
Linux module qualification remains BLOCKED until an eligible Linux distribution
is explicitly pinned. LOGOS and ARTICULUM remain pending their existing delivery
mission rather than being silently drawn from a rejected predecessor.

## Preserved initial adverse evidence

- System package indexes were initially absent. A non-root, workspace-local
  package index and download-only dependency setup succeeded without changing
  system packages.
- The shared workspace reached its capacity during dependency extraction. Only
  this mission's reproducible dependencies and owned upstream clones were moved
  to separate temporary storage. No other mission's files were removed.
- Both JUCE bootstrap builds initially launched excessive compiler processes and
  received `cc1plus` termination. Nested build parallelism must be bounded with
  `CMAKE_BUILD_PARALLEL_LEVEL`, including CMake configure-time tool builds.
- Element's JUCE bootstrap requires `fontconfig` as well as FreeType; missing
  `fontconfig.pc` prevented the complete combined include flags from being found.

These environment observations are separate from source-level adapter defects.
Final qualification evidence must report each platform and host independently.

## Completion boundary

M0 requires actual MHAC instantiation in all four platform/host combinations.
M1 requires processing, native state restoration, graphs and editor witnesses.
M2 requires demonstrated artifact-driven campaigns and reproducibility.
M3 requires eligible catalogue coverage and independent review before gate
adoption. An implemented script, a successful build, or a scan alone cannot close
any of these broader milestones. Final campaign records supersede this initial
reconciliation only for observations they actually establish.
