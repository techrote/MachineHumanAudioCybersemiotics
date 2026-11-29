# VST-TTS-DISTRIBUTION-RECOVERY-002 — corrective checkpoint

Draft/HOLD; no catalogue promotion or merge authority. Parent #830 c277a78e212133f275b8f663bd574791b6df3f95; #826 frozen d5bd6a130bb07ab5347f1ca54442b9949fb03b33; #828 shared-resource correction retained. Coordination recorded on #830 before branching. No plugin source, state, CIDs, SDK pin, editor implementation or parameter definitions changed.

Root cause: #830 raw regex double-escaped whitespace. Frozen producing run 46196184802 (both module jobs green at that predecessor) supplied actual Windows 15284255669 and Linux 15283444268. Downloaded both, outer CRC and SHA-256 matched GitHub metadata; inner CRC passed. Historical archives are not recovery-qualified.
- Windows outer c85e6daa5154db3850e30cb493bffde9661f1dc5571e826bcff7515842ea1032; inner d8f81fbe9974725de4eece9205d39af4f3d5e35d96b2e54963a03ade12f3e5a5.
- Linux outer efc397edb65ebefdadb354e03d9cb32d67de73e1cd43b6816956fd50a0d73ac9; inner d99c5c5973886c1748f5da67aeafac023999088329f450039a9589112fce7f5b.

All four actual moduleinfo bytes reproduced empty historical CID extraction and strict JSON rejection (SDK trailing commas); role-aware parsing accepted all four exact frozen pairs. Metadata SHA-256:
- Windows LOGOS b0d6d01e1e9eb612d59329bac443481f4d83f216eb843cdc05502a81f2ef840f; ARTICULUM 2b32e32efabee84ee135fce49f7ed4a85f87f3834e5c00d3b6f504611b234e41.
- Linux LOGOS ce65ca483d0cf9ac445e71de75094ef394ac59074eee6b9becf4dea91cbb0449; ARTICULUM 6f9146f4ce641582a2f09b2a46899d5b6b232089fa52b9ddffa4a5c42aae4feb.

Focused local Python suite: 5 test methods plus parameterized negative cases PASS. The donor #836/#837 verifies actual factory classInfos, controller instantiation and exact parameter IDs. Adapted to 2100–2106/2200–2206; both host reload passes must give exact ordered role receipts (metadata class array itself order-independent). No broad raw CID search. The parser admits trailing commas outside strings only and rejects duplicate keys and malformed/foreign/extra classes.

Historical adverse campaign 46266968482: native Windows 141358992303, native Linux 141358992619, sanitizer 141358992574 PASS; Windows module 141358992565 and Linux module 141358992631 FAIL on metadata extractor after authentic resource gate. Preserve original adverse artifacts Windows 15312292755, Linux 15312637472. New workflow preflight runs focused regressions before SDK compilation. Full real Windows/Linux SDK validator, host/editor, built/provisional-extracted/final-extracted package replay, resource negatives, architecture and receipt negative controls, clean Linux runtime and independently hashed new outer/inner archives remain mandatory. Local actual-module execution/Windows editor unavailable in this session; no human audition claim.

Release condition: exact-head all relevant CI green, new artifact bytes independently audited, source/tree and producing job IDs, outer/inner SHA-256, final extracted receipts verified. Do not notify downstream consumers as eligible before this. No merge.
