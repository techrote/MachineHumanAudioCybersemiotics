# Controlled reconciliation of Foundry 004 and independent review #836

Draft/HOLD. #836 head 79dd4425cce5970a828f23d4bc539f9d901392fe discovered
after workshop branch creation. Native 46285266172, module/extraction
46285266212 and integrity 46285266253 succeeded at that exact head.
Original workshop checkpoint 23ce86b5e5311acd57ba324aad518632981bf14f.
Common parent 6b13897578d1842d195540b4ae7828d85be89ce6.

Both candidate heads are parents; first parent workshop. No changes to
#833, #836, #826, #828/#830, #819, #832 or #834.

| File | Resolution |
|---|---|
| authoring.hpp | Exact review Packet, PlanMailbox and ParameterSnapshot; workshop preset include and transactional edits retained |
| foundry.hpp | Exact review blob, internal identity domain |
| vst3.cpp | Review processor and state reader, workshop controller/editor |
| native_test.cpp | Both review concurrency/identity and workshop transform/roundtrip/render tests |
| CMakeLists.txt | Review native Threads link and workshop SDK preset source |
| sdk_probe.cpp | Review trailing-state negative plus actual workshop preset bank/load/render |
| qualify_package.py | Exact two moduleinfo CIDs plus workshop extracted presets, GUI marker, documentation packaging |
| README.md | Review corrected delivery/dependencies plus workshop link |
| INDEPENDENT-REVIEW-001.md | Exact audit blob; adverse witnesses retained |

Combined exact-head campaign distinct from either parent's PASS. F3-Q01–Q05
remain open unless evidenced. This is a structural source reconciliation by
one model session, not an independent human review. No local SDK build.
Do not close #823/#824 or merge/promote.
