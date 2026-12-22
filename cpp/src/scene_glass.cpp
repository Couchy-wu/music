#include "scene_glass.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <random>
#include <vector>

namespace mv {
namespace {

constexpr float kPi = 3.14159265358979323846f;

float reflect101(float x, int n) {
    if (n <= 1) return 0.0f;
    float last = (float)(n - 1);
    while (x < 0.0f || x > last) {
        if (x < 0.0f) x = -x;
        if (x > last) x = 2.0f * last - x;
    }
    return x;
}

void warp_affine_reflect(const Image& src, Image& dst, const float m[6]) {
    const double m0 = m[0], m1 = m[1], m2 = m[2];
    const double m3 = m[3], m4 = m[4], m5 = m[5];
    const double det = m0 * m4 - m1 * m3;
    if (std::fabs(det) < 1e-12) {
        dst = src;
        return;
    }
    const double i00 = m4 / det, i01 = -m1 / det;
    const double i10 = -m3 / det, i11 = m0 / det;
    const double i02 = (m1 * m5 - m4 * m2) / det;
    const double i12 = (m3 * m2 - m0 * m5) / det;
    for (int y = 0; y < dst.h; ++y) {
        for (int x = 0; x < dst.w; ++x) {
            double sx = i00 * x + i01 * y + i02;
            double sy = i10 * x + i11 * y + i12;
            float fx = reflect101((float)sx, src.w);
            float fy = reflect101((float)sy, src.h);
            int x0 = (int)std::floor(fx), y0 = (int)std::floor(fy);
            int x1 = std::min(x0 + 1, src.w - 1), y1 = std::min(y0 + 1, src.h - 1);
            float ax = fx - x0, ay = fy - y0;
            const uint8_t* p00 = src.row(y0) + (size_t)x0 * 3;
            const uint8_t* p10 = src.row(y0) + (size_t)x1 * 3;
            const uint8_t* p01 = src.row(y1) + (size_t)x0 * 3;
            const uint8_t* p11 = src.row(y1) + (size_t)x1 * 3;
            uint8_t* d = dst.row(y) + (size_t)x * 3;
            for (int c = 0; c < 3; ++c) {
                double v = (p00[c] * (1 - ax) + p10[c] * ax) * (1 - ay) +
                           (p01[c] * (1 - ax) + p11[c] * ax) * ay;
                d[c] = clamp_round_u8((float)v);
            }
        }
    }
}

}  // namespace

GlassScene::GlassScene(const AudioFeatures& features) : Scene(features) {
    setup_background();
    setup_dust();
    setup_orbit();
    setup_sphere();
    setup_events();
    vignette_ = make_vignette();
}

void GlassScene::setup_background() {
    const std::vector<float> stops = {0.0f, 0.42f, 0.72f, 1.0f};
    const std::vector<Rgb> colors = {
        {0.004f, 0.006f, 0.019f}, {0.009f, 0.015f, 0.042f},
        {0.020f, 0.017f, 0.060f}, {0.004f, 0.004f, 0.012f}};
    const std::vector<Blob> blobs = {
        {{0.020f, 0.20f, 0.35f}, 0.25f, 0.45f, 0.26f, 0.26f, 0.86f},
        {{0.22f, 0.045f, 0.31f}, 0.78f, 0.47f, 0.27f, 0.26f, 0.84f},
        {{0.085f, 0.095f, 0.30f}, 0.50f, 0.50f, 0.29f, 0.30f, 0.66f},
        {{0.20f, 0.090f, 0.17f}, 0.50f, 0.83f, 0.31f, 0.12f, 0.52f}};
    bg_ = build_base_gradient(stops, colors, blobs, 809);
    // Two diagonal studio shafts.
    for (int y = 0; y < 1080; ++y) {
        float v = (float)y / 1079.0f;
        for (int x = 0; x < 1920; ++x) {
            float u = (float)x / 1919.0f;
            float s1 = std::exp(-std::pow((u - (0.30f + 0.22f * v)) / 0.040f, 2)) *
                       std::exp(-std::pow((v - 0.34f) / 0.35f, 2));
            float s2 = std::exp(-std::pow((u - (0.70f - 0.18f * v)) / 0.035f, 2)) *
                       std::exp(-std::pow((v - 0.33f) / 0.34f, 2));
            uint8_t* p = bg_.row(y) + (size_t)x * 3;
            float add[3] = {s1 * 0.014f * 0.55f + s2 * 0.10f * 0.48f,
                            s1 * 0.060f * 0.55f + s2 * 0.025f * 0.48f,
                            s1 * 0.095f * 0.55f + s2 * 0.10f * 0.48f};
            for (int c = 0; c < 3; ++c) {
                p[c] = clamp_round_u8((float)p[c] + add[c] * 255.0f);
            }
        }
    }
    amb_left_ = make_gaussian_color_mask({0.02f, 0.22f, 0.35f}, 0.24f, 0.49f, 0.27f, 0.27f, 1.0f);
    amb_right_ = make_gaussian_color_mask({0.22f, 0.05f, 0.31f}, 0.78f, 0.48f, 0.27f, 0.26f, 1.0f);
    amb_core_ = make_gaussian_color_mask({0.085f, 0.095f, 0.31f}, 0.50f, 0.50f, 0.27f, 0.30f, 1.0f);
    amb_floor_ = make_gaussian_color_mask({0.19f, 0.105f, 0.18f}, 0.50f, 0.84f, 0.31f, 0.11f, 1.0f);
}

void GlassScene::setup_dust() {
    std::mt19937 rng(977);
    std::uniform_real_distribution<float> uni(0.0f, 1.0f);
    const auto& pal = palette();
    for (int layer_i = 0; layer_i < 2; ++layer_i) {
        Image core(1920, 1080), glow(1920, 1080);
        for (int n = 0; n < 95; ++n) {
            int x = (int)std::floor(42.0f + uni(rng) * (1920.0f - 84.0f));
            int y = (int)std::floor(34.0f + uni(rng) * (1080.0f - 124.0f));
            if ((x - CX) * (x - CX) + (y - CY) * (y - CY) < (R + 130) * (R + 130)) continue;
            float b = 0.12f + 0.65f * uni(rng) * uni(rng);
            Rgb col;
            col.r = (0.62f * 1.0f + 0.38f * pal[(size_t)x].r / 255.0f) * b * 255.0f;
            col.g = (0.62f * 0.94f + 0.38f * pal[(size_t)x].g / 255.0f) * b * 255.0f;
            col.b = (0.62f * 0.86f + 0.38f * pal[(size_t)x].b / 255.0f) * b * 255.0f;
            int rad = uni(rng) < 0.85f ? 1 : 2;
            draw_disc_rgb(core, (float)x, (float)y, (float)rad, col);
            if (rad == 2) draw_disc_rgb(glow, (float)x, (float)y, 5.0f, col);
        }
        // Blur the RGB glow (one channel at a time).
        {
            std::vector<float> ch((size_t)1920 * 1080), tmp((size_t)1920 * 1080);
            Image blurred(1920, 1080);
            for (int c = 0; c < 3; ++c) {
                for (size_t i = 0; i < ch.size(); ++i) ch[i] = glow.data[i * 3 + c];
                blur_f32(ch.data(), 1920, 1080, 4.0f, tmp.data());
                for (size_t i = 0; i < ch.size(); ++i)
                    blurred.data[i * 3 + c] = clamp_round_u8(tmp[i]);
            }
            glow = std::move(blurred);
            add_weighted(core, glow, 0.5f);
        }
        dust_layers_[layer_i] = std::move(core);
    }
}

void GlassScene::setup_orbit() {
    halo_wide_ = Mask(ROI_W, ROI_W);
    halo_tight_ = Mask(ROI_W, ROI_W);
    halo_back_ = Mask(ROI_W, ROI_W);
    for (int y = 0; y < ROI_W; ++y) {
        for (int x = 0; x < ROI_W; ++x) {
            float dx = (float)(x - ROI_R), dy = (float)(y - ROI_R);
            float rad = std::sqrt(dx * dx + dy * dy);
            float edge = std::pow(clampf((ROI_R - 1.0f - rad) / 80.0f, 0.0f, 1.0f), 1.5f);
            float wide = std::exp(-0.5f * std::pow(rad / 190.0f, 2)) *
                         clampf((rad - 75.0f) / 45.0f, 0.0f, 1.0f);
            float tight = std::exp(-0.5f * std::pow((rad - R - 22.0f) / 44.0f, 2));
            float back = std::exp(-0.5f * std::pow((rad - R - 110.0f) / 90.0f, 2));
            halo_wide_.row(y)[x] = clamp_round_u8(wide * edge * 255.0f);
            halo_tight_.row(y)[x] = clamp_round_u8(tight * edge * 255.0f);
            halo_back_.row(y)[x] = clamp_round_u8(back * edge * 255.0f);
        }
    }
    ring_mask_ = Mask(ROI_W, ROI_W);
    draw_ring(ring_mask_, (float)ROI_R, (float)ROI_R, (float)(R + 18), 2.0f, 235);
    draw_ring(ring_mask_, (float)ROI_R, (float)ROI_R, (float)(R + 24), 1.0f, 100);
    draw_ring(ring_mask_, (float)ROI_R, (float)ROI_R, (float)R_OUTER, 1.0f, 205);
    tick_mask_ = Mask(ROI_W, ROI_W);
    for (int k = 0; k < 120; ++k) {
        float a = 2.0f * kPi * (float)k / 120.0f;
        float r0 = (float)R_TICK;
        float r1 = r0 + ((k % 5 == 0) ? 18.0f : 9.0f);
        float p0x = (float)std::lround(ROI_R + std::sin(a) * r0);
        float p0y = (float)std::lround(ROI_R - std::cos(a) * r0);
        float p1x = (float)std::lround(ROI_R + std::sin(a) * r1);
        float p1y = (float)std::lround(ROI_R - std::cos(a) * r1);
        draw_line(tick_mask_, p0x, p0y, p1x, p1y, k % 5 == 0 ? 235 : 135,
                  k % 5 == 0 ? 2.0f : 1.0f);
    }
    for (int k = 0; k < NBARS; ++k) {
        float a = 2.0f * kPi * (float)k / (float)NBARS;
        bar_sin_[k] = std::sin(a);
        bar_cos_[k] = std::cos(a);
        float wrapped = wrap_pi(a);
        float u = std::fabs(wrapped) / kPi;
        int band = (int)std::lround(u * 63.0f);
        bar_bands_[k] = std::max(0, std::min(63, band));
    }
}

void GlassScene::setup_sphere() {
    disc_base_ = Image(SS, SS);
    disc_matte_.resize((size_t)SS * SS);
    edge_shade_.resize((size_t)SS * SS);
    inner_grad_.resize(SS);

    // Column ramp for the inner plasma.
    const float stops[5] = {0.0f, 0.25f, 0.50f, 0.75f, 1.0f};
    const Rgb cols[5] = {{12, 222, 255}, {44, 150, 255}, {97, 104, 255},
                         {198, 76, 255}, {255, 88, 173}};
    for (int x = 0; x < SS; ++x) {
        float xs = (float)x / (float)(SS - 1);
        int i = 0;
        while (i < 3 && xs > stops[i + 1]) ++i;
        float tt = (xs - stops[i]) / (stops[i + 1] - stops[i]);
        inner_grad_[x] = lerp_rgb(cols[i], cols[i + 1], tt);
    }

    for (int y = 0; y < SS; ++y) {
        for (int x = 0; x < SS; ++x) {
            float lu = (float)(x - R) / (float)R;
            float lv = (float)(y - R) / (float)R;
            float lr = std::sqrt((float)(x - R) * (x - R) + (float)(y - R) * (y - R));
            disc_matte_[(size_t)y * SS + x] = clampf((R - lr + 0.8f) / 1.6f, 0.0f, 1.0f);
            float ring_shade = std::exp(-std::pow((lr - (R - 11.0f)) / 7.0f, 2));
            edge_shade_[(size_t)y * SS + x] = clampf(1.0f - 0.43f * ring_shade, 0.0f, 1.0f);

            float rgb[3] = {0.012f, 0.020f, 0.052f};
            float top = std::exp(-(std::pow((lu + 0.36f) / 0.58f, 2) +
                                   std::pow((lv + 0.42f) / 0.48f, 2)));
            float low = std::exp(-(std::pow((lu - 0.28f) / 0.62f, 2) +
                                   std::pow((lv - 0.45f) / 0.44f, 2)));
            rgb[0] += top * 0.010f + low * 0.120f;
            rgb[1] += top * 0.090f + low * 0.024f;
            rgb[2] += top * 0.135f + low * 0.140f;
            float rr = clampf(lr / (float)R, 0.0f, 1.2f);
            for (int c = 0; c < 3; ++c) {
                rgb[c] *= 1.0f - 0.32f * rr * rr;
                disc_base_.data[((size_t)y * SS + x) * 3 + c] =
                    clamp_round_u8(rgb[c] * 255.0f);
            }
        }
    }

    q_r_.resize((size_t)QS * QS);
    q_th_.resize((size_t)QS * QS);
    for (int y = 0; y < QS; ++y) {
        float qy = ((float)y + 0.5f) / QS * 2.0f - 1.0f;
        for (int x = 0; x < QS; ++x) {
            float qx = ((float)x + 0.5f) / QS * 2.0f - 1.0f;
            q_r_[(size_t)y * QS + x] = std::sqrt(qx * qx + qy * qy);
            q_th_[(size_t)y * QS + x] = std::atan2(qy, qx);
        }
    }

    rim_outline_ = Mask(SS, SS);
    draw_ring(rim_outline_, R, R, R - 1, 2, 255);
    rim_outer_ = Mask(SS, SS);
    draw_ring(rim_outer_, R, R, R + 2, 2, 190);
    Mask rim_glow(SS, SS), rim_soft(SS, SS);
    draw_ring(rim_glow, R, R, R - 1, 4, 255);
    rim_glow_ = blur_mask(rim_glow, 7.0f);
    draw_ring(rim_soft, R, R, R - 2, 8, 255);
    rim_soft_ = blur_mask(rim_soft, 16.0f);

    hl_main_ = Mask(SS, SS);
    hl_flare_ = Mask(SS, SS);
    hl_arc_ = Mask(SS, SS);
    hl_arc_core_ = Mask(SS, SS);
    hl_crescent_ = Mask(SS, SS);
    hl_crescent_core_ = Mask(SS, SS);
    inner_caustic_ = Mask(SS, SS);
    const float ang = -36.0f * kPi / 180.0f;
    const float ca = std::cos(ang), sa = std::sin(ang);
    for (int y = 0; y < SS; ++y) {
        for (int x = 0; x < SS; ++x) {
            float lu = (float)(x - R) / R, lv = (float)(y - R) / R;
            float xu = (lu + 0.34f) * ca + (lv + 0.44f) * sa;
            float yu = -(lu + 0.34f) * sa + (lv + 0.44f) * ca;
            float main = std::exp(-1.65f * (std::pow(xu / 0.270f, 2) +
                                            std::pow(yu / 0.092f, 2)));
            float stripe = std::exp(-1.0f * (std::pow(xu / 0.225f, 2) +
                                             std::pow(yu / 0.030f, 2)));
            float core = std::exp(-1.0f * (std::pow((lu + 0.47f) / 0.060f, 2) +
                                           std::pow((lv + 0.55f) / 0.060f, 2)));
            hl_main_.row(y)[x] = clamp_round_u8((0.62f * main + 0.26f * stripe +
                                                 0.50f * core) * 255.0f);
            float caust = std::exp(-0.5f * (std::pow((lu - 0.25f) / 0.17f, 2) +
                                             std::pow((lv - 0.33f) / 0.11f, 2)));
            inner_caustic_.row(y)[x] = clamp_round_u8(caust * 255.0f);
        }
    }
    {
        int gx = (int)(R - 0.47f * R), gy = (int)(R - 0.55f * R);
        draw_line(hl_flare_, (float)(gx - 32), (float)gy, (float)(gx + 32), (float)gy, 135, 1.0f);
        draw_line(hl_flare_, (float)gx, (float)(gy - 26), (float)gx, (float)(gy + 26), 135, 1.0f);
        hl_flare_ = blur_mask(hl_flare_, 2.0f);
    }
    {
        Mask arc(SS, SS), arc2(SS, SS), crescent(SS, SS), crescent_core(SS, SS);
        draw_arc(arc, R, R, R - 10, 16.0f, 76.0f, 255, 5.0f);
        hl_arc_ = blur_mask(arc, 4.5f);
        draw_arc(arc2, R, R, R - 10, 26.0f, 61.0f, 195, 2.0f);
        hl_arc_core_ = blur_mask(arc2, 1.3f);
        draw_arc(crescent, R, R, R - 17, -171.0f, -123.0f, 255, 6.0f);
        hl_crescent_ = blur_mask(crescent, 2.3f);
        draw_arc(crescent_core, R, R, R - 17, -158.0f, -133.0f, 255, 2.0f);
        hl_crescent_core_ = blur_mask(crescent_core, 0.9f);
    }
}

void GlassScene::setup_events() {
    std::mt19937 rng(9441);
    std::uniform_real_distribution<float> u01(0.0f, 1.0f);
    auto uni = [&](float lo, float hi) { return lo + (hi - lo) * u01(rng); };
    const int n = 42;
    motes_r_.resize(n);
    motes_a_.resize(n);
    motes_w_.resize(n);
    motes_ph_.resize(n);
    motes_rad_.resize(n);
    motes_size_.resize(n);
    for (int i = 0; i < n; ++i) {
        motes_r_[i] = std::sqrt(u01(rng)) * (R - 18);
        motes_a_[i] = uni(0.0f, 2.0f * kPi);
        motes_w_[i] = uni(-0.42f, 0.42f);
        motes_ph_[i] = uni(0.0f, 2.0f * kPi);
        motes_size_[i] = (int)(1 + (int)(u01(rng) * 2.0f));  // 1 or 2
        if (motes_size_[i] > 2) motes_size_[i] = 2;
        motes_rad_[i] = uni(0.35f, 0.95f);
    }
    for (size_t bi = 0; bi < f.beats.size(); ++bi) {
        float beat = f.beats[bi], strength = f.beat_strength[bi];
        int nn = (int)std::lround(8.0f + 12.0f * strength);
        BurstEvent ev;
        ev.beat = beat;
        ev.strength = strength;
        ev.angles.resize(nn);
        ev.radii.resize(nn);
        ev.speeds.resize(nn);
        ev.lives.resize(nn);
        ev.sizes.resize(nn);
        ev.delays.resize(nn);
        for (int i = 0; i < nn; ++i) ev.angles[i] = uni(-kPi, kPi);
        for (int i = 0; i < nn; ++i) ev.radii[i] = uni(R + 24.0f, R + 86.0f);
        for (int i = 0; i < nn; ++i) ev.speeds[i] = uni(85.0f, 380.0f);
        for (int i = 0; i < nn; ++i) ev.lives[i] = uni(0.65f, 1.65f);
        for (int i = 0; i < nn; ++i) ev.sizes[i] = uni(0.8f, 2.8f);
        for (int i = 0; i < nn; ++i) ev.delays[i] = uni(0.0f, 0.05f);
        burst_events_.push_back(std::move(ev));
    }
}

void GlassScene::plasma(float t, int frame, std::vector<uint8_t>& m8,
                        std::vector<uint8_t>& c8) const {
    const float b = f.bass_abs[frame], e = f.energy[frame];
    const float mid = f.mid_abs[frame], on = f.onset_raw[frame];
    const float pulse = beat_pulse(t);
    const float T = t * (0.72f + 0.50f * b + 0.25f * pulse);
    std::vector<uint8_t> ml((size_t)QS * QS), cl((size_t)QS * QS);
    for (int y = 0; y < QS; ++y) {
        for (int x = 0; x < QS; ++x) {
            size_t i = (size_t)y * QS + x;
            float rr = clampf(q_r_[i], 0.0f, 1.0f);
            float th = q_th_[i];
            float rr_p = std::pow(rr + 1e-4f, 0.86f);
            float warp = th + 0.42f * std::sin(2.0f * rr - 0.55f * T) +
                         0.18f * std::sin(4.0f * rr + 0.4f * T);
            float l1 = std::sin(8.6f * rr_p +
                                2.5f * std::sin(2.0f * warp + 0.38f * T) + 0.9f * T);
            float l2 = std::sin(12.2f * rr - 3.0f * warp +
                                1.45f * std::sin(3.0f * warp - 0.45f * T) - 1.25f * T);
            float l3 = std::sin(18.0f * rr + 4.0f * th +
                                1.15f * std::sin(2.3f * th + 0.85f * T) + 1.6f * T);
            float lines = 0.55f * std::exp(-std::pow(l1 / 0.21f, 2)) +
                          0.47f * std::exp(-std::pow(l2 / 0.26f, 2)) +
                          0.18f * std::exp(-std::pow(l3 / 0.34f, 2));
            float core = std::exp(-0.5f * std::pow(rr / 0.22f, 2));
            float a = lines * (0.84f + 0.22f * e + 0.14f * mid) +
                      core * (0.67f + 0.18f * b + 0.22f * pulse);
            a *= clampf((1.0f - rr) / 0.025f, 0.0f, 1.0f);
            a *= 1.0f - 0.42f * std::pow(clampf((rr - 0.80f) / 0.20f, 0.0f, 1.0f), 1.4f);
            a *= 1.02f + 0.12f * on + 0.16f * pulse;
            a = clampf(a, 0.0f, 1.6f);
            ml[i] = clamp_round_u8(a / 1.5f * 255.0f);
            cl[i] = clamp_round_u8(core * 255.0f);
        }
    }
    m8.resize((size_t)SS * SS);
    c8.resize((size_t)SS * SS);
    resize_bilinear_u8(ml.data(), QS, QS, m8.data(), SS, SS);
    resize_bilinear_u8(cl.data(), QS, QS, c8.data(), SS, SS);
}

void GlassScene::draw_shockwaves(Image& frame, float t) const {
    struct Active { float radius, alpha, dt; };
    std::vector<Active> active;
    for (size_t i = 0; i < f.beats.size(); ++i) {
        float dt = t - f.beats[i];
        if (dt < 0.0f || dt > 1.45f) continue;
        float u = dt / 1.45f;
        float radius = 438.0f + 262.0f * std::pow(u, 0.80f);
        float alpha = std::pow(1.0f - u, 2.0f) * f.beat_strength[i] * 0.64f;
        if (alpha > 0.015f) active.push_back({radius, alpha, dt});
    }
    if (active.empty()) return;
    float maxr = 0.0f;
    for (auto& a : active) maxr = std::max(maxr, a.radius);
    maxr += 8.0f;
    int x0 = std::max(0, CX - (int)std::ceil(maxr));
    int x1 = std::min(1920, CX + (int)std::ceil(maxr) + 1);
    int y0 = std::max(0, CY - (int)std::ceil(maxr));
    int y1 = std::min(1080, CY + (int)std::ceil(maxr) + 1);
    int bw = x1 - x0, bh = y1 - y0;
    std::vector<float> acc((size_t)bw * bh, 0.0f);
    for (const auto& a : active) {
        Mask tmp(bw, bh);
        draw_ring(tmp, (float)(CX - x0), (float)(CY - y0),
                  a.radius, a.dt < 0.3f ? 3.0f : 2.0f, 255);
        for (size_t i = 0; i < tmp.data.size(); ++i)
            acc[i] += (float)tmp.data[i] / 255.0f * a.alpha;
    }
    Mask m(bw, bh);
    for (size_t i = 0; i < acc.size(); ++i)
        m.data[i] = clamp_round_u8(acc[i] * 255.0f);
    add_mask(frame, m, x0, y0, 0.58f, 0.32f);
    add_glow_mask(frame, m, x0, y0, 0.42f, 7.0f, 0.10f);
}

void GlassScene::draw_orb(Image& frame, float t, int fi) const {
    const float e = f.energy[fi], b = f.bass_abs[fi];
    const float mid = f.mid_abs[fi];
    const float pulse = beat_pulse(t);
    const int ox0 = CX - ROI_R, oy0 = CY - ROI_R;
    add_mask(frame, halo_back_, ox0, oy0, 0.15f + 0.18f * e + 0.08f * pulse);
    add_mask(frame, halo_wide_, ox0, oy0, 0.15f + 0.18f * e + 0.08f * pulse);
    add_mask(frame, halo_tight_, ox0, oy0, 0.16f + 0.21f * b + 0.17f * pulse);

    const int lx0 = CX - R, ly0 = CY - R;
    // Glass disc: matte, base colour, edge shade.
    for (int y = 0; y < SS; ++y) {
        for (int x = 0; x < SS; ++x) {
            size_t i = (size_t)y * SS + x;
            float m = disc_matte_[i] * 0.72f;
            uint8_t* p = frame.row(ly0 + y) + (size_t)(lx0 + x) * 3;
            const uint8_t* b = disc_base_.data.data() + i * 3;
            for (int c = 0; c < 3; ++c)
                p[c] = clamp_round_u8(p[c] * (1.0f - m) + b[c] * m);
            for (int c = 0; c < 3; ++c)
                p[c] = clamp_round_u8(p[c] * edge_shade_[i]);
        }
    }

    std::vector<uint8_t> pm, cm;
    plasma(t, fi, pm, cm);
    for (int y = 0; y < SS; ++y) {
        for (int x = 0; x < SS; ++x) {
            size_t i = (size_t)y * SS + x;
            float v = (float)pm[i] / 255.0f *
                      (0.88f + 0.17f * e + 0.12f * pulse);
            const Rgb& c = inner_grad_[x];
            uint8_t* p = frame.row(ly0 + y) + (size_t)(lx0 + x) * 3;
            p[0] = (uint8_t)std::min(255, (int)p[0] + (int)std::lround(c.r * v));
            p[1] = (uint8_t)std::min(255, (int)p[1] + (int)std::lround(c.g * v));
            p[2] = (uint8_t)std::min(255, (int)p[2] + (int)std::lround(c.b * v));
        }
    }
    // add_mask expects a Mask; wrap the resized core buffer.
    {
        Mask c(SS, SS);
        c.data = cm;
        add_mask(frame, c, lx0, ly0, 0.42f + 0.20f * e + 0.18f * pulse, 0.62f);
    }
    add_mask(frame, inner_caustic_, lx0, ly0, 0.16f + 0.14f * b + 0.14f * pulse, 0.30f);

    // Bright motes trapped in the sphere.
    Mask mm(SS, SS);
    for (size_t j = 0; j < motes_r_.size(); ++j) {
        float a = motes_a_[j] + motes_w_[j] * t;
        float rad = motes_r_[j];
        float x = (float)R + std::cos(a) * rad;
        float y = (float)R + std::sin(a) * rad;
        float tw = 0.45f + 0.55f * (0.5f + 0.5f * std::sin(t * 1.7f + motes_ph_[j]));
        int val = (int)std::lround(clampf(255.0f * tw * (0.5f + 0.5f * e), 0.0f, 255.0f));
        draw_disc(mm, x, y, (float)motes_size_[j], val);
    }
    add_mask(frame, mm, lx0, ly0, 0.72f, 0.45f);
    add_glow_mask(frame, mm, lx0, ly0, 0.40f, 3.2f, 0.20f);

    // Reflections and rims.
    {
        int sx = (int)std::lround(2.0f * std::sin(0.61f * t));
        int sy = (int)std::lround(1.5f * std::sin(0.83f * t + 0.8f));
        if (sx != 0 || sy != 0) {
            Mask rolled(SS, SS);
            for (int y = 0; y < SS; ++y)
                for (int x = 0; x < SS; ++x) {
                    int yy = (y - sy + SS) % SS;
                    int xx = (x - sx + SS) % SS;
                    rolled.row(y)[x] = hl_main_.row(yy)[xx];
                }
            add_mask(frame, rolled, lx0, ly0, 0.85f + 0.10f * e + 0.14f * pulse, 0.86f);
        } else {
            add_mask(frame, hl_main_, lx0, ly0, 0.85f + 0.10f * e + 0.14f * pulse, 0.86f);
        }
    }
    add_mask(frame, hl_flare_, lx0, ly0, 0.66f + 0.10f * e, 0.90f);
    add_mask(frame, hl_crescent_, lx0, ly0, 0.48f + 0.12f * e + 0.12f * pulse, 0.88f);
    add_mask(frame, hl_crescent_core_, lx0, ly0, 0.58f + 0.10f * pulse, 0.95f);
    add_mask(frame, hl_arc_, lx0, ly0, 0.58f + 0.16f * mid + 0.10f * pulse, 0.68f);
    add_mask(frame, hl_arc_core_, lx0, ly0, 0.66f, 0.86f);
    add_mask(frame, rim_outer_, lx0, ly0, 0.34f + 0.12f * pulse, 0.22f);
    add_mask(frame, rim_outline_, lx0, ly0, 0.86f + 0.16f * pulse, 0.35f);
    add_mask(frame, rim_glow_, lx0, ly0, 0.28f + 0.15f * e + 0.15f * pulse, 0.15f);
    add_mask(frame, rim_soft_, lx0, ly0, 0.18f + 0.11f * e + 0.10f * pulse, 0.12f);

    add_mask(frame, ring_mask_, ox0, oy0, 0.48f + 0.15f * e, 0.20f);
    add_mask(frame, tick_mask_, ox0, oy0, 0.66f + 0.15f * pulse, 0.18f);

    // Radial spectrum crown.
    Mask bar_mask(ROI_W, ROI_W), tip_mask(ROI_W, ROI_W);
    for (int k = 0; k < NBARS; ++k) {
        float val = f.v64[(size_t)bar_bands_[k] * f.n_frames + fi];
        float vis = std::pow(clampf((val - 0.12f) / 0.80f, 0.0f, 1.0f), 0.90f);
        float length = 6.0f + R_BAR_MAX * vis + 9.0f * pulse;
        float dx = bar_sin_[k], dy = -bar_cos_[k];
        float r1 = (float)R_BAR_START;
        float r2 = r1 + length;
        float p1x = (float)std::lround(ROI_R + dx * r1);
        float p1y = (float)std::lround(ROI_R + dy * r1);
        float p2x = (float)std::lround(ROI_R + dx * r2);
        float p2y = (float)std::lround(ROI_R + dy * r2);
        draw_line(bar_mask, p1x, p1y, p2x, p2y, 255, 5.0f);
        draw_disc(bar_mask, p2x, p2y, 2.0f, 255);
        draw_disc(tip_mask, p2x, p2y, 3.0f, 255);
    }
    add_glow_mask(frame, bar_mask, ox0, oy0, 0.62f + 0.20f * e, 11.0f, 0.05f);
    add_mask(frame, bar_mask, ox0, oy0, 0.96f, 0.02f);
    add_mask(frame, tip_mask, ox0, oy0, 0.96f, 0.62f);

    // Rotating arcs + orbiting glint.
    Mask dyn(ROI_W, ROI_W);
    for (int k = 0; k < 3; ++k) {
        float start = std::fmod(t * 14.0f + (float)k * 120.0f, 360.0f);
        draw_arc(dyn, ROI_R, ROI_R, (float)R_ARC, start, start + 25.0f, 255, 4.0f);
        draw_arc(dyn, ROI_R, ROI_R, (float)(R_ARC + 7), start + 43.0f,
                 start + 55.0f, 160, 2.0f);
    }
    float oa = std::fmod(t * 0.86f - 0.75f, 2.0f * kPi);
    if (oa < 0.0f) oa += 2.0f * kPi;
    float opx = (float)std::lround(ROI_R + std::sin(oa) * R_ARC);
    float opy = (float)std::lround(ROI_R - std::cos(oa) * R_ARC);
    draw_disc(dyn, opx, opy, 5.0f, 255);
    draw_ring(dyn, opx, opy, 10.0f, 1.0f, 125);
    add_mask(frame, dyn, ox0, oy0, 0.72f + 0.15f * pulse, 0.30f);
    add_glow_mask(frame, dyn, ox0, oy0, 0.40f, 5.5f, 0.15f);
}

void GlassScene::draw_particles(Image& frame, float t) const {
    Mask mask(1920, 1080);
    bool any_on = false;
    for (const auto& ev : burst_events_) {
        float dt = t - ev.beat;
        if (dt <= 0.0f || dt > 1.80f) continue;
        for (size_t j = 0; j < ev.angles.size(); ++j) {
            float d = dt - ev.delays[j];
            if (d <= 0.0f || d >= ev.lives[j]) continue;
            float prog = d / ev.lives[j];
            float a = ev.angles[j], v = ev.speeds[j], r0 = ev.radii[j];
            float x0 = CX + std::cos(a) * r0, y0 = CY + std::sin(a) * r0;
            float x = x0 + std::cos(a) * v * d;
            float y = y0 + std::sin(a) * v * d + 45.0f * d * d;
            float dp = std::max(0.0f, d - 0.035f);
            float xp = x0 + std::cos(a) * v * dp;
            float yp = y0 + std::sin(a) * v * dp + 45.0f * dp * dp;
            float alpha = std::pow(1.0f - prog, 1.5f) * ev.strength;
            if (alpha < 0.04f || x < 2 || x >= 1918 || y < 2 || y >= 1078) continue;
            int size = std::max(1, (int)std::lround(ev.sizes[j] * (1.0f - 0.45f * prog)));
            int val = (int)std::lround(clampf(alpha * 255.0f, 0.0f, 255.0f));
            draw_line(mask, xp, yp, x, y, (int)std::lround(val * 0.62f), (float)size);
            draw_disc(mask, x, y, (float)size, val);
            any_on = true;
        }
    }
    if (!any_on) return;
    add_mask(frame, mask, 0, 0, 0.92f, 0.24f);
    add_glow_mask(frame, mask, 0, 0, 0.72f, 5.5f, 0.08f);
}

void GlassScene::camera_kick(Image& frame, float t, int fi) const {
    const float pulse = beat_pulse(t);
    const float bass = f.bass_abs[fi];
    const float zoom = 1.015f + 0.008f * bass + 0.022f * pulse;
    const float angle = 0.16f * std::sin(0.53f * t + 0.5f) * kPi / 180.0f;
    const float dx = 3.5f * std::sin(1.1f * t) + 7.0f * pulse * std::sin(6.1f * t + 0.4f);
    const float dy = 2.5f * std::sin(1.4f * t + 1.1f) + 5.0f * pulse * std::sin(7.2f * t + 1.2f);
    float ca = zoom * std::cos(angle), sa = zoom * std::sin(angle);
    float m[6] = {ca, sa, (1.0f - ca) * 960.0f - sa * 540.0f + dx,
                  -sa, ca, sa * 960.0f + (1.0f - ca) * 540.0f + dy};
    Image out(1920, 1080);
    warp_affine_reflect(frame, out, m);
    frame = std::move(out);
}

void GlassScene::render(int frame_index, Image& out) {
    int fi = std::max(0, std::min(f.n_frames - 1, frame_index));
    float t = (float)fi / 30.0f;
    const float e = f.energy[fi], b = f.bass_abs[fi], mid = f.mid_abs[fi],
                high = f.high[fi], pulse = beat_pulse(t);
    out = bg_;
    add_weighted(out, amb_left_, 0.12f + 0.19f * e);
    add_weighted(out, amb_right_, 0.10f + 0.18f * mid);
    add_weighted(out, amb_core_, 0.09f + 0.16f * b + 0.15f * pulse);
    add_weighted(out, amb_floor_, 0.05f + 0.12f * b + 0.15f * pulse);
    float w0 = 0.52f + 0.22f * std::sin(2.0f * kPi * 0.08f * t + 0.3f) + 0.10f * high;
    float w1 = 0.50f + 0.22f * std::sin(2.0f * kPi * 0.055f * t + 1.9f) + 0.10f * e;
    add_weighted(out, dust_layers_[0], w0);
    add_weighted(out, dust_layers_[1], w1);
    draw_shockwaves(out, t);
    draw_orb(out, t, fi);
    draw_particles(out, t);
    multiply_image(out, vignette_);
    add_grain(out, fi, 0.016f);
    camera_kick(out, t, fi);
    finish_fades(out, t);
}

}  // namespace mv
