# CustomGuitarPlugin — instructions for Codex and other coding agents

## Project intent

Build a **guitar audio effect (VST3, not a MIDI instrument)** that reproduces a reference *tone* using a portable preset. The owner gives a dry DI WAV and a desired reference WAV, we construct and refine a preset offline, and the owner loads it into the plugin in a DAW. Do not copy an existing proprietary plugin UI or represent tone matching as exact amplifier identification.

Read [docs/SPEC.md](docs/SPEC.md), [docs/PRESET_FORMAT.md](docs/PRESET_FORMAT.md), and [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) before touching code. The current milestone and next work are recorded in DEVELOPMENT.md. Update it along with changes. If docs and implementation disagree, investigate and fix both, never silently change the contract.

## Architecture / non-negotiables

- C++17 DSP engine in core/ is the one implementation of audio processing, used by the offline Python analyzer and future JUCE wrapper. Never maintain a second Python approximation of effects for fitting.
- Work on the actual repository, inspect git status and pull/merge current work safely before changes. Avoid overwriting changes from the other environment; no force pushes. Keep commits small, coherent and testable.
- No network, Python interpreter, model training, file I/O, allocation, blocking locks or exceptions in the real-time audio callback. Construct/validate/reconfigure processing outside it and swap safely; maintain correct lifetime of old state and handle transitions without clicks.
- A preset contains versioned declarative data, not executable code. Validate strictly and fail clearly with the old valid preset retained. Do not execute arbitrary scripts, load URLs or use untrusted external paths from presets.
- Preserve ABI/schema and parameter units. New incompatible changes require explicit versions, migrations and legacy fixtures. Keep existing preset files usable.
- Use floating-point audio, explicit dB/Hz/ms units, stable filters, no undocumented normalization or automatic limiting. Control aliasing: proper anti-alias filters for oversampling in later phases.
- Real-time DSP must be deterministic and independent of block size; per-channel filter/state isolation. Test mono/stereo and different sample rates. Avoid global mutable state.
- The optimizer fits *audible tone*, not a claimed original amp model. For unpaired guitar performances, compare musical-content-tolerant features; only use time-domain error for aligned paired recordings. Report limits and numerical metrics, not invented percentages of perceptual similarity.
- Default macro controls must be neutral relative to the loaded preset. Host automation and DAW state must be stable; persist preset contents and offsets, not temporary local file paths.
- Target Windows x64 VST3 first; use native C++/JUCE for wrapper, Python/NumPy/SciPy for offline work. Keep native core buildable without JUCE or a DAW.
- Use only original or appropriately licensed code, models, audio and IRs. Do not commit the owner's private recordings or build artefacts. Verify dependency licenses and lock versions before distribution.

## Change workflow

1. Read the spec and current status; select a small task from the roadmap.
2. Implement core and tests first. Add/update preset fixtures for behavior changes.
3. Run native and Python tests (commands in DEVELOPMENT.md). If a test cannot run in this environment, explicitly record that.
4. For plugin work, also run VST3 pluginval and DAW smoke tests where available. Do not claim a plugin build or successful DAW test without verification.
5. Update README/status, schema docs and spec if necessary. Commit with descriptive message. Coordinate with the current branch; push only to the requested repository, without destructive updates.

## Preferred order

P0 engine and deterministic offline render → P1 reference optimizer and real reference trials → P2 JUCE VST3 with import and state → P3 quality DSP and graph/macro upgrades → P4 advanced/neural matching. Prefer a working, tested narrow implementation over a large untested one.
