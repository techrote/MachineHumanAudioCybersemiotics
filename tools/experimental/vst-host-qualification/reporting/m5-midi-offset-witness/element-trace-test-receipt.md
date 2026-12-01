# Element trace storage controls — executed 2026-12-01

Exact header Git blob bbcd66e9e32d90edff259634195e13cecf9c8cbc verified with git hash-object before local compilation. Debian Linux g++ 14.2.0. Test source is the locally executed standalone translation unit. From this directory:

```sh
g++ -std=c++17 -Wall -Wextra -Werror -O2 -pthread -I../../adapters/element element-trace-test.cpp -o trace-test
./trace-test
g++ -std=c++17 -O1 -fsanitize=address,undefined -fno-omit-frame-pointer -pthread -I../../adapters/element element-trace-test.cpp -o trace-test-san
./trace-test-san
```

Both commands compiled and executed successfully in the temporary source directory (header copied locally); both print 14/14 standalone controls PASS. Covers empty and reset windows, relative frame coordinates and bytes, full capacity, overflow, oversized message, out-of-block/negative offset, frame before base, null bytes, unordered input, mismatched completed count, event beyond completed frames, and uint64 overflow. No native application, JUCE, CMake override, graph path, or actual correction has been compiled/executed. Native qualification remains HOLD.
