#ifndef MUSICVIZ_SCENE_GLASS_H
#define MUSICVIZ_SCENE_GLASS_H

#include "scene.h"

#include <array>
#include <vector>

namespace mv {

class GlassScene : public Scene {
public:
    explicit GlassScene(const AudioFeatures& features);
    void render(int frame, Image& out) override;
    const char* name() const override { return "glass_orb"; }

private:
    static constexpr int CX = 960;
    static constexpr int CY = 520;
    static constexpr int R = 248;
    static constexpr int ROI_R = 500;
    static constexpr int NBARS = 128;
    static constexpr int R_BAR_START = 280;
    static constexpr int R_BAR_MAX = 124;
    static constexpr int R_OUTER = 425;
    static constexpr int R_TICK = 437;
    static constexpr int R_ARC = 470;
    static constexpr int ROI_W = 1000;
    static constexpr int SS = 2 * R + 1;
    static constexpr int QS = 320;

    struct BurstEvent {
        float beat = 0.0f;
        float strength = 0.0f;
        std::vector<float> angles, radii, speeds, lives, sizes, delays;
    };

    // Background and ambience.
    Image bg_;
    Image amb_left_, amb_right_, amb_core_, amb_floor_;
    std::array<Image, 2> dust_layers_;
    Image vignette_;

    // Orbit-space masks (1000x1000), top-left at (CX-ROI_R, CY-ROI_R).
    Mask halo_wide_, halo_tight_, halo_back_;
    Mask ring_mask_, tick_mask_;

    // Sphere-space masks / textures (497x497), top-left at (CX-R, CY-R).
    Mask rim_outline_, rim_outer_, rim_glow_, rim_soft_;
    Mask hl_main_, hl_flare_, hl_arc_, hl_arc_core_;
    Mask hl_crescent_, hl_crescent_core_, inner_caustic_;
    Image disc_base_;
    std::vector<float> disc_matte_, edge_shade_;
    std::vector<Rgb> inner_grad_;  // 497 columns

    // Low-resolution polar field used to build the moving plasma.
    std::vector<float> q_r_, q_th_;

    // Orbit spectrum mapping and events.
    std::array<float, NBARS> bar_sin_, bar_cos_;
    std::array<int, NBARS> bar_bands_;
    std::vector<float> motes_r_, motes_a_, motes_w_, motes_ph_, motes_rad_;
    std::vector<int> motes_size_;
    std::vector<BurstEvent> burst_events_;

    void setup_background();
    void setup_dust();
    void setup_orbit();
    void setup_sphere();
    void setup_events();

    void plasma(float t, int frame, std::vector<uint8_t>& m8,
                std::vector<uint8_t>& c8) const;
    void draw_shockwaves(Image& frame, float t) const;
    void draw_orb(Image& frame, float t, int f) const;
    void draw_particles(Image& frame, float t) const;
    void camera_kick(Image& frame, float t, int f) const;
};

}  // namespace mv

#endif
