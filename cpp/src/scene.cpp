#include "scene.h"

#include "scene_glass.h"
#include "scene_spectrum.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <random>
#include <vector>

namespace mv {
namespace {

struct GrainSet {
    static constexpr int W = 960;
    static constexpr int H = 540;
    std::array<std::vector<float>, 4> planes;

    GrainSet() {
        std::mt19937 rng(51);
        std::normal_distribution<float> normal(128.0f, 18.0f);
        for (auto& p : planes) {
            p.resize((size_t)W * H);
            for (float& v : p) v = normal(rng);
        }
    }
};

const GrainSet& grain_set() {
    static const GrainSet g;
    return g;
}

inline float bilinear_clamped(const std::vector<float>& src, int sw, int sh,
                              float x, float y) {
    x = std::clamp(x, 0.0f, (float)(sw - 1));
    y = std::clamp(y, 0.0f, (float)(sh - 1));
    int x0 = (int)std::floor(x), y0 = (int)std::floor(y);
    int x1 = std::min(x0 + 1, sw - 1), y1 = std::min(y0 + 1, sh - 1);
    float fx = x - x0, fy = y - y0;
    float a = src[(size_t)y0 * sw + x0], b = src[(size_t)y0 * sw + x1];
    float c = src[(size_t)y1 * sw + x0], d = src[(size_t)y1 * sw + x1];
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy;
}

}  // namespace

void Scene::add_grain(Image& frame, int frame_index, float strength) {
    const GrainSet& gs = grain_set();
    const auto& plane = gs.planes[(size_t)((frame_index / 2) % 4)];
    const int W = frame.w, H = frame.h;
    for (int y = 0; y < H; ++y) {
        float sy = ((float)y + 0.5f) * (float)GrainSet::H / (float)H - 0.5f;
        uint8_t* row = frame.row(y);
        for (int x = 0; x < W; ++x) {
            float sx = ((float)x + 0.5f) * (float)GrainSet::W / (float)W - 0.5f;
            float g = bilinear_clamped(plane, GrainSet::W, GrainSet::H, sx, sy);
            float add = (g - 128.0f) * strength;
            for (int c = 0; c < 3; ++c) {
                int v = (int)std::lround((float)row[(size_t)x * 3 + c] + add);
                row[(size_t)x * 3 + c] =
                    (uint8_t)std::min(255, std::max(0, v));
            }
        }
    }
}

void Scene::finish_fades(Image& frame, float t) {
    float fade_in = t < 0.36f ? smoothstep01(t / 0.36f) : 1.0f;
    float fade_out =
        t > 40.0f - 1.30f
            ? smoothstep01((40.0f - 0.08f - t) / 1.22f)
            : 1.0f;
    float fade = std::min(fade_in, fade_out);
    if (fade < 0.9999f) {
        for (uint8_t& v : frame.data) {
            v = (uint8_t)std::min(255, std::max(
                                           0, (int)std::lround((float)v * fade)));
        }
    }
}

const char* scene_name(int scene_id) {
    if (scene_id == 0) return "glass_orb";
    if (scene_id == 1) return "spectrum_bars";
    return nullptr;
}

int scene_from_name(const char* name) {
    if (!name) return -1;
    if (std::strcmp(name, "glass") == 0 ||
        std::strcmp(name, "glass_orb") == 0 || std::strcmp(name, "glass-orb") == 0)
        return 0;
    if (std::strcmp(name, "spectrum") == 0 ||
        std::strcmp(name, "spectrum_bars") == 0 ||
        std::strcmp(name, "spectrum-bars") == 0)
        return 1;
    return -1;
}

std::unique_ptr<Scene> create_scene(int scene_id, const AudioFeatures& f) {
    if (scene_id == 0) return std::make_unique<GlassScene>(f);
    if (scene_id == 1) return std::make_unique<SpectrumScene>(f);
    return nullptr;
}

}  // namespace mv
