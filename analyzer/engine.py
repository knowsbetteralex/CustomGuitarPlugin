"""Version 1 preset validation and C ABI adapter. No DSP is duplicated here."""
import ctypes as C
import json
import math
import os
from pathlib import Path
import numpy as np

# Order is the C ABI contract; see docs/PRESET_FORMAT.md.
NODE_PARAMS = {
    "gain": (1, ("db",)),
    "highpass": (2, ("hz", "q")),
    "lowpass": (3, ("hz", "q")),
    "peak": (4, ("hz", "q", "db")),
    "drive": (5, ("drive_db", "bias", "mix", "trim_db")),
    "compressor": (6, ("threshold_db", "ratio", "attack_ms", "release_ms", "makeup_db")),
    "gate": (7, ("threshold_db", "attack_ms", "release_ms", "floor_db")),
    "fir": (8, ("sample_rate", "taps")),
}

def _number(x):
    return type(x) in (float, int) and math.isfinite(x)

def load_preset(path):
    path = Path(path)
    if path.stat().st_size > 256 * 1024:
        raise ValueError("preset exceeds 256 KiB")
    def no_duplicates(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key {key}")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)

def validate_preset(preset, rate):
    if not isinstance(preset, dict) or set(preset) - {"schema_version", "name", "nodes", "metadata"}:
        raise ValueError("invalid or unknown root keys")
    if type(preset.get("schema_version")) is not int or preset["schema_version"] != 1:
        raise ValueError("unsupported schema_version")
    if not isinstance(preset.get("name"), str) or not 1 <= len(preset["name"]) <= 128:
        raise ValueError("name must have 1–128 characters")
    if "metadata" in preset and not isinstance(preset["metadata"], dict):
        raise ValueError("metadata must be an object")
    nodes = preset.get("nodes")
    if not isinstance(nodes, list) or len(nodes) > 32:
        raise ValueError("nodes must be an array of 0–32 nodes")
    result = []
    for index, node in enumerate(nodes):
        if not isinstance(node, dict) or set(node) != {"type", "params"}:
            raise ValueError(f"bad node {index}")
        kind = node["type"]
        if not isinstance(kind, str) or kind not in NODE_PARAMS:
            raise ValueError(f"unknown node type at {index}: {kind}")
        code, keys = NODE_PARAMS[kind]
        params = node["params"]
        if not isinstance(params, dict) or set(params) != set(keys):
            raise ValueError(f"bad parameters for {kind}; expected {keys}")
        if kind == "fir":
            taps = params["taps"]
            if not _number(params["sample_rate"]) or params["sample_rate"] != rate:
                raise ValueError("FIR sample_rate must match processing rate in v1")
            if not isinstance(taps, list) or not 1 <= len(taps) <= 1024:
                raise ValueError("FIR needs 1–1024 taps")
            values = taps
        else:
            values = [params[key] for key in keys]
        if not all(_number(v) for v in values):
            raise ValueError(f"non-finite or nonnumeric parameter at {index}")
        result.append((code, values))
    return result

def locate_library():
    root = Path(__file__).resolve().parents[1]
    if os.environ.get("CG_LIBRARY"):
        return Path(os.environ["CG_LIBRARY"]).expanduser().resolve()
    for folder in (root / "build", root / "build" / "Release", root / "build" / "Debug"):
        for name in ("customguitar.dll", "libcustomguitar.so", "libcustomguitar.dylib"):
            candidate = folder / name
            if candidate.exists():
                return candidate
    raise FileNotFoundError("Build the core or set CG_LIBRARY (see docs/DEVELOPMENT.md)")

def open_library(path=None):
    lib = C.CDLL(str(Path(path).resolve() if path else locate_library()))
    lib.cg_abi_version.restype = C.c_int
    if lib.cg_abi_version() != 1:
        raise RuntimeError("C++ engine ABI mismatch")
    lib.cg_create.argtypes = [C.c_double, C.c_int]
    lib.cg_create.restype = C.c_void_p
    lib.cg_destroy.argtypes = [C.c_void_p]
    lib.cg_destroy.restype = None
    lib.cg_add_node.argtypes = [C.c_void_p, C.c_int, C.POINTER(C.c_double), C.c_size_t]
    lib.cg_add_node.restype = C.c_int
    lib.cg_reset.argtypes = [C.c_void_p]
    lib.cg_reset.restype = None
    lib.cg_process.argtypes = [C.c_void_p, C.POINTER(C.c_float), C.c_size_t]
    lib.cg_process.restype = C.c_int
    return lib

class Engine:
    def __init__(self, preset, rate, channels=1, library=None):
        self.lib = library or open_library()
        self.handle = None
        self.channels = channels
        spec = validate_preset(preset, rate)
        self.handle = self.lib.cg_create(rate, channels)
        if not self.handle:
            raise ValueError("invalid sample rate or channels, or allocation failed")
        try:
            for index, (code, values) in enumerate(spec):
                params = (C.c_double * len(values))(*values)
                if self.lib.cg_add_node(self.handle, code, params, len(values)):
                    raise ValueError(f"node {index} rejected by core (range or allocation)")
        except Exception:
            self.close()
            raise

    def close(self):
        if self.handle:
            self.lib.cg_destroy(self.handle)
            self.handle = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def process(self, audio, reset=True):
        if not self.handle:
            raise RuntimeError("engine closed")
        x = np.array(audio, dtype=np.float32, order="C", copy=True)
        if not (x.ndim == 1 and self.channels == 1 or x.ndim == 2 and x.shape[1] == self.channels):
            raise ValueError("audio shape does not match engine channels")
        if not np.all(np.isfinite(x)):
            raise ValueError("audio contains NaN or Infinity")
        if reset:
            self.lib.cg_reset(self.handle)
        if self.lib.cg_process(self.handle, x.ctypes.data_as(C.POINTER(C.c_float)), len(x)):
            raise RuntimeError("DSP failed")
        return x
