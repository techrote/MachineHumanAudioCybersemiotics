# Integration v77 — post-replay confirmation under a finite acoustic budget

Refs #512 / Draft/HOLD #513. Parent `ce16ade2b3375ae358c4c496de626342746c3b85`. Original synthetic experiment; no external code imports or license grant. Single AI-assisted implementation, no independent acceptance, no human or physical evidence.

## Operate

Node.js 22 was tested on Linux. From this directory run `node build-live-v77.cjs` (checks the exact v76 source blobs; never overwrites a different file), then `node live-v77.cjs live-session77 8765`. Open http://127.0.0.1:8765/ in your browser. The ZIP includes generated files and `Open v77 Live.cmd`. Use a fresh session directory for each comparison. Do not run a second writer concurrently. No autoplay; start with low device volume (digital default 12%).

Set dependency arbitration, typed world, budget 46.248 seconds. Register ordered OPEN (source 1, generation 0, sequence 1), ordered STOPPED (source 1, generation 1, sequence 2), independent FAULT and OVERLOAD (source 2, generations 0 and 1, sequences 1 and 2). Enqueue OPEN DATA with erased forward channel, then STOPPED DATA clean; dispatch twice. Query STOPPED, acknowledge BUFFERED. Preview v76 repair on STOPPED; enqueue and dispatch its prerequisite QUERY, acknowledge ABSENT. Preview repair again, enqueue and dispatch the prerequisite DATA. At this point the reporter evaluator shows two effects; requester still has historical BUFFERED/ABSENT. Now choose one of two alternatives:

- Preview confirmation on STOPPED; review the quoted cost, enqueue, dispatch, and acknowledge the new APPLIED report.
- Instead enqueue both independent DATA events and dispatch them. Two more reporter effects occur, but no new requester knowledge of STOPPED is obtained.

The experiment uses identical 739968-sample budgets (46.248 s) and prefix of 570752 samples (35.672 s). DATA costs 77440 samples; full QUERY exchange 169216 samples. More DATA spends 725632 samples (45.352 s); confirmation spends 739968 samples. These are encoded airtime, not total wall time or guard-inclusive WAV duration.

## Mechanism and limitations

The v77 planner reads only requester journal and scheduler state. It requires one unique ordered predecessor, historical BUFFERED and ABSENT, a bounded two-DATA/one-prerequisite-QUERY job pattern and one prior consumed dependent QUERY, no related queued job or pending challenge, a free job/delivery slot, and sufficient budget. A proposal displays the budget-only alternative DATA-slot count; this is not a claim that additional offers, queue slots or successful effects exist. The reviewed proposal is recomputed at enqueue. Dispatch and acknowledgement remain separate. Job numbers represent enqueue order, not proof of chronology at the receiver; this is a narrowly scoped refresh heuristic, not a general causal inference or optimal scheduler. The planner does not read the reporter. The new report is an authenticated historical assertion in response to a fresh challenge, not an independent truth proof, and does not confirm the predecessor. Lost confirmation leaves old evidence intact; if replay itself was erased, a fresh report remains BUFFERED. No automatic retransmission or retry after the one proposal; manual predecessor controls remain available. No wire-format changes. Same cooperative single-writer, synthetic half-duplex limits, eight scheduler jobs and four offers as v74. No Windows, physical acoustic, concurrent-writer or power-loss qualification. Earlier authorized-false counterexamples are not resolved.

## Reproduce

`node test-confirmation-v77.cjs fresh77` from this directory (fresh output directory). Runs five native loopback HTTP scenarios with actual incremental PCM. `node test-repair-v76.cjs fresh76` reproduces predecessor. `python test-browser-v77.py` requires Python Playwright and `/usr/bin/chromium`; first attempts ordinary navigation and falls back only for the previously observed administrator block. Test bridge is not browser security enforcement qualification. Exported session JSON, traces, WAVs, receipts, source pins and checksums accompany the ZIP. All synthetic; evaluator world state is separate from requester evidence. Structural repository CI is not independent acceptance.
