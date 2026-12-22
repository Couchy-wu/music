#include "musicviz/musicviz.h"

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

namespace {

int test_scene(int scene, const std::vector<float>& pcm) {
    MvConfig cfg;
    mv_config_default(&cfg);
    cfg.scene = scene;
    MvContext* ctx = nullptr;
    if (mv_create(&ctx, &cfg) != MV_OK) return 1;
    if (mv_set_audio_f32(ctx, pcm.data(), 2, 48000, pcm.size() / 2) != MV_OK) return 2;
    if (mv_analyze(ctx) != MV_OK) {
        std::fprintf(stderr, "analyze %s: %s\n", mv_scene_name(scene), mv_last_error(ctx));
        return 3;
    }
    MvFeatureView fv;
    if (mv_get_features(ctx, &fv) != MV_OK) return 4;
    if (fv.n_frames != 120 || fv.fps != 30 || fv.sample_rate != 48000) return 5;
    for (int i = 0; i < 64 * fv.n_frames; ++i)
        if (!(fv.v64[i] >= 0.0f && fv.v64[i] <= 1.0f)) return 6;

    std::vector<uint8_t> rgba((size_t)1920 * 1080 * 4);
    std::vector<uint8_t> first;
    for (int f : {0, 30, 119}) {
        if (mv_render_rgba(ctx, f, rgba.data(), 1920 * 4) != MV_OK) return 7;
        int nonblack = 0;
        for (int i = 0; i < 1920 * 1080; ++i)
            if (rgba[(size_t)i * 4] || rgba[(size_t)i * 4 + 1] || rgba[(size_t)i * 4 + 2]) ++nonblack;
        // Frame 0 is intentionally in the opening fade (near black).
        if (f != 0 && nonblack < 1920 * 1080 / 4) return 8;
        if (rgba[3] != 255) return 9;
        if (f == 30) first = rgba;
    }
    if (mv_render_rgba(ctx, 30, rgba.data(), 1920 * 4) != MV_OK) return 10;
    if (rgba != first) return 11;

    // Override beat times: re-creates the scene and deterministically re-renders.
    float beats[4] = {0.5f, 1.0f, 1.5f, 2.0f};
    if (mv_set_beats(ctx, beats, nullptr, 4) != MV_OK) return 12;
    if (mv_render_rgba(ctx, 30, rgba.data(), 1920 * 4) != MV_OK) return 13;
    mv_destroy(ctx);
    return 0;
}

}  // namespace

int main() {
    const int n = 48000 * 4;
    std::vector<float> pcm((size_t)n * 2);
    for (int i = 0; i < n; ++i) {
        double t = (double)i / 48000.0;
        double env = std::exp(-6.0 * std::fmod(t, 0.5));
        double s = 0.55 * std::sin(2 * 3.14159265358979323846 * 55.0 * t) * env +
                   0.12 * std::sin(2 * 3.14159265358979323846 * 440.0 * t) *
                       (0.5 + 0.5 * std::sin(2 * 3.14159265358979323846 * 2.0 * t));
        pcm[(size_t)i * 2] = (float)s;
        pcm[(size_t)i * 2 + 1] = (float)(s * 0.95);
    }
    int rc = test_scene(MV_SCENE_GLASS_ORB, pcm);
    if (rc) { std::fprintf(stderr, "glass test failed: %d\n", rc); return 1; }
    rc = test_scene(MV_SCENE_SPECTRUM_BARS, pcm);
    if (rc) { std::fprintf(stderr, "spectrum test failed: %d\n", rc); return 1; }
    if (mv_scene_from_name("nope") != -1) return 1;
    if (std::strcmp(mv_version_string(), "1.0.0") != 0) return 1;
    std::printf("musicviz C API test: OK (glass_orb, spectrum_bars, 4 s synthetic PCM)\n");
    return 0;
}
