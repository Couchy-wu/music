#ifndef MUSICVIZ_AUDIO_FEATURES_H
#define MUSICVIZ_AUDIO_FEATURES_H

#include <cstddef>
#include <vector>

namespace mv {

// Everything the two scenes need.  Layout matches the Python work/features.npz:
// v64 is 64 rows x n_frames columns, band-major.  Values are ~0..1.
struct AudioFeatures {
    int sample_rate = 48000;
    int fps = 30;
    int n_frames = 0;
    std::vector<float> v64;
    std::vector<float> energy;
    std::vector<float> bass_abs;
    std::vector<float> mid_abs;
    std::vector<float> high;
    std::vector<float> onset;
    std::vector<float> onset_raw;
    std::vector<float> flux;      // smoothed band flux (as saved by Python)
    std::vector<float> beats;
    std::vector<float> beat_strength;

    // Unsmoothed flux used by the beat-strength formula.  Kept for set_beats().
    std::vector<float> flux_v;

    bool analyze(const std::vector<float>& mono, int sr, int frames_per_second);
    bool set_beats(const float* times, const float* strengths, size_t count);
    float beat_pulse(float t) const;
};

}  // namespace mv

#endif
