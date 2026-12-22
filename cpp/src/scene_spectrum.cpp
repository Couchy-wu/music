#include "scene_spectrum.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <random>

namespace mv {
namespace {

const char* const* glyph_rows(char c) {
    static const char* d0[] = {"01110", "10001", "10011", "10101", "11001", "10001", "01110"};
    static const char* d1[] = {"00100", "01100", "00100", "00100", "00100", "00100", "01110"};
    static const char* d2[] = {"01110", "10001", "00001", "00010", "00100", "01000", "11111"};
    static const char* d3[] = {"11110", "00001", "00001", "01110", "00001", "00001", "11110"};
    static const char* d4[] = {"00010", "00110", "01010", "10010", "11111", "00010", "00010"};
    static const char* d5[] = {"11111", "10000", "11110", "00001", "00001", "10001", "01110"};
    static const char* d6[] = {"00110", "01000", "10000", "11110", "10001", "10001", "01110"};
    static const char* d7[] = {"11111", "00001", "00010", "00100", "01000", "01000", "01000"};
    static const char* d8[] = {"01110", "10001", "10001", "01110", "10001", "10001", "01110"};
    static const char* d9[] = {"01110", "10001", "10001", "01111", "00001", "00010", "01100"};
    static const char* dot[] = {"00000", "00000", "00000", "00000", "00000", "00110", "00110"};
    static const char* kk[] = {"10000", "10000", "10010", "10100", "11000", "10100", "10010"};
    static const char* slash[] = {"00001", "00001", "00010", "00100", "01000", "10000", "10000"};
    static const char* F[] = {"11110", "10000", "10000", "11110", "10000", "10000", "10000"};
    static const char* R[] = {"11110", "10001", "10001", "11110", "10100", "10010", "10001"};
    static const char* E[] = {"11111", "10000", "10000", "11110", "10000", "10000", "11111"};
    static const char* Q[] = {"01110", "10001", "10001", "10001", "10001", "10011", "01101"};
    static const char* U[] = {"10001", "10001", "10001", "10001", "10001", "10001", "01110"};
    static const char* N[] = {"10001", "11001", "10101", "10011", "10001", "10001", "10001"};
    static const char* C[] = {"01110", "10001", "10000", "10000", "10000", "10001", "01110"};
    static const char* Y[] = {"10001", "10001", "01010", "00100", "00100", "00100", "00100"};
    static const char* H[] = {"10001", "10001", "10001", "11111", "10001", "10001", "10001"};
    static const char* Z[] = {"11111", "00001", "00010", "00100", "01000", "10000", "11111"};
    static const char* space[] = {"00000", "00000", "00000", "00000", "00000", "00000", "00000"};
    switch (c) {
        case '0': return d0;
        case '1': return d1;
        case '2': return d2;
        case '3': return d3;
        case '4': return d4;
        case '5': return d5;
        case '6': return d6;
        case '7': return d7;
        case '8': return d8;
        case '9': return d9;
        case '.': return dot;
        case 'k': return kk;
        case '/': return slash;
        case 'F': return F;
        case 'R': return R;
        case 'E': return E;
        case 'Q': return Q;
        case 'U': return U;
        case 'N': return N;
        case 'C': return C;
        case 'Y': return Y;
        case 'H': return H;
        case 'z':
        case 'Z': return Z;
        default: return space;
    }
}

void draw_text(Mask& m, const char* text, float center_x, int bottom_y,
               int scale, int value) {
    int len = (int)std::strlen(text);
    int total = len * 6 * scale - scale;
    int sx = (int)std::lround(center_x - total * 0.5f);
    int top = bottom_y - 7 * scale;
    for (int i = 0; i < len; ++i) {
        if (text[i] == ' ') continue;
        const char* const* g = glyph_rows(text[i]);
        for (int gy = 0; gy < 7; ++gy) {
            for (int gx = 0; gx < 5; ++gx) {
                if (g[gy][gx] != '1') continue;
                for (int sy = 0; sy < scale; ++sy) {
                    int yy = top + gy * scale + sy;
                    if (yy < 0 || yy >= m.h) continue;
                    for (int sx2 = 0; sx2 < scale; ++sx2) {
                        int xx = sx + i * 6 * scale + gx * scale + sx2;
                        if (xx < 0 || xx >= m.w) continue;
                        uint8_t& q = m.row(yy)[xx];
                        if (value > q) q = (uint8_t)value;
                    }
                }
            }
        }
    }
}

Image blur_rgb_image(const Image& img, float sigma) {
    Image out(img.w, img.h);
    size_t n = (size_t)img.w * img.h;
    std::vector<float> ch(n), tmp(n);
    for (int c = 0; c < 3; ++c) {
        for (size_t i = 0; i < n; ++i) ch[i] = img.data[i * 3 + c];
        blur_f32(ch.data(), img.w, img.h, sigma, tmp.data());
        for (size_t i = 0; i < n; ++i)
            out.data[i * 3 + c] = clamp_round_u8(tmp[i]);
    }
    return out;
}

void add_image_roi(Image& dst, const Image& src, int x0, int y0) {
    for (int y = 0; y < src.h; ++y) {
        uint8_t* d = dst.row(y0 + y);
        const uint8_t* s = src.row(y);
        for (int x = 0; x < src.w; ++x) {
            for (int c = 0; c < 3; ++c) {
                d[(size_t)x * 3 + c] = (uint8_t)std::min(
                    255, (int)d[(size_t)x * 3 + c] + (int)s[(size_t)x * 3 + c]);
            }
        }
    }
}

}  // namespace

SpectrumScene::SpectrumScene(const AudioFeatures& features) : Scene(features) {
    setup_features();
    setup_background();
    setup_grid_and_labels();
    setup_sparks();
    vignette_ = make_vignette();
}

void SpectrumScene::setup_features() {
    int n = f.n_frames;
    v96_.resize((size_t)NBARS * n);
    for (int k = 0; k < NBARS; ++k) {
        float pos = (float)k * 63.0f / (float)(NBARS - 1);
        int i0 = (int)std::floor(pos);
        i0 = std::min(i0, 62);
        float t = pos - (float)i0;
        for (int fi = 0; fi < n; ++fi) {
            float a = f.v64[(size_t)i0 * n + fi];
            float b = f.v64[(size_t)(i0 + 1) * n + fi];
            v96_[(size_t)k * n + fi] = a + (b - a) * t;
        }
    }
    peaks_.assign((size_t)NBARS * n, 0.0f);
    std::vector<float> cur(NBARS, 0.0f);
    for (int fi = 0; fi < n; ++fi) {
        float e = f.energy[fi];
        for (int k = 0; k < NBARS; ++k) {
            float val = v96_[(size_t)k * n + fi];
            float vis = vis_of(val);
            float h = vis * (0.90f + 0.12f * e);
            cur[k] = std::max(cur[k] - 0.0100f, h);
            peaks_[(size_t)k * n + fi] = cur[k];
        }
    }
    bar_x_.resize(NBARS);
    float slot = (float)(X1 - X0) / (float)NBARS;
    for (int k = 0; k < NBARS; ++k) bar_x_[k] = (float)X0 + ((float)k + 0.5f) * slot;
}

float SpectrumScene::vis_of(float val) const {
    return std::pow(clampf((val - 0.10f) / 0.82f, 0.0f, 1.0f), 0.95f);
}

float SpectrumScene::bar_height(int k, int frame) const {
    float e = f.energy[frame];
    return 8.0f + (float)(MAX_H - 8) * vis_of(v96_[(size_t)k * f.n_frames + frame]) *
                      (0.90f + 0.12f * e);
}

void SpectrumScene::setup_background() {
    const std::vector<float> stops = {0.0f, 0.45f, 0.79f, 1.0f};
    const std::vector<Rgb> colors = {
        {0.005f, 0.008f, 0.024f}, {0.010f, 0.014f, 0.040f},
        {0.016f, 0.023f, 0.060f}, {0.004f, 0.006f, 0.018f}};
    const std::vector<Blob> blobs = {
        {{0.02f, 0.15f, 0.26f}, 0.23f, 0.76f, 0.30f, 0.30f, 0.85f},
        {{0.20f, 0.045f, 0.28f}, 0.79f, 0.72f, 0.29f, 0.30f, 0.80f},
        {{0.075f, 0.085f, 0.27f}, 0.50f, 0.67f, 0.31f, 0.34f, 0.62f},
        {{0.055f, 0.08f, 0.17f}, 0.50f, 0.16f, 0.38f, 0.18f, 0.44f}};
    bg_ = build_base_gradient(stops, colors, blobs, 809);
    amb_teal_ = make_gaussian_color_mask({0.02f, 0.18f, 0.28f}, 0.23f, 0.78f, 0.29f, 0.30f, 1.0f);
    amb_rose_ = make_gaussian_color_mask({0.22f, 0.055f, 0.28f}, 0.79f, 0.73f, 0.29f, 0.30f, 1.0f);
    amb_core_ = make_gaussian_color_mask({0.075f, 0.085f, 0.27f}, 0.50f, 0.72f, 0.30f, 0.31f, 1.0f);
}

float SpectrumScene::freq_x(float freq) {
    return (float)X0 + std::log(freq / 35.0f) / std::log(16000.0f / 35.0f) *
                           (float)(X1 - X0);
}

void SpectrumScene::setup_grid_and_labels() {
    grid_mask_ = Mask(1920, 1080);
    for (int y : {370, 440, 510, 580, 650, 720, 790}) {
        draw_line(grid_mask_, (float)X0, (float)y, (float)X1, (float)y, 60, 1.0f);
    }
    const int freqs[9] = {50, 100, 200, 400, 800, 1600, 3200, 6400, 12800};
    const char* labels[9] = {"50", "100", "200", "400", "800",
                             "1.6k", "3.2k", "6.4k", "12.8k"};
    label_tick_mask_ = Mask(1920, 1080);
    label_caption_mask_ = Mask(1920, 1080);
    for (int i = 0; i < 9; ++i) {
        int x = (int)std::lround(freq_x((float)freqs[i]));
        for (int ya = 360; ya < BASE_Y; ya += 18) {
            draw_line(grid_mask_, (float)x, (float)ya, (float)x, (float)(ya + 8), 38, 1.0f);
        }
        draw_line(grid_mask_, (float)x, (float)(BASE_Y + 4), (float)x,
                  (float)(BASE_Y + 14), 150, 2.0f);
        // The mac Avenir font used by Python is not available on Android;
        // these are a built-in 5x7 bitmap font, centred at the same x.
        draw_text(label_tick_mask_, labels[i], (float)x, 1009, 2, 190);
    }
    draw_line(grid_mask_, (float)X0, (float)BASE_Y, (float)X1, (float)BASE_Y, 115, 1.0f);
    draw_text(label_caption_mask_, "F R E Q U E N C Y   /   H z", 960.0f, 1046, 2, 160);
}

void SpectrumScene::setup_sparks() {
    std::mt19937 rng(606);
    std::uniform_real_distribution<float> u01(0.0f, 1.0f);
    auto uni = [&](float a, float b) { return a + (b - a) * u01(rng); };
    std::uniform_int_distribution<int> kdist(0, NBARS - 1);
    std::uniform_int_distribution<int> sdist(1, 2);
    for (size_t bi = 0; bi < f.beats.size(); ++bi) {
        float beat = f.beats[bi], strength = f.beat_strength[bi];
        int n = (int)std::lround(4.0f + 7.0f * strength);
        int fi = (int)std::lround(beat * 30.0f);
        fi = std::max(0, std::min(f.n_frames - 1, fi));
        SparkEvent ev;
        ev.beat = beat;
        ev.strength = strength;
        ev.x0.resize(n); ev.y0.resize(n); ev.vx.resize(n); ev.vy.resize(n);
        ev.lives.resize(n); ev.delays.resize(n); ev.sizes.resize(n);
        for (int j = 0; j < n; ++j) {
            int k = kdist(rng);
            ev.x0[j] = bar_x_[k];
            ev.y0[j] = (float)BASE_Y - bar_height(k, fi) - 8.0f;
        }
        for (int j = 0; j < n; ++j) ev.vx[j] = uni(-80.0f, 80.0f);
        for (int j = 0; j < n; ++j) ev.vy[j] = uni(-235.0f, -80.0f);
        for (int j = 0; j < n; ++j) ev.lives[j] = uni(0.45f, 1.15f);
        for (int j = 0; j < n; ++j) ev.delays[j] = uni(0.0f, 0.045f);
        for (int j = 0; j < n; ++j) ev.sizes[j] = sdist(rng);
        sparks_.push_back(std::move(ev));
    }
}

void SpectrumScene::draw_sparks(Image& frame, float t) const {
    Mask mask(1920, 1080);
    bool any_on = false;
    for (const auto& ev : sparks_) {
        float elapsed = t - ev.beat;
        if (elapsed <= 0.0f || elapsed > 1.25f) continue;
        for (size_t j = 0; j < ev.x0.size(); ++j) {
            float d = elapsed - ev.delays[j];
            if (d <= 0.0f || d >= ev.lives[j]) continue;
            float prog = d / ev.lives[j];
            float x = ev.x0[j] + ev.vx[j] * d;
            float y = ev.y0[j] + ev.vy[j] * d + 105.0f * d * d;
            float dp = std::max(0.0f, d - 0.04f);
            float xp = ev.x0[j] + ev.vx[j] * dp;
            float yp = ev.y0[j] + ev.vy[j] * dp + 105.0f * dp * dp;
            float alpha = std::pow(1.0f - prog, 1.6f) * ev.strength;
            if (alpha < 0.04f || x < 0 || x >= 1918 || y < 0 || y >= 1078) continue;
            int val = (int)std::lround(clampf(alpha * 255.0f, 0.0f, 255.0f));
            draw_line(mask, xp, yp, x, y, (int)std::lround(val * 0.58f), (float)ev.sizes[j]);
            draw_disc(mask, x, y, (float)ev.sizes[j], val);
            any_on = true;
        }
    }
    if (!any_on) return;
    add_mask(frame, mask, 0, 0, 0.86f, 0.25f);
    add_glow_mask(frame, mask, 0, 0, 0.62f, 4.5f, 0.08f);
}

void SpectrumScene::draw_bars(Image& frame, float t, int fi) const {
    const int rh = ROI_H;
    Image core(1920, rh);
    Mask tips(1920, rh);
    const float pulse = beat_pulse(t);
    const float energy = f.energy[fi];
    const auto& pal = palette();
    for (int k = 0; k < NBARS; ++k) {
        float val = v96_[(size_t)k * f.n_frames + fi];
        float vis = vis_of(val);
        float h = 8.0f + (float)(MAX_H - 8) * vis * (0.90f + 0.12f * energy) + 7.0f * pulse;
        h = std::min(h, (float)(MAX_H + 18));
        int x = (int)std::lround(bar_x_[k]);
        int yt = (int)std::lround((float)BASE_Y - h);
        int yt_r = std::max(0, yt - ROI_Y0);
        int yb_r = BASE_Y - ROI_Y0;
        Rgb color = pal[(size_t)std::max(0, std::min(1919, x))];
        auto mulc = [&](float f1, float addw) {
            Rgb c;
            c.r = clampf(color.r * f1 + 255.0f * addw, 0.0f, 255.0f);
            c.g = clampf(color.g * f1 + 255.0f * addw, 0.0f, 255.0f);
            c.b = clampf(color.b * f1 + 255.0f * addw, 0.0f, 255.0f);
            return c;
        };
        Rgb cbase = mulc(0.30f, 0.0f);
        Rgb cmain = mulc(0.89f, 0.0f);
        Rgb chi = mulc(0.84f, 0.16f);
        Rgb ctip = mulc(0.70f, 0.30f);
        int y_mid = (int)std::lround((float)BASE_Y - h * 0.60f) - ROI_Y0;
        int y_hi = (int)std::lround((float)BASE_Y - h * 0.84f) - ROI_Y0;
        int y_tip = (int)std::lround((float)BASE_Y - h * 0.95f) - ROI_Y0;
        auto cl = [&](int v) { return std::max(0, std::min(rh - 1, v)); };
        y_mid = cl(y_mid); y_hi = cl(y_hi); y_tip = cl(y_tip);
        draw_line_rgb(core, (float)x, (float)yb_r, (float)x, (float)y_mid, cbase, 9.0f);
        draw_line_rgb(core, (float)x, (float)y_mid, (float)x, (float)y_hi, cmain, 9.0f);
        draw_line_rgb(core, (float)x, (float)y_hi, (float)x, (float)(yt_r + 5), chi, 9.0f);
        draw_line_rgb(core, (float)x, (float)(yt_r + 8), (float)x, (float)(yt_r + 5), ctip, 9.0f);
        draw_disc_rgb(core, (float)x, (float)(yt_r + 5), 4.0f, ctip);
        float peak = peaks_[(size_t)k * f.n_frames + fi];
        float ph = 8.0f + (float)(MAX_H - 8) * peak;
        if (ph > h + 10.0f) {
            int pty = (int)std::lround((float)BASE_Y - ph - 5.0f) - ROI_Y0;
            if (pty > 2 && pty < rh - 2) {
                draw_line(tips, (float)x - 5, (float)pty, (float)x + 5, (float)pty, 155, 2.0f);
            }
        }
        (void)y_tip;
    }
    Mask lum(1920, rh);
    for (int y = 0; y < rh; ++y) {
        for (int x = 0; x < 1920; ++x) {
            const uint8_t* p = core.row(y) + (size_t)x * 3;
            lum.row(y)[x] = clamp_round_u8(0.299f * p[0] + 0.587f * p[1] + 0.114f * p[2]);
        }
    }
    Mask near_glow = blur_mask(lum, 9.0f);
    Mask far_glow = blur_mask(lum, 24.0f);
    add_mask(frame, far_glow, 0, ROI_Y0, 0.30f, 0.0f);
    add_mask(frame, near_glow, 0, ROI_Y0, 0.62f, 0.0f);
    add_image_roi(frame, core, 0, ROI_Y0);
    add_mask(frame, tips, 0, ROI_Y0, 0.38f, 0.35f);

    // Faded mirror reflection of the bar bases.
    int ref_h = std::min((int)(MAX_H * 0.24f), 1080 - (BASE_Y + 4));
    int base_rel = BASE_Y - ROI_Y0;
    Image src(1920, ref_h);
    for (int y = 0; y < ref_h; ++y) {
        int sy = base_rel - 1 - y;
        if (sy < 0) sy = 0;
        std::copy(core.row(sy), core.row(sy) + 1920 * 3, src.row(y));
    }
    Image blur = blur_rgb_image(src, 1.6f);
    Image refl(1920, ref_h);
    for (int y = 0; y < ref_h; ++y) {
        float tt = ref_h > 1 ? (float)y / (float)(ref_h - 1) : 0.0f;
        float lin = 1.0f - tt * (1.0f - 0.08f);
        float fade = std::pow(lin, 1.25f) * 0.38f;
        for (int x = 0; x < 1920; ++x)
            for (int c = 0; c < 3; ++c)
                refl.row(y)[(size_t)x * 3 + c] =
                    clamp_round_u8(blur.row(y)[(size_t)x * 3 + c] * fade);
    }
    int d0 = base_rel + 4;
    if (d0 < rh) {
        int lim = std::min(ref_h, rh - d0);
        for (int y = 0; y < lim; ++y) {
            uint8_t* d = frame.row(ROI_Y0 + d0 + y);
            const uint8_t* s = refl.row(y);
            for (int i = 0; i < 1920 * 3; ++i)
                d[i] = (uint8_t)std::min(255, (int)d[i] + (int)s[i]);
        }
    }
}

void SpectrumScene::overlay_labels(Image& frame) const {
    auto overlay = [&](const Mask& mask, Rgb color) {
        for (int y = 0; y < 1080; ++y) {
            const uint8_t* m = mask.row(y);
            uint8_t* d = frame.row(y);
            for (int x = 0; x < 1920; ++x) {
                int mv = m[x];
                if (!mv) continue;
                float a = (float)mv / 255.0f;
                for (int c = 0; c < 3; ++c) {
                    float col = c == 0 ? color.r : (c == 1 ? color.g : color.b);
                    d[(size_t)x * 3 + c] =
                        clamp_round_u8(d[(size_t)x * 3 + c] * (1.0f - a) + col * a);
                }
            }
        }
    };
    overlay(label_tick_mask_, {164, 192, 216});
    overlay(label_caption_mask_, {108, 134, 161});
}

void SpectrumScene::render(int frame_index, Image& out) {
    int fi = std::max(0, std::min(f.n_frames - 1, frame_index));
    float t = (float)fi / 30.0f;
    float e = f.energy[fi], bass = f.bass_abs[fi], mid = f.mid_abs[fi];
    float pulse = beat_pulse(t);
    out = bg_;
    add_weighted(out, amb_teal_, 0.13f + 0.19f * e);
    add_weighted(out, amb_rose_, 0.11f + 0.17f * mid);
    add_weighted(out, amb_core_, 0.09f + 0.14f * bass + 0.16f * pulse);
    add_mask(out, grid_mask_, 0, 0, 0.36f + 0.12f * pulse, 0.30f);
    draw_bars(out, t, fi);
    draw_sparks(out, t);
    multiply_image(out, vignette_);
    add_grain(out, fi, 0.016f);
    overlay_labels(out);
    finish_fades(out, t);
}

}  // namespace mv
