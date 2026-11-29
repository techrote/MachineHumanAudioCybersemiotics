# Campaign 009 Element auditor — independent source review

## Candidate and disposition

The separate read-only auditor is approved for execution against the exact campaign-009 artifacts, subject to its actual nine-test suite and artifact results. This review is not an execution or hosting PASS.

| File | Reviewed Git blob |
|---|---|
| reporting/audit_element_campaign9.py | d56e4ef082d6cc837c485baa062c5aea46077c34 |
| reporting/campaign9_tests/test_element_campaign9_audit.py | 62d64d3e47d81adc46c2d7a500e96ac9ef79115a |
| Unchanged campaign-007/008 auditor | 83d0b3bcffcbf9da6b7d4c82e55803d3ac549be0 |

The new auditor binds infrastructure 1bb01ff70aad3fd08aaebcd3379be2529982da35 and sequence 9. It separately reports the original four Windows fixtures against the frozen campaign-006 evidence, plus one exact POLYPHONEME default-score case on Windows and Linux. It does not change the old auditor, original manifests, native adapters, plugin binaries or prior acceptance criteria. New Element source/README byte hashes are explicitly bound for the platform's real Git line-ending rules; the old adapter hash is not reused.

The orchestration specialist reviewed the Python API, actual acquisition/result schemas, embedded fixture identity, counter types, adverse-result handling and tests. The Bespoke specialist independently reviewed the state codec and editor scope against primary plugin source, then reviewed the final provenance correction. The principal agent independently reviewed the complete logic and final correction. No remaining concrete source blocker was identified. The interactive executor remained unavailable, so no local Python test execution is claimed.

## Source-default state evidence

All plugin source refers to b0ad3689c256aea4c210af00354d8dcb99e5263d, tree c36672b5024257dcb2af4ca4f68f929243bfed0e.

| Source | Git blob | Independently checked layout |
|---|---|---|
| vst-tts-foundry-003/plugin_state.hpp | 7bf8545682a2aa49f7b6fa24aa775dc6b3a7124b | FV01 magic, payload length and four little-endian IEEE binary64 normalized parameters |
| vst-tts-foundry-003/project_wire.hpp | e49fc389764425456846cf2673878345b425081e | PP01 generation/count and eight lanes, each with 852 phrase bytes plus 49 patch/delay bytes |
| vst-tts-foundry-003/authoring.hpp | d83a5b4a1b555dd72ba4f603fbf851c2bb5732c4 | Default generation 1, eight literal phrases, lane patches and delays |
| Inherited phrase_authoring.hpp | 4f43e3f0e8255109765a115d052c5f7e50b1d67d | PH02 version 2, 20-byte header, 256-byte text, 96 phones and fixed performance arrays |
| Inherited phonetics.hpp | c55717526416df77b73b3d75ee88a738af9a1db1 | Phone enum, text compiler and all 29 duration constants |

Both specialists independently reproduced the eight source-default phone sequences and rounded duration values. The decoder requires the complete default phrase bytes, source-default patch and delay values, configured parameter values and bounded exact lengths. It does not import or execute plugin source. The controller implements setComponentState but no getState override, so the expected native wrapper section inventory is IComponent only.

This verifies saved default-score and parameter reconstruction. No edited authored score, standard preset import, voice/cursor continuation, full note-ownership semantics or human audition is represented as tested.

## Concrete review corrections

The orchestration review identified Python boolean/integer equality as a possible false witness for zero/one counters. The final auditor requires actual integer types for native callback, frame, MIDI and setup-event counters, and finite numeric input peaks. The regression suite explicitly attempts False/True substitutions. A subsequent comparison with the actual raw Element JSON confirmed that sample_rate is a native double encoded as 48000.0; its check accepts finite numeric 48000 while retaining integer types for frame/channel/callback/event counts. The synthetic setup fixture uses that observed floating-point representation.

The principal review identified an incomplete runtime-path linkage: a loaded path could agree with a substituted runtime case while acquisition referred elsewhere. The final auditor binds the runtime bundle, acquisition bundle, declared inner binary, outer artifact ZIP, inner distribution ZIP and moduleinfo path/hash to the exact case extraction directory. It also requires live GitHub metadata, completed successful producer status, exact API artifact digest, infrastructure-witness disposition and promotion_authorized false. Both specialists compared these fields with an authenticated campaign-008 acquisition record. A two-platform regression substitutes each path and producer/scope field.

The final functional-completion field is cleared if any later case-level consistency error appears. Native failures and unavailable phases remain adverse observations and cannot obtain functional or negative-control credit.

## Retained boundaries and execution gate

The audit independently parses bounded stereo float32 RIFF specimens, recomputes frames/finite/RMS/peak/hashes, compares separate save/restore audio, checks actual callback/frame/MIDI receipts and verifies immutable native-project hashes against phase-time receipts. A first POLYPHONEME output hash is not invented; the declared per-case tolerance remains the comparison rule. Original Windows baseline WAV hashes and original stopped-state failures remain exact requirements.

The custom editor correction exposes an advertised visible wrapper attempt. Native IPlugView attachment and authored control interaction remain BLOCKED, even when the wrapper is visible or a component snapshot exists. PNG header/bytes are checked without asserting native child pixels or human visual acceptance.

Nine synthetic adversarial tests cover default-state structure, changed pronunciation/patch, truncation/trailing/nonfinite state, sibling-phase specimen reuse, unsafe paths, false custom-editor PASS, boolean counter impersonation, acquisition/path/provenance substitution and wrong target binding. They reside under reporting/campaign9_tests so existing ten-test admission discovery remains unchanged.

The caller must authenticate the exact GitHub run/head/job/artifact and enforce archive/member/CRC/expansion bounds before calling this module. The inspector never extracts or executes artifact contents. Final archived .els bytes are independently hashed, while their earlier filesystem identity is attested by phase receipts; component decoding uses host-written inspection XML rather than a new full ValueTree deserializer. Evidence-consistency PASS is kept separate from actual module campaign status, catalogue disposition and owner acceptance.
