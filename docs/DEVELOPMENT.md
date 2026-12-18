# Development and current status

## Local build

Requirements: C++17 compiler (VS2022 with Desktop development with C++ on Windows), CMake 3.20+, Python 3.10+ and requirements.txt. Run from repo root:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p "test_*.py" -v
```

Engine library auto-discovery tries build/ and build/Release/ (also Debug). Override with CG_LIBRARY or CLI global --library PATH if necessary. Linux fallback without CMake:

```sh
mkdir -p build
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -fPIC -shared core/engine.cpp -o build/libcustomguitar.so
g++ -std=c++17 -O2 -Icore tests/core_tests.cpp -Lbuild -lcustomguitar -Wl,-rpath,'$ORIGIN' -o build/core_tests
./build/core_tests
```

## Offline CLI

```sh
python -m analyzer.cli validate presets/StarterCrunch.gtpreset --rate 48000
python -m analyzer.cli render DI.wav presets/StarterCrunch.gtpreset -o Processed.wav
python -m analyzer.cli fit DI.wav Reference.wav -o MyTone.gtpreset --seed 7 --maxiter 30
python -m analyzer.cli render DI.wav MyTone.gtpreset -o MyTonePreview.wav
```

For identical, sample-aligned DI + wet reference add --paired. Add --match-level to calibrate output to reference RMS instead of DI RMS; gain calibration and peak ceiling are measured on the fitting excerpt only. Compare A/B at equal perceived level. Reference sample rate is resampled to DI rate. Fit converts input to mono, uses at most the first 10 s of each recording. Render preserves mono/stereo, outputs float WAV and never silently clips to [-1,1]. For wider clip selection, trim files before running fit.

## Status — 0.1.0 development baseline

- Implemented: C++ ABI and 8 serial DSP types (gain, highpass, lowpass, peak, drive, compressor, gate, short FIR), strict structural preset validator and C++ range validation, native WAV renderer, basic paired/unpaired offline optimizer, starter preset.
- Tested: native direct Linux g++ build and core test (block invariance, stereo isolation, reset, gain, invalid params), five Python unittest tests including deterministic synthetic paired fit and differing-length unpaired mode. Synthetic spectral/dynamic loss reduced from 1.64637 to 0.04917 (not a listening score). No real guitar audio supplied or evaluated.
- Not yet done: no JUCE code, VST3 build, GUI, DAW test, macro mappings, real profiling, parallel graph, WAV cabinet assets or oversampling. The C++ shared library is NOT a VST3.
- Technical debt: current drive is basic tanh and may alias; stereo dynamics unlinked; FIR direct time-domain and Fs-specific; optimizer uses one serial template and no pitch alignment or source separation. CMake configuration and Windows build have not been locally exercised here; CI is configured to exercise both platforms.

Next tasks in order:
1. Test fit/render on 3 real dry/reference clips (clean, crunch, hi-gain), preserve an independent DI for A/B validation, improve feature/objective and choose multiple templates if necessary.
2. Add JUCE CMake target (pinned version; confirm license), VST3 import and state restore using common core, tests for invalid import and offline-vs-host parity.
3. Improve nonlinear DSP/oversampling and cabinet IR support; verify latency, block independence, cross-sample-rate behavior and CPU. Add safe live macro state and smoothing.
4. Polish UI and issue first VST3 pre-release only after verified artifact/host tests. Later extend graph and space/mod effects as per SPEC.

Use AGENTS.md for collaboration and change tracking. Never commit user audio, actual build outputs or secrets.
