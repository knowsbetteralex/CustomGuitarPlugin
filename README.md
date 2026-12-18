# CustomGuitarPlugin

Offline reference-driven guitar tone matching. The eventual VST3 effect loads a portable preset; reference analysis and optimization run offline, not in the audio callback.

Start here:
- [AGENTS.md](AGENTS.md) — rules for Codex and other contributors.
- [ТЗ / specification](docs/SPEC.md) — product, DSP contracts, preset format, roadmap and acceptance tests.
- [Status and development](docs/DEVELOPMENT.md) — build and test commands, current limitations.

First milestone: an independently testable C++17 DSP engine and a Python reference-matching tool sharing that engine. The VST3 wrapper is a subsequent milestone; this is not yet a DAW-installable plugin.
