#pragma once
#include <stddef.h>

#if defined(_WIN32)
#if defined(CG_BUILD_DLL)
#define CG_API __declspec(dllexport)
#else
#define CG_API __declspec(dllimport)
#endif
#else
#define CG_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* All functions except cg_process run outside the real-time audio thread.
   One engine per stream; no concurrent calls on an engine. */
typedef struct cg_engine cg_engine;
enum cg_node_type {
    CG_GAIN = 1, CG_HIGHPASS, CG_LOWPASS, CG_PEAK, CG_DRIVE,
    CG_COMPRESSOR, CG_GATE, CG_FIR
};
CG_API cg_engine* cg_create(double sample_rate, int channels);
CG_API void cg_destroy(cg_engine*);
CG_API int cg_add_node(cg_engine*, int type, const double* params, size_t count);
CG_API void cg_reset(cg_engine*);
/* In-place interleaved floats; zero frames valid. No heap/locks/I/O. */
CG_API int cg_process(cg_engine*, float* samples, size_t frames);
CG_API int cg_abi_version(void);

#ifdef __cplusplus
}
#endif
