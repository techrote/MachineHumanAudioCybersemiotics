# MHAC v78 — guided acoustic scenario desk (Refs #512)

Synthetic experimental software; one writer, no physical device or human-study evidence. Parent #513 07fcfad1632e81e5622e14c12bc0ca528bd29793. No new wire protocol, external imports, or production claim.

## Run

Requires Node.js 22 (tested 22.16.0 Linux). Run `node build-live-v78.cjs` then `node live-v78.cjs demo78 8765`; open http://127.0.0.1:8765/ locally. The archive also includes Open v78 Live.cmd. Use a different nonexistent session directory for each comparison. Stop the server before changing directories; do not write via CLI concurrently. Presets only initialize, register and queue; no acoustic dispatch or playback happens on load. Setup is not a multi-file atomic transaction; if interrupted, inspect or preserve the partial session and use a fresh directory. Preset reload is refused for any existing directory. Start with low device volume; playback is manual.

## Two slots: competing priorities

Choose FIFO, priority, or dependency-aware and load a fresh scenario. Dispatch twice. The fixed 154880-sample budget (9.680 s) allows only two DATA jobs. Compare ordered effects and independent events in the evaluation panel: FIFO 2/0, priority 0/1, dependency 1/1. Requester evidence remains unknown until an authenticated enquiry. Export each state before switching directories.

## Repair or confirm

Load the repair preset (dependency policy, 739968 samples). Dispatch twice: OPEN erased, STOPPED clean. Select offer 1:1, queue clean QUERY, dispatch, inspect and ACK. Preview repair, enqueue the reviewed prerequisite enquiry, dispatch, inspect and ACK. Preview repair again, enqueue reviewed replay and dispatch. Select a communication objective. For knowledge, preview confirmation, enqueue reviewed QUERY, dispatch and ACK. For effects, instead queue clean DATA for 2:0 and 2:1, dispatch both. Compare 739968 samples, fresh APPLIED and zero independent events with 725632 samples, historical BUFFERED and two independent events. Both have two ordered effects. The guide is advisory, derived from local session shape and requester state, not a scheduler or proof of success. Evaluator state is shown separately; selecting a goal itself changes no persisted state. Manual experiments with similar shapes may also show the guide. No guaranteed recovery after arbitrary deviations.

## Qualification and limits

`node test-scenarios-v78.cjs NEW_OUTPUT_DIR` tests five fresh native HTTP scenarios, invalid preset refusal, reload refusal, server restart, actual reviewed repair, confirmation and WAV exports. `node test-confirmation-v77.cjs NEW_OUTPUT_DIR` retains predecessor regression. `python test-browser-v78.py` requires Playwright and Chromium; ordinary navigation attempted first, injected HTML/HTTP bridge fallback does not qualify browser security or ordinary navigation. Windows, physical acoustic operation, concurrency, power loss, and human comprehension remain HOLD. One AI-assisted implementer, no independent acceptance.
