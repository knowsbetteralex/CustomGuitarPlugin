"""Reference matching MVP. Works with solo guitar WAVs; no source separation."""
import math
import numpy as np
from scipy import optimize, signal
from scipy.io import wavfile
from .engine import Engine, open_library

def read_wav(path, mono=False):
    rate, audio = wavfile.read(path)
    if np.issubdtype(audio.dtype, np.unsignedinteger):
        half = (np.iinfo(audio.dtype).max + 1) / 2
        audio = (audio.astype(np.float32) - half) / half
    elif np.issubdtype(audio.dtype, np.signedinteger):
        audio = audio.astype(np.float32) / (-np.iinfo(audio.dtype).min)
    else:
        audio = audio.astype(np.float32)
    if not np.all(np.isfinite(audio)) or audio.ndim not in (1, 2):
        raise ValueError("invalid WAV samples")
    if not 8000 <= rate <= 192000:
        raise ValueError("sample rate must be 8–192 kHz")
    if audio.ndim == 2:
        if audio.shape[1] not in (1, 2):
            raise ValueError("only mono/stereo WAV supported")
        if mono:
            audio = audio.mean(axis=1)
    return int(rate), audio

def rms(x):
    return math.sqrt(float(np.mean(np.square(x, dtype=np.float64))) + 1e-16)

def to_rate(x, source, target):
    if source == target:
        return x
    g = math.gcd(source, target)
    return signal.resample_poly(x, target // g, source // g).astype(np.float32)

def feature(x, rate):
    """Normalized band energies + crest/envelope statistics (not musical pitch)."""
    if len(x) < 2048:
        raise ValueError("audio clip too short (minimum 2048 samples)")
    if rms(x) < 1e-5:
        raise ValueError("audio clip too quiet or silent")
    x = x / rms(x)
    f, _, stft = signal.stft(x, fs=rate, nperseg=1024, noverlap=512,
                             boundary=None, padded=False)
    power = np.abs(stft) ** 2
    frame = power.sum(axis=0)
    active = frame > max(float(frame.max()) * 1e-3, 1e-12)
    avg = power[:, active].mean(axis=1)
    edges = [0, 120, 250, 500, 1000, 2000, 4000, 8000, 16000, 1e9]
    bands = []
    for lo, hi in zip(edges, edges[1:]):
        mask = (f >= lo) & (f < hi)
        if mask.any():
            bands.append(10*np.log10(max(float(avg[mask].sum()/max(avg.sum(),1e-12)),1e-8)))
    env_db = 10*np.log10(np.maximum(frame[active],1e-12))
    dynamics = np.array([20*np.log10(max(float(np.max(np.abs(x))),1e-8)),
                         np.percentile(env_db,90)-np.percentile(env_db,10)])
    return np.array(bands), dynamics

def distance(a,b):
    # Units: dB; avoid letting nearly empty frequency bands dominate.
    bands = np.mean(np.minimum(np.abs(a[0]-b[0]), 30)**2)
    dyn = np.mean((a[1]-b[1])**2)
    return float((bands + 0.35*dyn)/100)

def unit(x):
    return x / rms(x)

def make_preset(theta, name="Reference match"):
    hp, pre, drive, bias, lp, post_hz, post_db = map(float, theta)
    return {"schema_version": 1, "name": name, "nodes": [
        {"type":"highpass", "params":{"hz":hp, "q":0.707}},
        {"type":"peak", "params":{"hz":850, "q":0.8, "db":pre}},
        {"type":"drive", "params":{"drive_db":drive, "bias":bias, "mix":1, "trim_db":-6}},
        {"type":"lowpass", "params":{"hz":lp, "q":0.707}},
        {"type":"peak", "params":{"hz":post_hz, "q":0.9, "db":post_db}},
        {"type":"gain", "params":{"db":0}}
    ]}

def match(dry, reference, rate, *, paired=False, maxiter=20, seed=7, library=None, match_level=False):
    """Optimize a bounded template; paired mode requires sample-aligned equal lengths."""
    dry, reference = (np.asarray(a,dtype=np.float32) for a in (dry,reference))
    if dry.ndim != 1 or reference.ndim != 1 or not 8000 <= rate <= 192000:
        raise ValueError("fit requires mono WAVs and compatible sample rate")
    if not np.isfinite(dry).all() or not np.isfinite(reference).all():
        raise ValueError("nonfinite audio")
    if paired and len(dry) != len(reference):
        raise ValueError("paired clips must have identical length after resampling and alignment")
    if not 0 <= maxiter <= 500:
        raise ValueError("maxiter must be between 0 and 500")
    # Keep optimization bounded: users should select representative 3–10 s clips.
    limit = 10*rate
    x, ref = dry[:limit], reference[:limit]
    feature(x,rate)
    target=feature(ref,rate)
    ref_u=unit(ref)
    lib=library or open_library()
    bounds=[(30,300),(-12,12),(0,42),(-0.4,0.4),
            (1500,min(11000,rate*0.47)),(300,min(4500,rate*0.47)),(-12,12)]
    def render(p, audio):
        with Engine(p,rate,library=lib) as eng:
            return eng.process(audio)
    def objective(t):
        result=render(make_preset(t),x)
        try:
            loss=distance(feature(result,rate),target)
        except ValueError:
            return 1e6
        if paired:
            loss += 3*float(np.mean((unit(result)-ref_u)**2))
        return loss
    opt=optimize.differential_evolution(objective,bounds,maxiter=maxiter,popsize=5,
                                       seed=seed,polish=False,workers=1)
    preset=make_preset(opt.x)
    # Adjust final gain on the analyzed excerpt; no hidden peak normalization in engine.
    y=render(preset,x)
    wanted=rms(ref) if match_level else rms(x)
    gain=min(wanted/rms(y),0.89125/max(float(np.max(np.abs(y))),1e-8))
    preset["nodes"][-1]["params"]["db"]=float(np.clip(20*np.log10(gain),-60,36))
    preset["metadata"]={"mode":"paired" if paired else "unpaired", "loss":float(opt.fun),
                       "seed":seed,"evaluations":int(opt.nfev),"analyzed_seconds":len(x)/rate,
                       "level_target":"reference" if match_level else "dry"}
    return preset
