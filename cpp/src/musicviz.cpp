#include "musicviz/musicviz.h"

#include "audio_features.h"
#include "scene.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <memory>
#include <new>
#include <string>
#include <vector>

struct MvContext {
    int scene_id = 0;
    int width = MV_NATIVE_WIDTH;
    int height = MV_NATIVE_HEIGHT;
    int fps = MV_NATIVE_FPS;
    bool has_audio = false;
    bool analyzed = false;
    std::vector<float> mono;
    mv::AudioFeatures features;
    std::unique_ptr<mv::Scene> scene;
    std::string error;
};

namespace {

int set_error(MvContext* ctx, int code, const char* message) {
    if (ctx) ctx->error = message ? message : "";
    return code;
}

bool valid_config(const MvConfig& cfg) {
    if (cfg.scene < 0 || cfg.scene >= 2) return false;
    if (cfg.width != 0 && cfg.width != MV_NATIVE_WIDTH) return false;
    if (cfg.height != 0 && cfg.height != MV_NATIVE_HEIGHT) return false;
    if (cfg.fps != 0 && cfg.fps != MV_NATIVE_FPS) return false;
    if (cfg.flags != 0) return false;
    return true;
}

int rebuild_scene(MvContext* ctx) {
    ctx->scene = mv::create_scene(ctx->scene_id, ctx->features);
    if (!ctx->scene) return set_error(ctx, MV_ERR_NOMEM, "could not create scene");
    ctx->analyzed = true;
    return MV_OK;
}

int ensure_analyzed(MvContext* ctx) {
    if (!ctx) return MV_ERR_INVALID_ARG;
    if (ctx->analyzed) return MV_OK;
    if (!ctx->has_audio) return set_error(ctx, MV_ERR_STATE, "no audio set");
    return mv_analyze(ctx);
}

}  // namespace

extern "C" {

const char* mv_version_string(void) { return "1.0.0"; }
int mv_version_major(void) { return MV_VERSION_MAJOR; }
int mv_version_minor(void) { return MV_VERSION_MINOR; }
int mv_version_patch(void) { return MV_VERSION_PATCH; }

const char* mv_error_string(int code) {
    switch (code) {
        case MV_OK: return "ok";
        case MV_ERR_INVALID_ARG: return "invalid argument";
        case MV_ERR_NOMEM: return "out of memory";
        case MV_ERR_STATE: return "invalid state";
        case MV_ERR_AUDIO: return "audio analysis failed";
        case MV_ERR_RANGE: return "frame index out of range";
        case MV_ERR_UNSUPPORTED: return "unsupported configuration";
        default: return "unknown error";
    }
}

int mv_scene_count(void) { return 2; }

const char* mv_scene_name(int scene) {
    if (scene == 0) return "glass_orb";
    if (scene == 1) return "spectrum_bars";
    return nullptr;
}

int mv_scene_from_name(const char* name) {
    if (!name) return -1;
    if (std::strcmp(name, "glass") == 0 || std::strcmp(name, "glass_orb") == 0 ||
        std::strcmp(name, "glass-orb") == 0)
        return 0;
    if (std::strcmp(name, "spectrum") == 0 ||
        std::strcmp(name, "spectrum_bars") == 0 ||
        std::strcmp(name, "spectrum-bars") == 0)
        return 1;
    return -1;
}

void mv_config_default(MvConfig* config) {
    if (!config) return;
    config->scene = MV_SCENE_GLASS_ORB;
    config->width = MV_NATIVE_WIDTH;
    config->height = MV_NATIVE_HEIGHT;
    config->fps = MV_NATIVE_FPS;
    config->flags = 0;
}

int mv_create(MvContext** out, const MvConfig* config) {
    if (!out) return MV_ERR_INVALID_ARG;
    *out = nullptr;
    MvConfig cfg;
    mv_config_default(&cfg);
    if (config) cfg = *config;
    if (cfg.width == 0) cfg.width = MV_NATIVE_WIDTH;
    if (cfg.height == 0) cfg.height = MV_NATIVE_HEIGHT;
    if (cfg.fps == 0) cfg.fps = MV_NATIVE_FPS;
    if (!valid_config(cfg)) return MV_ERR_UNSUPPORTED;
    MvContext* ctx = new (std::nothrow) MvContext();
    if (!ctx) return MV_ERR_NOMEM;
    ctx->scene_id = cfg.scene;
    ctx->width = cfg.width;
    ctx->height = cfg.height;
    ctx->fps = cfg.fps;
    *out = ctx;
    return MV_OK;
}

void mv_destroy(MvContext* ctx) { delete ctx; }

int mv_set_audio_f32(MvContext* ctx, const float* interleaved, int channels,
                     int sample_rate, size_t frames) {
    if (!ctx || !interleaved || channels <= 0 || frames == 0) return MV_ERR_INVALID_ARG;
    if (sample_rate != MV_AUDIO_SAMPLE_RATE)
        return set_error(ctx, MV_ERR_UNSUPPORTED, "only 48 kHz audio is supported");
    if (frames > (size_t)1 << 31) return set_error(ctx, MV_ERR_INVALID_ARG, "audio too long");
    try {
        std::vector<float> mono(frames);
        for (size_t i = 0; i < frames; ++i) {
            double s = 0.0;
            for (int c = 0; c < channels; ++c) s += interleaved[i * (size_t)channels + c];
            mono[i] = (float)(s / channels);
        }
        ctx->mono = std::move(mono);
        ctx->has_audio = true;
        ctx->analyzed = false;
        ctx->scene.reset();
        return MV_OK;
    } catch (const std::bad_alloc&) {
        return set_error(ctx, MV_ERR_NOMEM, "audio allocation failed");
    }
}

int mv_set_audio_s16(MvContext* ctx, const int16_t* interleaved, int channels,
                     int sample_rate, size_t frames) {
    if (!ctx || !interleaved || channels <= 0 || frames == 0) return MV_ERR_INVALID_ARG;
    if (sample_rate != MV_AUDIO_SAMPLE_RATE)
        return set_error(ctx, MV_ERR_UNSUPPORTED, "only 48 kHz audio is supported");
    try {
        std::vector<float> mono(frames);
        for (size_t i = 0; i < frames; ++i) {
            double s = 0.0;
            for (int c = 0; c < channels; ++c)
                s += (double)interleaved[i * (size_t)channels + c] / 32768.0;
            mono[i] = (float)(s / channels);
        }
        ctx->mono = std::move(mono);
        ctx->has_audio = true;
        ctx->analyzed = false;
        ctx->scene.reset();
        return MV_OK;
    } catch (const std::bad_alloc&) {
        return set_error(ctx, MV_ERR_NOMEM, "audio allocation failed");
    }
}

int mv_analyze(MvContext* ctx) {
    if (!ctx) return MV_ERR_INVALID_ARG;
    if (!ctx->has_audio || ctx->mono.empty())
        return set_error(ctx, MV_ERR_STATE, "no audio set");
    try {
        if (!ctx->features.analyze(ctx->mono, MV_AUDIO_SAMPLE_RATE, MV_NATIVE_FPS))
            return set_error(ctx, MV_ERR_AUDIO, "audio too short or unsupported");
        return rebuild_scene(ctx);
    } catch (const std::bad_alloc&) {
        return set_error(ctx, MV_ERR_NOMEM, "feature analysis allocation failed");
    } catch (const std::exception& e) {
        return set_error(ctx, MV_ERR_AUDIO, e.what());
    }
}

int mv_set_beats(MvContext* ctx, const float* times, const float* strengths,
                 size_t count) {
    if (!ctx) return MV_ERR_INVALID_ARG;
    if (!ctx->analyzed) return set_error(ctx, MV_ERR_STATE, "analyze audio before setting beats");
    if (!ctx->features.set_beats(times, strengths, count))
        return set_error(ctx, MV_ERR_INVALID_ARG, "invalid beat array");
    return rebuild_scene(ctx);
}

int mv_frame_count(const MvContext* ctx) {
    return (ctx && ctx->analyzed) ? ctx->features.n_frames : 0;
}

int mv_sample_rate(const MvContext*) { return MV_AUDIO_SAMPLE_RATE; }

int mv_scene(const MvContext* ctx) { return ctx ? ctx->scene_id : -1; }

const char* mv_last_error(const MvContext* ctx) {
    return ctx ? ctx->error.c_str() : "null context";
}

int mv_get_features(const MvContext* ctx, MvFeatureView* out) {
    if (!ctx || !out) return MV_ERR_INVALID_ARG;
    if (!ctx->analyzed) return set_error(const_cast<MvContext*>(ctx), MV_ERR_STATE,
                                        "audio has not been analyzed");
    const auto& ft = ctx->features;
    out->n_frames = ft.n_frames;
    out->fps = ft.fps;
    out->sample_rate = ft.sample_rate;
    out->v64 = ft.v64.data();
    out->energy = ft.energy.data();
    out->bass_abs = ft.bass_abs.data();
    out->mid_abs = ft.mid_abs.data();
    out->high = ft.high.data();
    out->onset_raw = ft.onset_raw.data();
    out->flux = ft.flux.data();
    out->beats = ft.beats.data();
    out->beat_strength = ft.beat_strength.data();
    out->n_beats = ft.beats.size();
    return MV_OK;
}

int mv_render_rgba(MvContext* ctx, int frame, uint8_t* dst, size_t stride_bytes) {
    if (!ctx || !dst) return MV_ERR_INVALID_ARG;
    if (stride_bytes < (size_t)ctx->width * 4) return MV_ERR_INVALID_ARG;
    int rr = ensure_analyzed(ctx);
    if (rr != MV_OK) return rr;
    if (frame < 0 || frame >= ctx->features.n_frames)
        return set_error(ctx, MV_ERR_RANGE, "frame index out of range");
    try {
        mv::Image img(ctx->width, ctx->height);
        ctx->scene->render(frame, img);
        const int w = ctx->width, h = ctx->height;
        for (int y = 0; y < h; ++y) {
            const uint8_t* s = img.row(y);
            uint8_t* d = dst + (size_t)y * stride_bytes;
            for (int x = 0; x < w; ++x) {
                d[(size_t)x * 4 + 0] = s[(size_t)x * 3 + 0];
                d[(size_t)x * 4 + 1] = s[(size_t)x * 3 + 1];
                d[(size_t)x * 4 + 2] = s[(size_t)x * 3 + 2];
                d[(size_t)x * 4 + 3] = 255;
            }
        }
        return MV_OK;
    } catch (const std::bad_alloc&) {
        return set_error(ctx, MV_ERR_NOMEM, "render allocation failed");
    } catch (const std::exception& e) {
        return set_error(ctx, MV_ERR_STATE, e.what());
    }
}

int mv_render_rgb(MvContext* ctx, int frame, uint8_t* dst, size_t stride_bytes) {
    if (!ctx || !dst) return MV_ERR_INVALID_ARG;
    if (stride_bytes < (size_t)ctx->width * 3) return MV_ERR_INVALID_ARG;
    int rr = ensure_analyzed(ctx);
    if (rr != MV_OK) return rr;
    if (frame < 0 || frame >= ctx->features.n_frames)
        return set_error(ctx, MV_ERR_RANGE, "frame index out of range");
    try {
        mv::Image img(ctx->width, ctx->height);
        ctx->scene->render(frame, img);
        for (int y = 0; y < ctx->height; ++y)
            std::memcpy(dst + (size_t)y * stride_bytes, img.row(y), (size_t)ctx->width * 3);
        return MV_OK;
    } catch (const std::bad_alloc&) {
        return set_error(ctx, MV_ERR_NOMEM, "render allocation failed");
    } catch (const std::exception& e) {
        return set_error(ctx, MV_ERR_STATE, e.what());
    }
}

}  // extern "C"
