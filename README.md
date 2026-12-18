# CustomGuitarPlugin

Reference-driven guitar tone matching: **dry DI + reference WAV → portable preset → real-time guitar effect**.

## Start here

- [AGENTS.md](AGENTS.md) — collaboration rules for local Codex and cloud coding agents.
- [ТЗ / specification](docs/SPEC.md) — product, architecture, algorithm, requirements and roadmap.
- [PRESET_FORMAT.md](docs/PRESET_FORMAT.md) — exact versioned .gtpreset and C ABI contract.
- [DEVELOPMENT.md](docs/DEVELOPMENT.md) — current status, build/test and CLI commands.
- [StarterCrunch.gtpreset](presets/StarterCrunch.gtpreset) — example preset.

Current milestone: independent C++17 DSP engine and a Python reference-matching tool sharing that engine. Basic DSP/fit/render/validate are implemented; the VST3/JUCE wrapper is a future milestone. **This is not yet a DAW-installable plugin.**

Once the core is built, run from the repo root:

```sh
python -m analyzer.cli fit DI.wav Reference.wav -o MyTone.gtpreset
python -m analyzer.cli render DI.wav MyTone.gtpreset -o MyTonePreview.wav
```

See DEVELOPMENT.md for prerequisites and limitations. No internet or AI is planned to be required during real-time playback.
