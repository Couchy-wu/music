#ifndef MUSICVIZ_IMAGE_H
#define MUSICVIZ_IMAGE_H

#include <array>
#include <cstdint>
#include <vector>

namespace mv {

struct Rgb {
    float r = 0.0f;
    float g = 0.0f;
    float b = 0.0f;
};

struct Blob {
    Rgb color;
    float cx, cy, sx, sy, strength;
};

struct Image {
    int w = 0;
    int h = 0;
    std::vector<uint8_t> data;

    Image() = default;
    Image(int width, int height) : w(width), h(height), data((size_t)width * height * 3, 0) {}

    inline uint8_t* row(int y) { return data.data() + (size_t)y * w * 3; }
    inline const uint8_t* row(int y) const { return data.data() + (size_t)y * w * 3; }
};

struct Mask {
    int w = 0;
    int h = 0;
    std::vector<uint8_t> data;

    Mask() = default;
    Mask(int width, int height) : w(width), h(height), data((size_t)width * height, 0) {}

    inline uint8_t* row(int y) { return data.data() + (size_t)y * w; }
    inline const uint8_t* row(int y) const { return data.data() + (size_t)y * w; }
};

float clampf(float x, float lo, float hi);
float smoothstep01(float x);
float wrap_pi(float a);
Rgb lerp_rgb(const Rgb& a, const Rgb& b, float t);
uint8_t clamp_round_u8(float x);

// The seven-stop cyan→violet→pink→gold palette, 1920 RGB entries in 0..255.
const std::vector<Rgb>& palette();

Image build_base_gradient(const std::vector<float>& stops_v,
                          const std::vector<Rgb>& stops_rgb,
                          const std::vector<Blob>& blobs,
                          uint32_t seed = 809);
Image make_gaussian_color_mask(const Rgb& color, float cx, float cy,
                               float sx, float sy, float strength);
Image make_vignette(float strength = 0.48f, float inner = 0.45f,
                    float outer = 0.93f);

void add_weighted(Image& dst, const Image& layer, float alpha);
void multiply_image(Image& dst, const Image& factor);

// Add a single-channel mask, tinted by the horizontal palette.  x0/y0 are
// global destination coordinates (used for the palette's x position).
void add_mask(Image& dst, const Mask& mask, int x0, int y0, float gain,
              float white = 0.0f);
void add_glow_mask(Image& dst, const Mask& mask, int x0, int y0, float gain,
                   float sigma, float white = 0.0f);

void resize_bilinear_u8(const uint8_t* src, int sw, int sh, uint8_t* dst,
                        int dw, int dh);
void resize_bilinear_f32(const float* src, int sw, int sh, float* dst,
                         int dw, int dh);

// Approximate Gaussian blur: exact separable kernel for small sigmas, three
// box passes (O(N)) for larger ones.  Borders are clamped.
void blur_f32(const float* src, int w, int h, float sigma, float* dst);
Mask blur_mask(const Mask& mask, float sigma);

// Antialiased 8-bit mask drawing.  Values are combined with max(), matching
// the "draw shapes into an initially empty mask" use in the reference.
void draw_line(Mask& m, float x0, float y0, float x1, float y1, int value,
               float thickness);
void draw_disc(Mask& m, float cx, float cy, float radius, int value);
void draw_ring(Mask& m, float cx, float cy, float radius, float thickness,
               int value);
void draw_arc(Mask& m, float cx, float cy, float radius, float a0_deg,
              float a1_deg, int value, float thickness);
void draw_line_rgb(Image& img, float x0, float y0, float x1, float y1,
                   const Rgb& color, float thickness);
void draw_disc_rgb(Image& img, float cx, float cy, float radius,
                   const Rgb& color);

}  // namespace mv

#endif
