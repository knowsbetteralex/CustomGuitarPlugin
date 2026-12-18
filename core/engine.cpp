#include "engine.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <memory>
#include <vector>

namespace {
constexpr double pi = 3.14159265358979323846;
double db(double x) { return std::pow(10.0, x / 20.0); }
double clamp(double x, double lo, double hi) { return std::clamp(x, lo, hi); }
bool finiteRange(double x, double lo, double hi) {
    return std::isfinite(x) && x >= lo && x <= hi;
}
struct Channel {
    double z1 = 0, z2 = 0, env = 0, smooth = 1;
    std::vector<double> history;
    size_t index = 0;
};
struct Node {
    int type = 0;
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0;
    double gain = 1, drive = 1, bias = 0, mix = 1, trim = 1, offset = 0;
    double threshold = 0, ratio = 1, attack = 0, release = 0, floor = 0;
    std::vector<double> taps;
    std::array<Channel, 2> ch;
    void reset() {
        for (auto& s : ch) {
            s.z1 = s.z2 = s.env = 0;
            s.smooth = 1; s.index = 0;
            std::fill(s.history.begin(), s.history.end(), 0.0);
        }
    }
    void biquad(double rate, double freq, double q, double boost) {
        const auto w = 2*pi*freq/rate, c = std::cos(w);
        const auto alpha = std::sin(w)/(2*q);
        double a0;
        if (type == CG_PEAK) {
            const auto A = std::pow(10.0,boost/40.0);
            b0 = 1+alpha*A; b1 = -2*c; b2 = 1-alpha*A;
            a0 = 1+alpha/A; a1 = -2*c; a2 = 1-alpha/A;
        } else {
            const auto k = type == CG_LOWPASS ? 1-c : 1+c;
            b0 = b2 = k/2; b1 = type == CG_LOWPASS ? k : -k;
            a0 = 1+alpha; a1 = -2*c; a2 = 1-alpha;
        }
        b0/=a0; b1/=a0; b2/=a0; a1/=a0; a2/=a0;
    }
    double tick(double x, int channel) {
        auto& s = ch[static_cast<size_t>(channel)];
        switch (type) {
            case CG_GAIN: return x*gain;
            case CG_HIGHPASS: case CG_LOWPASS: case CG_PEAK: {
                const double y = b0*x+s.z1;
                s.z1=b1*x-a1*y+s.z2; s.z2=b2*x-a2*y;
                return y;
            }
            case CG_DRIVE:
                return trim*((1-mix)*x+mix*(std::tanh(drive*x+bias)-offset));
            case CG_COMPRESSOR: case CG_GATE: {
                const double level = std::abs(x);
                const double coeff = level>s.env ? attack : release;
                s.env = coeff*s.env+(1-coeff)*level;
                double target = 1;
                if (type == CG_COMPRESSOR && s.env>threshold)
                    target=std::pow(s.env/threshold,1.0/ratio-1.0);
                if (type == CG_GATE && s.env<threshold) target=floor;
                const double k = (type == CG_GATE ? target>s.smooth : target<s.smooth) ? attack : release;
                s.smooth=k*s.smooth+(1-k)*target;
                return x*s.smooth*gain;
            }
            case CG_FIR: {
                auto& h=s.history;
                h[s.index]=x;
                double y=0;
                size_t p=s.index;
                for (double tap:taps) {
                    y+=tap*h[p];
                    p=p==0?h.size()-1:p-1;
                }
                s.index=(s.index+1)%h.size();
                return y;
            }
        }
        return x;
    }
};
}
struct cg_engine {
    double rate;
    int channels;
    std::vector<Node> nodes;
};
extern "C" {
int cg_abi_version(void) { return 1; }
cg_engine* cg_create(double rate, int channels) {
    if (!finiteRange(rate,8000,192000) || (channels!=1 && channels!=2)) return nullptr;
    try {
        auto p=std::make_unique<cg_engine>();
        p->rate=rate; p->channels=channels; p->nodes.reserve(32);
        return p.release();
    } catch (...) { return nullptr; }
}
void cg_destroy(cg_engine* e) { delete e; }
int cg_add_node(cg_engine* e, int type, const double* p, size_t n) {
    if (!e || !p || e->nodes.size()>=32) return -1;
    try {
        Node node; node.type=type;
        auto in=[&](size_t i,double lo,double hi){return i<n&&finiteRange(p[i],lo,hi);};
        auto time=[&](double ms){return std::exp(-1000.0/(ms*e->rate));};
        switch (type) {
            case CG_GAIN:
                if (n!=1||!in(0,-60,36)) return -2;
                node.gain=db(p[0]); break;
            case CG_HIGHPASS: case CG_LOWPASS: case CG_PEAK:
                if (n!=(type==CG_PEAK?3u:2u)||!in(0,20,e->rate*0.49)||!in(1,0.2,12)||
                    (type==CG_PEAK&&!in(2,-24,24))) return -2;
                node.biquad(e->rate,p[0],p[1],type==CG_PEAK?p[2]:0); break;
            case CG_DRIVE:
                if (n!=4||!in(0,0,48)||!in(1,-0.75,0.75)||!in(2,0,1)||!in(3,-36,12)) return -2;
                node.drive=db(p[0]); node.bias=p[1]; node.mix=p[2];
                node.trim=db(p[3]); node.offset=std::tanh(node.bias); break;
            case CG_COMPRESSOR:
                if(n!=5||!in(0,-80,0)||!in(1,1,20)||!in(2,0.1,100)||!in(3,5,1000)||!in(4,-24,24)) return -2;
                node.threshold=db(p[0]); node.ratio=p[1]; node.attack=time(p[2]);
                node.release=time(p[3]); node.gain=db(p[4]); break;
            case CG_GATE:
                if(n!=4||!in(0,-100,0)||!in(1,0.1,100)||!in(2,5,1000)||!in(3,-100,0)) return -2;
                node.threshold=db(p[0]); node.attack=time(p[1]); node.release=time(p[2]); node.floor=db(p[3]); break;
            case CG_FIR:
                if(n<1||n>1024) return -2;
                for(size_t i=0;i<n;++i) if(!in(i,-8,8)) return -2;
                node.taps.assign(p,p+n);
                for(auto& c:node.ch) c.history.assign(n,0);
                break;
            default: return -2;
        }
        e->nodes.push_back(std::move(node));
        return 0;
    } catch (...) { return -3; }
}
void cg_reset(cg_engine* e) {
    if(e) for(auto& n:e->nodes) n.reset();
}
int cg_process(cg_engine* e, float* samples, size_t frames) {
    if(!e || (!samples&&frames)) return -1;
    for(size_t i=0;i<frames;++i) for(int c=0;c<e->channels;++c) {
        const size_t k=i*static_cast<size_t>(e->channels)+static_cast<size_t>(c);
        double x=std::isfinite(samples[k])?samples[k]:0;
        for(auto& n:e->nodes) {
            x=n.tick(x,c);
            // Bound pathological chains; do not intentionally clip normal audio.
            x=std::isfinite(x)?clamp(x,-1e6,1e6):0;
        }
        samples[k]=static_cast<float>(x);
    }
    return 0;
}
}
