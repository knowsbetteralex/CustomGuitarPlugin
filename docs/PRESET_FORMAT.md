# .gtpreset v1 / DSP ABI v1

UTF-8 JSON, root object, maximum 256 KiB when loaded from disk. No duplicate keys. Require schema_version: integer 1, name: string length 1–128, nodes: array of 0–32 objects, optional metadata: object (ignored by renderer). Unknown root keys rejected. Node objects have exactly type (string) and params (object). All expected keys required, no extras; numeric parameters finite JSON numbers, not booleans. Order matters.

Example:

```json
{
  "schema_version": 1,
  "name": "Example",
  "nodes": [
    {"type":"highpass", "params":{"hz":80, "q":0.707}},
    {"type":"drive", "params":{"drive_db":18,"bias":0.05,"mix":1,"trim_db":-9}},
    {"type":"lowpass", "params":{"hz":6000,"q":0.707}}
  ]
}
```

C ABI accepts ordered double arrays (not JSON directly); language adapters map named params to those arrays. Python adapter is implemented; future JUCE adapter must conform to the same validation contract and tests. Types and parameters are stable for ABI v1. All limits inclusive.

| type | C enum | ABI parameter order and accepted range |
| --- | --- | --- |
| gain | 1 | db [-60, 36] |
| highpass | 2 | hz [20, 0.49*sampleRate], q [0.2,12] |
| lowpass | 3 | hz [20, 0.49*sampleRate], q [0.2,12] |
| peak | 4 | hz [20, 0.49*sampleRate], q [0.2,12], db [-24,24] |
| drive | 5 | drive_db [0,48], bias [-0.75,0.75], mix [0,1], trim_db [-36,12] |
| compressor | 6 | threshold_db [-80,0], ratio [1,20], attack_ms [0.1,100], release_ms [5,1000], makeup_db [-24,24] |
| gate | 7 | threshold_db [-100,0], attack_ms [0.1,100], release_ms [5,1000], floor_db [-100,0] |
| fir | 8 | JSON: sample_rate (number exactly equal to processing sample rate), taps (1–1024 finite numbers each [-8,8]); ABI: only taps in order |

Drive formula: trim * ((1-mix)*x + mix*(tanh(gain*x+bias)-tanh(bias))), gain = 10^(drive_db/20), trim = 10^(trim_db/20). Drive at 0 dB is still tanh saturation; omit the node to bypass; mix=0 keeps linear trim. Filter coefficients depend on sample rate. FIR is causal, tap 0 multiplies present sample, no normalization, no resampling in v1. Compressor and gate are channel-independent envelope+gain-smoothing algorithms, not models of branded hardware. Any incompatible parameter/formula change needs a version.

## Engine ABI

- cg_abi_version() -> 1.
- cg_create(sample_rate, channels): 8000–192000 Hz and 1 or 2 channels; returns opaque handle or null.
- cg_add_node(handle, type, params, count): copies params during preparation, returns 0 success, negative error; does not mutate on rejection.
- cg_reset(handle): clear state to deterministic initial conditions.
- cg_process(handle, float* samples, frames): in-place interleaved floats, zero frames accepted; single caller; no concurrent modification. Zero nodes gives pass-through for finite input. Bounds pathological intermediate magnitudes to ±1e6 as a numerical guard, not a production limiter.
- cg_destroy(handle): call outside audio thread; release once.
- For real-time use prepare separate engine before publishing it. This ABI itself does not implement graph swaps, smoothing of control changes, host latency compensation or bypass.
