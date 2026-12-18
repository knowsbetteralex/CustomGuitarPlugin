"""python -m analyzer.cli fit DI.wav REF.wav -o MyTone.gtpreset"""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from .engine import Engine, load_preset, open_library
from .match import read_wav, to_rate, match

def main():
    parser=argparse.ArgumentParser(description="CustomGuitarPlugin offline tools")
    parser.add_argument("--library", help="explicit engine DLL/SO/dylib path")
    sub=parser.add_subparsers(dest="command",required=True)
    fit=sub.add_parser("fit",help="fit preset from a DI WAV and solo reference")
    fit.add_argument("dry")
    fit.add_argument("reference")
    fit.add_argument("-o","--output",required=True)
    fit.add_argument("--paired",action="store_true",help="sample-aligned identical performance")
    fit.add_argument("--match-level",action="store_true",help="match reference RMS rather than DI RMS")
    fit.add_argument("--maxiter",type=int,default=20)
    fit.add_argument("--seed",type=int,default=7)
    render=sub.add_parser("render",help="apply preset to WAV via shared engine")
    render.add_argument("input")
    render.add_argument("preset")
    render.add_argument("-o","--output",required=True)
    validate=sub.add_parser("validate",help="check schema and C++ parameter ranges")
    validate.add_argument("preset")
    validate.add_argument("--rate",type=int,default=48000)
    args=parser.parse_args()
    try:
        lib=open_library(args.library)
        if args.command=="fit":
            rate,dry=read_wav(args.dry,mono=True)
            rr,ref=read_wav(args.reference,mono=True)
            preset=match(dry,to_rate(ref,rr,rate),rate,paired=args.paired,maxiter=args.maxiter,
                         seed=args.seed,library=lib,match_level=args.match_level)
            with Engine(preset,rate,library=lib):
                pass
            Path(args.output).write_text(json.dumps(preset,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
            print(json.dumps(preset["metadata"],indent=2))
        elif args.command=="render":
            rate,x=read_wav(args.input)
            channels=1 if x.ndim==1 else x.shape[1]
            with Engine(load_preset(args.preset),rate,channels,lib) as eng:
                y=eng.process(x)
            wavfile.write(args.output,rate,y.astype(np.float32))
            print(f"Rendered {len(y)/rate:.2f} s, peak {np.max(np.abs(y)):.3f}" if len(y) else "Rendered empty audio")
        else:
            with Engine(load_preset(args.preset),args.rate,library=lib):
                pass
            print("Preset valid")
        return 0
    except (ValueError,TypeError,RuntimeError,OSError) as exc:
        print(f"Error: {exc}",file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
