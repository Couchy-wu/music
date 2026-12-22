/*
 * musicviz — zero-runtime-dependency audio visualisation renderer for RK3588.
 *
 * C ABI.  The library consumes 48 kHz PCM, analyses it, and renders one
 * 1920x1080 RGBA/RGB frame at a time.  Encoding is deliberately left to the
 * host (for example Android MediaCodec or FFmpeg on a Linux/Android host).
 *
 * Threading: after mv_analyze() (or the first successful mv_render_rgba()),
 * mv_render_rgba()/mv_render_rgb() may be called concurrently from several
 * threads with different frame indices.  mv_set_audio_*(), mv_analyze(),
 * mv_set_beats() and mv_destroy() must not run concurrently with rendering.
 */
#ifndef MUSICVIZ_MUSICVIZ_H
#define MUSICVIZ_MUSICVIZ_H

#include <stddef.h>
#include <stdint.h>

#if defined(_WIN32)
#  if defined(MUSICVIZ_BUILD)
#    define MUSICVIZ_API __declspec(dllexport)
#  else
#    define MUSICVIZ_API __declspec(dllimport)
#  endif
#elif defined(__GNUC__) || defined(__clang__)
#  define MUSICVIZ_API __attribute__((visibility("default")))
#else
#  define MUSICVIZ_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

#define MV_VERSION_MAJOR 1
#define MV_VERSION_MINOR 0
#define MV_VERSION_PATCH 0

#define MV_NATIVE_WIDTH 1920
#define MV_NATIVE_HEIGHT 1080
#define MV_NATIVE_FPS 30
#define MV_NATIVE_FRAMES 1200
#define MV_AUDIO_SAMPLE_RATE 48000

/* Return/error codes. */
#define MV_OK 0
#define MV_ERR_INVALID_ARG (-1)
#define MV_ERR_NOMEM (-2)
#define MV_ERR_STATE (-3)
#define MV_ERR_AUDIO (-4)
#define MV_ERR_RANGE (-5)
#define MV_ERR_UNSUPPORTED (-6)

typedef enum MvScene {
    MV_SCENE_GLASS_ORB = 0,
    MV_SCENE_SPECTRUM_BARS = 1
} MvScene;

typedef struct MvConfig {
    int scene;              /* MvScene */
    int width;              /* 0 or 1920 (the scenes are authored at 1920x1080) */
    int height;             /* 0 or 1080 */
    int fps;                /* 0 or 30 */
    unsigned int flags;     /* reserved; pass 0 */
} MvConfig;

typedef struct MvContext MvContext;

/* Read-only view of the analysed features.  v64 is band-major:
 * v64[band * n_frames + frame], band 0 is the lowest of 64 log bands. */
typedef struct MvFeatureView {
    int n_frames;
    int fps;
    int sample_rate;
    const float* v64;          /* 64 * n_frames */
    const float* energy;       /* n_frames */
    const float* bass_abs;     /* n_frames */
    const float* mid_abs;      /* n_frames */
    const float* high;         /* n_frames */
    const float* onset_raw;    /* n_frames */
    const float* flux;         /* n_frames (smoothed band flux) */
    const float* beats;        /* n_beats, seconds relative to audio start */
    const float* beat_strength;/* n_beats, 0.3 .. 1.0 */
    size_t n_beats;
} MvFeatureView;

MUSICVIZ_API const char* mv_version_string(void);
MUSICVIZ_API int mv_version_major(void);
MUSICVIZ_API int mv_version_minor(void);
MUSICVIZ_API int mv_version_patch(void);

/* Convenience error text for a code returned by this API. */
MUSICVIZ_API const char* mv_error_string(int code);

MUSICVIZ_API int mv_scene_count(void);
MUSICVIZ_API const char* mv_scene_name(int scene);
MUSICVIZ_API int mv_scene_from_name(const char* name); /* -1 if unknown */

/* scene = -1, width/height/fps = 0 chooses the native/default values. */
MUSICVIZ_API void mv_config_default(MvConfig* config);

MUSICVIZ_API int mv_create(MvContext** out, const MvConfig* config);
MUSICVIZ_API void mv_destroy(MvContext* ctx);

/*
 * Feed PCM. Samples are interleaved, channels channels, frames sample-frames
 * (per channel).  The library mixes to mono.  Only 48 kHz is accepted: the
 * reference feature extractor is calibrated to 48 kHz.  The data is copied.
 *
 * For float input, nominal range is -1..1.  For s16, values are divided by
 * 32768.  Calling this replaces the previous audio/features.
 */
MUSICVIZ_API int mv_set_audio_f32(MvContext* ctx, const float* interleaved,
                                  int channels, int sample_rate,
                                  size_t frames);
MUSICVIZ_API int mv_set_audio_s16(MvContext* ctx, const int16_t* interleaved,
                                  int channels, int sample_rate,
                                  size_t frames);

/* Extract features.  Optional: rendering performs it lazily when needed.
 * n_frames becomes round(duration * 30).  Replacing audio invalidates it. */
MUSICVIZ_API int mv_analyze(MvContext* ctx);

/* Override auto-detected beat times (seconds, ascending, 0 <= t < duration).
 * strengths may be NULL, in which case they are derived from the features
 * with the same formula as the Python reference.  Re-analysing audio clears
 * an override.  Useful for musically locked cuts or a host beat tracker. */
MUSICVIZ_API int mv_set_beats(MvContext* ctx, const float* times,
                              const float* strengths, size_t count);

MUSICVIZ_API int mv_frame_count(const MvContext* ctx);
MUSICVIZ_API int mv_sample_rate(const MvContext* ctx);
MUSICVIZ_API int mv_scene(const MvContext* ctx);
MUSICVIZ_API const char* mv_last_error(const MvContext* ctx);

MUSICVIZ_API int mv_get_features(const MvContext* ctx, MvFeatureView* out);

/*
 * Render frame f (0 <= f < mv_frame_count()).  Output is top-down,
 * row-major, tightly packed or with a caller stride >= width * bytes_per_pixel.
 * RGBA is R,G,B,A with A=255; RGB is R,G,B.  The library never keeps a
 * pointer to dst.  Returns MV_OK or an error code.
 */
MUSICVIZ_API int mv_render_rgba(MvContext* ctx, int frame, uint8_t* dst,
                                size_t stride_bytes);
MUSICVIZ_API int mv_render_rgb(MvContext* ctx, int frame, uint8_t* dst,
                               size_t stride_bytes);

#ifdef __cplusplus
}
#endif

#endif /* MUSICVIZ_MUSICVIZ_H */
