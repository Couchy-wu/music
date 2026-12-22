#ifndef MUSICVIZ_SCENE_SPECTRUM_H
#define MUSICVIZ_SCENE_SPECTRUM_H

#include "scene.h"

#include <array>
#include <vector>

namespace mv {

class SpectrumScene : public Scene {
public:
    explicit SpectrumScene(const AudioFeatures& features);
    void render(int frame, Image& out) override;
    const char* name() const override { return "spectrum_bars"; }

private:
    static constexpr int NBARS = 96;
    static constexpr int X0 = 150;
    static constexpr int X1 = 1770;
    static constexpr int BASE_Y = 856;
    static constexpr int MAX_H = 490;
    static constexpr int ROI_Y0 = BASE_Y - MAX_H - 20;  // 346
    static constexpr int ROI_H = 1080 - ROI_Y0;         // 734

    struct SparkEvent {
        float beat = 0.0f;
        float strength = 0.0f;
        std::vector<float> x0, y0, vx, vy, lives, delays;
        std::vector<int> sizes;
    };

    Image bg_;
    Image amb_teal_, amb_rose_, amb_core_;
    Image vignette_;
    Mask grid_mask_;
    Mask label_tick_mask_, label_caption_mask_;

    std::vector<float> v96_;
    std::vector<float> peaks_;
    std::vector<float> bar_x_;
    std::vector<SparkEvent> sparks_;

    void setup_features();
    void setup_background();
    void setup_grid_and_labels();
    void setup_sparks();

    static float freq_x(float freq);
    float vis_of(float val) const;
    float bar_height(int k, int frame) const;
    void draw_bars(Image& frame, float t, int f) const;
    void draw_sparks(Image& frame, float t) const;
    void overlay_labels(Image& frame) const;
};

}  // namespace mv

#endif
