#include "image.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <random>

#if defined(__ARM_NEON)
#include <arm_neon.h>
#endif

namespace mv {

float clampf(float x, float lo, float hi) {
    return x < lo ? lo : (x > hi ? hi : x);
}

float smoothstep01(float x) {
    x = clampf(x, 0.0f, 1.0f);
    return x * x * (3.0f - 2.0f * x);
}

float wrap_pi(float a) {
    constexpr float kPi = 3.14159265358979323846f;
    a = std::fmod(a + kPi, 2.0f * kPi);
    if (a < 0.0f) a += 2.0f * kPi;
    return a - kPi;
}

Rgb lerp_rgb(const Rgb& a, const Rgb& b, float t) {
    return {a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t,
            a.b + (b.b - a.b) * t};
}

uint8_t clamp_round_u8(float x) {
    if (x <= 0.0f) return 0;
    if (x >= 255.0f) return 255;
    return (uint8_t)std::lround(x);
}

const std::vector<Rgb>& palette() {
    static const std::vector<Rgb> p = [] {
        static const float sv[] = {0.0f, 0.18f, 0.39f, 0.56f, 0.72f, 0.87f, 1.0f};
        static const float sr[] = {8, 20, 74, 164, 246, 255, 255};
        static const float sg[] = {188, 232, 157, 104, 84, 102, 186};
        static const float sb[] = {242, 226, 255, 255, 198, 150, 98};
        std::vector<Rgb> out(1920);
        for (int x = 0; x < 1920; ++x) {
            float u = (float)x / 1919.0f;
            float r = 0, g = 0, b = 0;
            for (int i = 0; i < 6; ++i) {
                if (u >= sv[i] && u <= sv[i + 1]) {
                    float t = (u - sv[i]) / (sv[i + 1] - sv[i]);
                    r = sr[i] + (sr[i + 1] - sr[i]) * t;
                    g = sg[i] + (sg[i + 1] - sg[i]) * t;
                    b = sb[i] + (sb[i + 1] - sb[i]) * t;
                    break;
                }
            }
            out[x] = {r, g, b};
        }
        return out;
    }();
    return p;
}

static float interp_stops(float v, const std::vector<float>& sv,
                          const std::vector<float>& sc) {
    const int n = (int)sv.size();
    if (v <= sv.front()) return sc.front();
    if (v >= sv.back()) return sc.back();
    for (int i = 0; i + 1 < n; ++i) {
        if (v >= sv[i] && v <= sv[i + 1]) {
            float t = (v - sv[i]) / (sv[i + 1] - sv[i]);
            return sc[i] + (sc[i + 1] - sc[i]) * t;
        }
    }
    return sc.back();
}

static float sample_bilinear_f32(const float* src, int sw, int sh, float x,
                                 float y) {
    x = clampf(x, 0.0f, (float)(sw - 1));
    y = clampf(y, 0.0f, (float)(sh - 1));
    int x0 = (int)std::floor(x), y0 = (int)std::floor(y);
    int x1 = std::min(x0 + 1, sw - 1), y1 = std::min(y0 + 1, sh - 1);
    float fx = x - x0, fy = y - y0;
    float a = src[(size_t)y0 * sw + x0], b = src[(size_t)y0 * sw + x1];
    float c = src[(size_t)y1 * sw + x0], d = src[(size_t)y1 * sw + x1];
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy;
}

Image build_base_gradient(const std::vector<float>& stops_v,
                          const std::vector<Rgb>& stops_rgb,
                          const std::vector<Blob>& blobs, uint32_t seed) {
    const int W = 1920, H = 1080;
    Image out(W, H);
    std::vector<float> sr(stops_rgb.size()), sg(stops_rgb.size()),
        sb(stops_rgb.size());
    for (size_t i = 0; i < stops_rgb.size(); ++i) {
        sr[i] = stops_rgb[i].r;
        sg[i] = stops_rgb[i].g;
        sb[i] = stops_rgb[i].b;
    }
    std::mt19937 rng(seed);
    std::uniform_real_distribution<float> uni(0.0f, 1.0f);
    std::vector<float> low(13 * 23), mid(51 * 87);
    for (float& x : low) x = uni(rng);
    for (float& x : mid) x = uni(rng);

    for (int y = 0; y < H; ++y) {
        float v = (float)y / (float)(H - 1);
        float r = interp_stops(v, stops_v, sr);
        float g = interp_stops(v, stops_v, sg);
        float b = interp_stops(v, stops_v, sb);
        float low_y = v * 12.0f, mid_y = v * 50.0f;
        for (int x = 0; x < W; ++x) {
            float u = (float)x / (float)(W - 1);
            float rr = r, gg = g, bb = b;
            for (const Blob& bl : blobs) {
                float dx = (u - bl.cx) / bl.sx, dy = (v - bl.cy) / bl.sy;
                float w = std::exp(-0.5f * (dx * dx + dy * dy)) * bl.strength;
                rr += w * bl.color.r;
                gg += w * bl.color.g;
                bb += w * bl.color.b;
            }
            float l = sample_bilinear_f32(low.data(), 23, 13, u * 22.0f, low_y);
            float m = sample_bilinear_f32(mid.data(), 87, 51, u * 86.0f, mid_y);
            float mod = 0.89f + 0.15f * l + 0.04f * m;
            uint8_t* p = out.row(y) + (size_t)x * 3;
            p[0] = clamp_round_u8(rr * mod * 255.0f);
            p[1] = clamp_round_u8(gg * mod * 255.0f);
            p[2] = clamp_round_u8(bb * mod * 255.0f);
        }
    }
    return out;
}

Image make_gaussian_color_mask(const Rgb& color, float cx, float cy, float sx,
                               float sy, float strength) {
    Image out(1920, 1080);
    for (int y = 0; y < 1080; ++y) {
        float v = (float)y / 1079.0f;
        float dy = (v - cy) / sy;
        for (int x = 0; x < 1920; ++x) {
            float u = (float)x / 1919.0f;
            float dx = (u - cx) / sx;
            float g = std::exp(-0.5f * (dx * dx + dy * dy)) * strength;
            uint8_t* p = out.row(y) + (size_t)x * 3;
            p[0] = clamp_round_u8(g * color.r * 255.0f);
            p[1] = clamp_round_u8(g * color.g * 255.0f);
            p[2] = clamp_round_u8(g * color.b * 255.0f);
        }
    }
    return out;
}

Image make_vignette(float strength, float inner, float outer) {
    Image out(1920, 1080);
    for (int y = 0; y < 1080; ++y) {
        float v = (float)y / 1079.0f;
        for (int x = 0; x < 1920; ++x) {
            float u = (float)x / 1919.0f;
            float dx = (u - 0.5f) * 1.06f, dy = (v - 0.5f);
            float r = std::sqrt(dx * dx + dy * dy);
            float t = clampf((r - inner) / (outer - inner), 0.0f, 1.0f);
            float f = clampf(1.0f - strength * std::pow(t, 1.55f), 0.0f, 1.0f);
            uint8_t b = clamp_round_u8(f * 255.0f);
            uint8_t* p = out.row(y) + (size_t)x * 3;
            p[0] = p[1] = p[2] = b;
        }
    }
    return out;
}

void add_weighted(Image& dst, const Image& layer, float alpha) {
    const size_t n = dst.data.size();
#if defined(__ARM_NEON)
    // U8→U16→U32 widening multiply, then a single saturating narrow.
    // This is the heaviest full-frame operation in both scenes (ambient +
    // dust layers), and keeps the hot loop at 16 bytes per iteration.
    if (alpha > 0.0f) {
        const uint16_t scale = (uint16_t)std::lround(alpha * 256.0f);
        uint16x8_t vscale = vdupq_n_u16(scale);
        size_t i = 0;
        for (; i + 8 <= n; i += 8) {
            uint8x8_t a = vld1_u8(dst.data.data() + i);
            uint8x8_t b = vld1_u8(layer.data.data() + i);
            uint16x8_t a16 = vmovl_u8(a);
            uint16x8_t b16 = vmovl_u8(b);
            uint32x4_t lo = vmull_u16(vget_low_u16(b16), vget_low_u16(vscale));
            uint32x4_t hi = vmull_high_u16(b16, vscale);
            uint16x8_t scaled = vcombine_u16(vrshrn_n_u32(lo, 8),
                                             vrshrn_n_u32(hi, 8));
            uint16x8_t sum = vaddq_u16(a16, scaled);
            vst1_u8(dst.data.data() + i, vqmovn_u16(sum));
        }
        for (; i < n; ++i) {
            int v = (int)dst.data[i] + (int)std::lround((float)layer.data[i] * alpha);
            dst.data[i] = (uint8_t)std::min(255, std::max(0, v));
        }
        return;
    }
#endif
    for (size_t i = 0; i < n; ++i) {
        int v = (int)dst.data[i] + (int)std::lround((float)layer.data[i] * alpha);
        dst.data[i] = (uint8_t)std::min(255, std::max(0, v));
    }
}

void multiply_image(Image& dst, const Image& factor) {
    const size_t n = dst.data.size();
    for (size_t i = 0; i < n; ++i) {
        dst.data[i] = (uint8_t)std::min(
            255, (int)std::lround((float)dst.data[i] * factor.data[i] / 255.0f));
    }
}

void add_mask(Image& dst, const Mask& mask, int x0, int y0, float gain,
              float white) {
    if (gain <= 0.0f || mask.w <= 0 || mask.h <= 0) return;
    const auto& pal = palette();
    const int dw = dst.w, dh = dst.h;
    for (int y = 0; y < mask.h; ++y) {
        int gy = y0 + y;
        if (gy < 0 || gy >= dh) continue;
        const uint8_t* m = mask.row(y);
        uint8_t* d = dst.row(gy);
        for (int x = 0; x < mask.w; ++x) {
            int mval = m[x];
            if (!mval) continue;
            int gx = x0 + x;
            if (gx < 0 || gx >= dw) continue;
            int pi = (int)((long long)gx * (int)pal.size() / dw);
            pi = std::min((int)pal.size() - 1, std::max(0, pi));
            const Rgb& c = pal[pi];
            float wf = mval * gain / 255.0f;
            float cr = (c.r * (1.0f - white) + 255.0f * white) * wf;
            float cg = (c.g * (1.0f - white) + 255.0f * white) * wf;
            float cb = (c.b * (1.0f - white) + 255.0f * white) * wf;
            d[(size_t)gx * 3 + 0] =
                (uint8_t)std::min(255, (int)d[(size_t)gx * 3 + 0] + (int)std::lround(cr));
            d[(size_t)gx * 3 + 1] =
                (uint8_t)std::min(255, (int)d[(size_t)gx * 3 + 1] + (int)std::lround(cg));
            d[(size_t)gx * 3 + 2] =
                (uint8_t)std::min(255, (int)d[(size_t)gx * 3 + 2] + (int)std::lround(cb));
        }
    }
}

void add_glow_mask(Image& dst, const Mask& mask, int x0, int y0, float gain,
                   float sigma, float white) {
    if (gain <= 0.0f) return;
    Mask blurred = blur_mask(mask, sigma);
    add_mask(dst, blurred, x0, y0, gain, white);
}

void resize_bilinear_u8(const uint8_t* src, int sw, int sh, uint8_t* dst,
                        int dw, int dh) {
    for (int y = 0; y < dh; ++y) {
        float sy = ((float)y + 0.5f) * (float)sh / (float)dh - 0.5f;
        sy = clampf(sy, 0.0f, (float)(sh - 1));
        int y0 = (int)std::floor(sy), y1 = std::min(y0 + 1, sh - 1);
        float fy = sy - (float)y0;
        for (int x = 0; x < dw; ++x) {
            float sx = ((float)x + 0.5f) * (float)sw / (float)dw - 0.5f;
            sx = clampf(sx, 0.0f, (float)(sw - 1));
            int x0 = (int)std::floor(sx), x1 = std::min(x0 + 1, sw - 1);
            float fx = sx - (float)x0;
            float a = src[(size_t)y0 * sw + x0];
            float b = src[(size_t)y0 * sw + x1];
            float c = src[(size_t)y1 * sw + x0];
            float d = src[(size_t)y1 * sw + x1];
            float val = (a + (b - a) * fx) * (1 - fy) +
                        (c + (d - c) * fx) * fy;
            dst[(size_t)y * dw + x] = clamp_round_u8(val);
        }
    }
}

void resize_bilinear_f32(const float* src, int sw, int sh, float* dst,
                         int dw, int dh) {
    for (int y = 0; y < dh; ++y) {
        float sy = ((float)y + 0.5f) * (float)sh / (float)dh - 0.5f;
        sy = clampf(sy, 0.0f, (float)(sh - 1));
        int y0 = (int)std::floor(sy), y1 = std::min(y0 + 1, sh - 1);
        float fy = sy - (float)y0;
        for (int x = 0; x < dw; ++x) {
            float sx = ((float)x + 0.5f) * (float)sw / (float)dw - 0.5f;
            sx = clampf(sx, 0.0f, (float)(sw - 1));
            int x0 = (int)std::floor(sx), x1 = std::min(x0 + 1, sw - 1);
            float fx = sx - (float)x0;
            float a = src[(size_t)y0 * sw + x0];
            float b = src[(size_t)y0 * sw + x1];
            float c = src[(size_t)y1 * sw + x0];
            float d = src[(size_t)y1 * sw + x1];
            dst[(size_t)y * dw + x] =
                (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy;
        }
    }
}

static void gaussian_kernel(float sigma, std::vector<float>& kernel) {
    int r = std::max(1, (int)std::ceil(3.0f * sigma));
    kernel.resize(2 * r + 1);
    float sum = 0.0f;
    for (int i = -r; i <= r; ++i) {
        float v = std::exp(-0.5f * (float)(i * i) / (sigma * sigma));
        kernel[(size_t)(i + r)] = v;
        sum += v;
    }
    for (float& v : kernel) v /= sum;
}

static void box_blur_h(const std::vector<float>& src, std::vector<float>& dst,
                       int w, int h, int radius) {
    const float inv = 1.0f / (float)(2 * radius + 1);
    for (int y = 0; y < h; ++y) {
        const float* s = src.data() + (size_t)y * w;
        float* d = dst.data() + (size_t)y * w;
        float sum = 0.0f;
        for (int i = -radius; i <= radius; ++i) {
            int xx = std::min(w - 1, std::max(0, i));
            sum += s[xx];
        }
        for (int x = 0; x < w; ++x) {
            d[x] = sum * inv;
            int addx = std::min(w - 1, x + radius + 1);
            int subx = std::max(0, x - radius);
            sum += s[addx] - s[subx];
        }
    }
}

static void box_blur_v(const std::vector<float>& src, std::vector<float>& dst,
                       int w, int h, int radius) {
    const float inv = 1.0f / (float)(2 * radius + 1);
    for (int x = 0; x < w; ++x) {
        float sum = 0.0f;
        for (int i = -radius; i <= radius; ++i) {
            int yy = std::min(h - 1, std::max(0, i));
            sum += src[(size_t)yy * w + x];
        }
        for (int y = 0; y < h; ++y) {
            dst[(size_t)y * w + x] = sum * inv;
            int addy = std::min(h - 1, y + radius + 1);
            int suby = std::max(0, y - radius);
            sum += src[(size_t)addy * w + x] -
                   src[(size_t)suby * w + x];
        }
    }
}

static void gaussian_blur_small(const float* src, int w, int h, float sigma,
                                std::vector<float>& out) {
    std::vector<float> kernel;
    gaussian_kernel(sigma, kernel);
    const int r = (int)(kernel.size() / 2);
    std::vector<float> tmp((size_t)w * h);
    out.assign((size_t)w * h, 0.0f);
    for (int y = 0; y < h; ++y) {
        const float* s = src + (size_t)y * w;
        float* t = tmp.data() + (size_t)y * w;
        for (int x = 0; x < w; ++x) {
            float sum = 0.0f;
            for (int j = -r; j <= r; ++j) {
                int xx = std::min(w - 1, std::max(0, x + j));
                sum += s[xx] * kernel[j + r];
            }
            t[x] = sum;
        }
    }
    for (int y = 0; y < h; ++y) {
        float* d = out.data() + (size_t)y * w;
        for (int x = 0; x < w; ++x) {
            float sum = 0.0f;
            for (int j = -r; j <= r; ++j) {
                int yy = std::min(h - 1, std::max(0, y + j));
                sum += tmp[(size_t)yy * w + x] * kernel[j + r];
            }
            d[x] = sum;
        }
    }
}

void blur_f32(const float* src, int w, int h, float sigma, float* dst) {
    const size_t n = (size_t)w * h;
    if (sigma < 0.25f || w <= 0 || h <= 0) {
        std::copy(src, src + n, dst);
        return;
    }
    std::vector<float> out;
    if (sigma <= 3.5f) {
        gaussian_blur_small(src, w, h, sigma, out);
    } else {
        float wIdeal = std::sqrt(12.0f * sigma * sigma / 3.0f + 1.0f);
        int wl = (int)std::floor(wIdeal);
        if ((wl & 1) == 0) --wl;
        if (wl < 1) wl = 1;
        int wu = wl + 2;
        float mIdeal = (12.0f * sigma * sigma - 3.0f * wl * wl -
                        4.0f * 3.0f * wl - 3.0f * 3.0f) /
                       (float)(-4 * wl - 4);
        int m = (int)std::lround(mIdeal);
        m = std::max(0, std::min(3, m));
        std::vector<float> a(src, src + n), b(n), c(n);
        std::vector<float>* in = &a;
        std::vector<float>* outv = &b;
        for (int pass = 0; pass < 3; ++pass) {
            int window = pass < m ? wl : wu;
            int radius = std::max(0, (window - 1) / 2);
            if (radius == 0) continue;
            box_blur_h(*in, c, w, h, radius);
            box_blur_v(c, *outv, w, h, radius);
            std::swap(in, outv);
        }
        out = *in;
    }
    std::copy(out.begin(), out.end(), dst);
}

Mask blur_mask(const Mask& mask, float sigma) {
    Mask out(mask.w, mask.h);
    if (mask.w <= 0 || mask.h <= 0) return out;
    std::vector<float> src((size_t)mask.w * mask.h);
    std::vector<float> dst((size_t)mask.w * mask.h);
    for (size_t i = 0; i < src.size(); ++i) src[i] = (float)mask.data[i];
    blur_f32(src.data(), mask.w, mask.h, sigma, dst.data());
    for (size_t i = 0; i < dst.size(); ++i) out.data[i] = clamp_round_u8(dst[i]);
    return out;
}

static inline float segment_distance(float px, float py, float x0, float y0,
                                     float x1, float y1) {
    float dx = x1 - x0, dy = y1 - y0;
    float len2 = dx * dx + dy * dy;
    float t = len2 > 1e-12f ? ((px - x0) * dx + (py - y0) * dy) / len2 : 0.0f;
    t = clampf(t, 0.0f, 1.0f);
    float qx = x0 + t * dx, qy = y0 + t * dy;
    float ex = px - qx, ey = py - qy;
    return std::sqrt(ex * ex + ey * ey);
}

void draw_line(Mask& m, float x0, float y0, float x1, float y1, int value,
               float thickness) {
    float half = thickness * 0.5f;
    int bx0 = (int)std::floor(std::min(x0, x1) - half - 2.0f);
    int bx1 = (int)std::ceil(std::max(x0, x1) + half + 2.0f);
    int by0 = (int)std::floor(std::min(y0, y1) - half - 2.0f);
    int by1 = (int)std::ceil(std::max(y0, y1) + half + 2.0f);
    bx0 = std::max(0, bx0);
    by0 = std::max(0, by0);
    bx1 = std::min(m.w - 1, bx1);
    by1 = std::min(m.h - 1, by1);
    for (int y = by0; y <= by1; ++y) {
        for (int x = bx0; x <= bx1; ++x) {
            float d = segment_distance((float)x, (float)y, x0, y0, x1, y1);
            float cov = clampf(half + 0.5f - d, 0.0f, 1.0f);
            if (cov <= 0.0f) continue;
            int v = (int)std::lround(value * cov);
            uint8_t& q = m.row(y)[x];
            if (v > q) q = (uint8_t)v;
        }
    }
}

void draw_disc(Mask& m, float cx, float cy, float radius, int value) {
    int bx0 = std::max(0, (int)std::floor(cx - radius - 2.0f));
    int bx1 = std::min(m.w - 1, (int)std::ceil(cx + radius + 2.0f));
    int by0 = std::max(0, (int)std::floor(cy - radius - 2.0f));
    int by1 = std::min(m.h - 1, (int)std::ceil(cy + radius + 2.0f));
    for (int y = by0; y <= by1; ++y) {
        for (int x = bx0; x <= bx1; ++x) {
            float dx = (float)x - cx, dy = (float)y - cy;
            float d = std::sqrt(dx * dx + dy * dy);
            float cov = clampf(radius + 0.5f - d, 0.0f, 1.0f);
            if (cov <= 0.0f) continue;
            int v = (int)std::lround(value * cov);
            uint8_t& q = m.row(y)[x];
            if (v > q) q = (uint8_t)v;
        }
    }
}

void draw_ring(Mask& m, float cx, float cy, float radius, float thickness,
               int value) {
    int bx0 = std::max(0, (int)std::floor(cx - radius - thickness - 2.0f));
    int bx1 = std::min(m.w - 1, (int)std::ceil(cx + radius + thickness + 2.0f));
    int by0 = std::max(0, (int)std::floor(cy - radius - thickness - 2.0f));
    int by1 = std::min(m.h - 1, (int)std::ceil(cy + radius + thickness + 2.0f));
    for (int y = by0; y <= by1; ++y) {
        for (int x = bx0; x <= bx1; ++x) {
            float dx = (float)x - cx, dy = (float)y - cy;
            float d = std::sqrt(dx * dx + dy * dy);
            float cov = clampf(thickness * 0.5f + 0.5f - std::fabs(d - radius),
                               0.0f, 1.0f);
            if (cov <= 0.0f) continue;
            int v = (int)std::lround(value * cov);
            uint8_t& q = m.row(y)[x];
            if (v > q) q = (uint8_t)v;
        }
    }
}

void draw_arc(Mask& m, float cx, float cy, float radius, float a0_deg,
              float a1_deg, int value, float thickness) {
    constexpr float kDeg = 3.14159265358979323846f / 180.0f;
    float span = a1_deg - a0_deg;
    int n = std::max(1, (int)std::ceil(std::fabs(span) / 2.0f));
    float px = cx + std::cos(a0_deg * kDeg) * radius;
    float py = cy + std::sin(a0_deg * kDeg) * radius;
    for (int i = 1; i <= n; ++i) {
        float a = (a0_deg + span * (float)i / (float)n) * kDeg;
        float nx = cx + std::cos(a) * radius;
        float ny = cy + std::sin(a) * radius;
        draw_line(m, px, py, nx, ny, value, thickness);
        px = nx;
        py = ny;
    }
}

void draw_line_rgb(Image& img, float x0, float y0, float x1, float y1,
                   const Rgb& color, float thickness) {
    float half = thickness * 0.5f;
    int bx0 = std::max(0, (int)std::floor(std::min(x0, x1) - half - 2.0f));
    int bx1 = std::min(img.w - 1, (int)std::ceil(std::max(x0, x1) + half + 2.0f));
    int by0 = std::max(0, (int)std::floor(std::min(y0, y1) - half - 2.0f));
    int by1 = std::min(img.h - 1, (int)std::ceil(std::max(y0, y1) + half + 2.0f));
    for (int y = by0; y <= by1; ++y) {
        for (int x = bx0; x <= bx1; ++x) {
            float d = segment_distance((float)x, (float)y, x0, y0, x1, y1);
            float cov = clampf(half + 0.5f - d, 0.0f, 1.0f);
            if (cov <= 0.0f) continue;
            uint8_t* p = img.row(y) + (size_t)x * 3;
            uint8_t nr = (uint8_t)std::lround(p[0] * (1 - cov) + color.r * cov);
            uint8_t ng = (uint8_t)std::lround(p[1] * (1 - cov) + color.g * cov);
            uint8_t nb = (uint8_t)std::lround(p[2] * (1 - cov) + color.b * cov);
            p[0] = nr;
            p[1] = ng;
            p[2] = nb;
        }
    }
}

void draw_disc_rgb(Image& img, float cx, float cy, float radius,
                   const Rgb& color) {
    int bx0 = std::max(0, (int)std::floor(cx - radius - 2.0f));
    int bx1 = std::min(img.w - 1, (int)std::ceil(cx + radius + 2.0f));
    int by0 = std::max(0, (int)std::floor(cy - radius - 2.0f));
    int by1 = std::min(img.h - 1, (int)std::ceil(cy + radius + 2.0f));
    for (int y = by0; y <= by1; ++y) {
        for (int x = bx0; x <= bx1; ++x) {
            float dx = (float)x - cx, dy = (float)y - cy;
            float d = std::sqrt(dx * dx + dy * dy);
            float cov = clampf(radius + 0.5f - d, 0.0f, 1.0f);
            if (cov <= 0.0f) continue;
            uint8_t* p = img.row(y) + (size_t)x * 3;
            p[0] = (uint8_t)std::lround(p[0] * (1 - cov) + color.r * cov);
            p[1] = (uint8_t)std::lround(p[1] * (1 - cov) + color.g * cov);
            p[2] = (uint8_t)std::lround(p[2] * (1 - cov) + color.b * cov);
        }
    }
}

}  // namespace mv
