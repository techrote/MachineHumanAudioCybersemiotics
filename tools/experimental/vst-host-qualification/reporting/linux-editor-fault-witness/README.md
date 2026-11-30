# Linux POLYPHONEME editor fault witness — Draft/HOLD

Refs #831 / #832. This additive diagnostic does not alter any adapter, plugin, dependency, fixture, workflow, or qualification outcome. It is tied to the failed native Bespoke Linux campaign 010 (run 46305966077, artifact 15328317411) and exact producer artifact 15320844667. The earlier static audit is on #832 comment 7275844414. It is **not** a fix, host qualification, or independent review.

## Native reproduction

Use the existing exact campaign-010 Bespoke Linux build and verified `polyphoneme-default-score-linux-native-initial-midi.json` fixture, acquire the exact producer archive through the existing `acquire` path, verify host receipt and payload, then prepare a fresh isolated save invocation using the existing `run.py` procedure. Preserve the native invocation ID and input case, module path, host build receipt, original negative results and graphical environment (Xvfb/Openbox with owned process cleanup). Do not run arbitrary archived binaries or expose repository credentials. Use the same four host CLI arguments from `run.py`; only the debugger wrapper differs.

From that isolated graphical session, with GDB installed and Python support available, wrap the verified Bespoke save command as follows (absolute paths, no shell expansion of case inputs; use the existing bounded process runner and a fresh log, timeout 120s). Run the whole graphical wrapper with its existing owned descendant cleanup. GDB may return zero after recording a crash; never infer a native pass from its exit status.

```sh
gdb --nx --nh --batch \
  -ex 'set auto-load off' -ex 'set startup-with-shell off' \
  -ex 'set disable-randomization off' \
  -ex 'handle SIGSEGV stop print nopass' -ex run \
  -ex 'source /absolute/path/to/linux_editor_fault.py' \
  -ex 'thread backtrace 12' \
  --args /absolute/verified/BespokeSynth --mhac-case /absolute/fresh/case.json \
  --mhac-output /absolute/fresh/adapter.json --mhac-phase save
```

The diagnostic emits a single `MHAC_EDITOR_FAULT_JSON` line. It resolves the actual executable mapping containing RIP, checks mapped file device/inode, hashes that file, translates file offset through the unique executable ELF PT_LOAD segment, and compares live instruction bytes to file bytes. `MATCHED_NULL_DEREFERENCE` requires exact previous module SHA256, ELF virtual address `0x28de12`, bytes `48 8b 45 00`, SIGSEGV, fault address zero and RBP zero. Anything missing or different remains `UNCONFIRMED`. The expected GNU build ID is inherited from the earlier authenticated static audit, not a new build-ID extraction. Preserve the debugger log, the unchanged native failure and the pre-editor adapter receipt. A match confirms the immediate instruction-level failure only; it does not prove why the run-loop pointer is null. Next record actual IPlugFrame/IRunLoop query and platform type using a separately scoped host trace, then hand off to Foundry for dependency-side causality and correction.

## Local qualification of the helper

`python -m unittest -v` in this directory (Linux x86-64, Python, GCC, GNU nm). Six methods passed in the author environment, including a real locally compiled and loaded synthetic shared object, verifying ASLR mapping and ELF symbol translation against `nm`. Other tests exercise mapping rejection, truncated/wrong-machine ELF, missing evidence and false status. Synthetic fixture is not MHAC native application evidence. GDB is absent locally; installed LLDB failed to start due to missing `libpython3.11.so.1.0`. Exact host debugger execution remains NOT-RUN. No native PASS, editor PASS, stock host, release or promotion claimed.
