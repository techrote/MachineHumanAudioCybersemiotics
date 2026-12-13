# Live cumulative capture and comparison recovery (13 Dec 2026 UTC, author evidence / HOLD)

This test-only donor composes the previously tested dialogue transaction and shared stopped-close fixes ([#7655382925](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/512#issuecomment-7655382925), [#7656228699](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/512#issuecomment-7656228699)) with the published standalone comparison correction at parent 559f615bb426c42546c5d76e13e3425db3403424. It does not edit the shared cumulative source, its delivery manifest, or the finite 071C branch. Mergedown owns those paths and admission. No additional mandatory gate.

Exact input: current 071C `16e417ddd4a7f80562e7213f26768024aca80deb` under `tools/experimental/integration-512-pcm-relay/delivery-qualification/cumulative-v1`; all 63 Integration/Interaction pins match its live Git tree. For the actual local execution, recovered historical 071A archive [16350491938](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/artifacts/16350491938), outer SHA256 3b9dd63ec04f59aff104c8662afe289faf7b826365ca9292c89d3ef04963d02d, verified 92 historical source and 94 payload identities. Its Integration/Interaction pins are exactly the same. Do not treat its unchanged Requester files or package manifest as new distribution qualification.

From this directory, with Python and Node v22.16.0, use two new disposable directories (no pre-existing sessions):

    python compose_live_probe.py BASE_ROOT ../../compare-v79.cjs NEW_COMPOSED_ROOT
    python live_capture_probe.py BASE_ROOT NEW_COMPOSED_ROOT NEW_EVIDENCE_DIR

The composition script verifies all input and output pins and reconstructs the exact four locally tested cumulative replacements. It was executed locally and all four resulting blobs matched:
- pins.json abd30792639f6b8eff4ead2c5e84c07f6fab0063
- launch.cjs 7c86ac9a56d0bec6aa59fb4600b3195c5a9d7533
- source/integration/compare-v79.cjs c779b728e311072d12544e35e67b5cf4a5db3753
- source/interaction/dialogue-072.cjs 10f6e600ffb8e102fe022285b6c84bba52803779

Actual Linux ordinary Node launcher/HTTP execution: two independent arbitration sessions (FIFO and dependency), then fresh process resume of each. Injected one-shot partial write to actual session JSON, first and second captured WAV, comparison JSON and comparison HTML. Original export failed and left 128-byte canonical obstruction in every case; same-path retry failed. Corrected export recovered and all five retries byte-matched clean reference without changing live session state. Both resumed captures and their comparison were identical to reference. FIFO/dependency comparison retained ordered effects 2/1 and independent events 0/1. Comparison JSON SHA256 e6e239f09f0bc5617f933430b1e585d11b4b101ea751ce5ee9c1378640bdc840; HTML 4e9d707897db20dd6fbb4878a9b469982bb85a12e2e007165cb92a0fb94d97c8. Execution receipt SHA256 6a65139a89eee2737559575b48562b0914a8603232a71aeb4b25d0dd4ee64abd.

Author-side Linux HTTP and file execution only, not browser, physical storage failure, Windows, independent acceptance or native VST3. Concurrent filesystem modification/power loss/rollback failure limits remain; earlier adverse evidence retained. The composed root is not a regenerated cumulative distribution. Mergedown can consume the exact replacements and regenerate its own manifest, without delaying the selected finite donor. No competing shared source write or separate campaign.
