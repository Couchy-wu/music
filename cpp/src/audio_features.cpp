#include "audio_features.h"

#include "fft.h"

#include <algorithm>
#include <cmath>
#include <complex>
#include <numeric>
#include <stdexcept>

namespace mv {
namespace {

constexpr int kNfft = 4096;
constexpr int kHop = 1600;
constexpr int kBands = 64;
constexpr int kBins = kNfft / 2 + 1;
constexpr double kPi = 3.14159265358979323846;

float percentile_of(std::vector<float> v, double q) {
    if (v.empty()) return 0.0f;
    std::sort(v.begin(), v.end());
    double pos = (q / 100.0) * (double)(v.size() - 1);
    size_t lo = (size_t)std::floor(pos), hi = (size_t)std::ceil(pos);
    double t = pos - (double)lo;
    return (float)((double)v[lo] * (1.0 - t) + (double)v[hi] * t);
}

std::vector<float> normalise_01(const std::vector<float>& v, double low,
                                double high) {
    float lo = percentile_of(v, low), hi = percentile_of(v, high);
    std::vector<float> out(v.size());
    for (size_t i = 0; i < v.size(); ++i) {
        out[i] = (float)std::clamp((v[i] - lo) / std::max(hi - lo, 1e-8f),
                                   0.0f, 1.0f);
    }
    return out;
}

std::vector<float> smooth_scalar(const std::vector<float>& v, float attack,
                                 float release) {
    std::vector<float> out(v.size());
    if (v.empty()) return out;
    out[0] = v[0];
    for (size_t i = 1; i < v.size(); ++i) {
        float prev = out[i - 1];
        out[i] = prev + (v[i] > prev ? attack : release) * (v[i] - prev);
    }
    return out;
}

void smooth_band_envelopes(const std::vector<float>& raw, int bands, int n,
                           float attack, float release,
                           std::vector<float>& out) {
    out = raw;
    for (int b = 0; b < bands; ++b) {
        size_t base = (size_t)b * n;
        for (int f = 1; f < n; ++f) {
            float prev = out[base + f - 1];
            float cur = raw[base + f];
            out[base + f] =
                prev + (cur > prev ? attack : release) * (cur - prev);
        }
    }
}

// A compact beat tracker: autocorrelation of the normalised band flux for the
// period, then search the beat-grid phase with the best envelope score.  The
// phase search is 1/4-frame; callers needing the exact beat of a known track
// can use set_beats().
void detect_beats(const std::vector<float>& env, int fps,
                  std::vector<float>& beats) {
    beats.clear();
    const int n = (int)env.size();
    if (n < 8) return;
    double mean = std::accumulate(env.begin(), env.end(), 0.0) / n;
    int best_lag = 14;
    double best_score = -1e30;
    for (int lag = 10; lag <= 30; ++lag) {
        double s = 0.0;
        for (int i = 0; i + lag < n; ++i) {
            s += ((double)env[i] - mean) * ((double)env[i + lag] - mean);
        }
        s /= (double)(n - lag);
        if (s > best_score) {
            best_score = s;
            best_lag = lag;
        }
    }
    // Parabolic refinement of the best integer lag.
    double period = best_lag;
    if (best_lag > 10 && best_lag < 30) {
        auto score = [&](int lag) {
            double s = 0.0;
            for (int i = 0; i + lag < n; ++i) {
                s += ((double)env[i] - mean) * ((double)env[i + lag] - mean);
            }
            return s / (double)(n - lag);
        };
        double a = score(best_lag - 1), b = score(best_lag),
               c = score(best_lag + 1);
        double den = a - 2.0 * b + c;
        if (std::fabs(den) > 1e-18) {
            period += std::clamp(0.5 * (a - c) / den, -0.5, 0.5);
        }
    }
    if (period < 8.0 || period > 45.0) period = 14.0;

    double best_phase = 0.0, best_sum = -1e30;
    for (double ph = 0.0; ph < period; ph += 0.25) {
        double sum = 0.0;
        for (double p = ph; p <= n - 1.0; p += period) {
            int i0 = (int)std::floor(p);
            int i1 = std::min(n - 1, i0 + 1);
            float t = (float)(p - i0);
            sum += env[(size_t)i0] * (1 - t) + env[(size_t)i1] * t;
        }
        if (sum > best_sum) {
            best_sum = sum;
            best_phase = ph;
        }
    }
    const double duration = (double)n / (double)fps;
    for (double t = best_phase / (double)fps; t < duration - 0.0001;
         t += period / (double)fps) {
        beats.push_back((float)t);
    }
}

}  // namespace

bool AudioFeatures::analyze(const std::vector<float>& mono, int sr,
                            int frames_per_second) {
    if (sr != 48000 || frames_per_second != 30 || mono.size() < 2048) {
        return false;
    }
    sample_rate = sr;
    fps = frames_per_second;
    const int n = (int)std::llround((double)mono.size() / (double)sr * fps);
    if (n < 2) return false;
    n_frames = n;

    // --- STFT magnitude, centred with zero padding, Hann window, hop 1600.
    std::vector<float> window(kNfft);
    for (int i = 0; i < kNfft; ++i) {
        window[i] = (float)(0.5 - 0.5 * std::cos(2.0 * kPi * i / kNfft));
    }
    std::vector<std::vector<int>> band_bins(kBands);
    double ratio = 16000.0 / 35.0;
    for (int b = 0; b < kBands; ++b) {
        double lo = 35.0 * std::pow(ratio, (double)b / kBands);
        double hi = 35.0 * std::pow(ratio, (double)(b + 1) / kBands);
        for (int k = 0; k < kBins; ++k) {
            double f = (double)k * sr / kNfft;
            if (f >= lo && f < hi) band_bins[b].push_back(k);
        }
        if (band_bins[b].empty()) {
            int near = (int)std::lround((lo + hi) * 0.5 * kNfft / sr);
            band_bins[b].push_back(std::clamp(near, 0, kBins - 1));
        }
    }

    std::vector<float> mag((size_t)n * kBins);
    std::vector<float> bands((size_t)kBands * n);
    std::vector<float> rms(n);
    std::vector<std::complex<float>> fft(kNfft);
    for (int f = 0; f < n; ++f) {
        for (int i = 0; i < kNfft; ++i) {
            long long idx = (long long)f * kHop - kNfft / 2 + i;
            float v = (idx >= 0 && idx < (long long)mono.size())
                          ? mono[(size_t)idx]
                          : 0.0f;
            fft[i] = {v * window[i], 0.0f};
        }
        fft_inplace(fft);
        float* m = mag.data() + (size_t)f * kBins;
        for (int k = 0; k < kBins; ++k) {
            m[k] = std::hypot(fft[k].real(), fft[k].imag());
        }
        double sumsq = 0.0;
        for (int k = 0; k < kBins; ++k) sumsq += (double)m[k] * m[k];
        rms[f] = (float)std::sqrt(sumsq / (double)kBins);
        for (int b = 0; b < kBands; ++b) {
            double s = 0.0;
            for (int k : band_bins[b]) s += (double)m[k] * m[k];
            bands[(size_t)b * n + f] =
                (float)std::sqrt(s / (double)band_bins[b].size());
        }
    }

    // --- Mel-power onset envelope, mirroring librosa.onset.onset_strength:
    // 128 Slaney mels, power_to_db(top_db=80), mean positive difference.
    auto hz_to_mel = [](double f) {
        const double f_sp = 200.0 / 3.0;
        if (f < 1000.0) return f / f_sp;
        const double min_log_hz = 1000.0;
        const double min_log_mel = min_log_hz / f_sp;
        const double logstep = std::log(6.4) / 27.0;
        return min_log_mel + std::log(f / min_log_hz) / logstep;
    };
    auto mel_to_hz = [](double m) {
        const double f_sp = 200.0 / 3.0;
        if (m < 15.0) return m * f_sp;
        const double min_log_hz = 1000.0;
        const double logstep = std::log(6.4) / 27.0;
        return min_log_hz * std::exp(logstep * (m - 15.0));
    };
    constexpr int kMels = 128;
    std::vector<double> mel_f(kMels + 2);
    for (int i = 0; i < kMels + 2; ++i) {
        double mm = hz_to_mel(0.0) +
                    (hz_to_mel(24000.0) - hz_to_mel(0.0)) * i / (kMels + 1.0);
        mel_f[i] = mel_to_hz(mm);
    }
    std::vector<std::vector<std::pair<int, float>>> mel_w(kMels);
    for (int b = 0; b < kMels; ++b) {
        double fdiff_lo = mel_f[b + 1] - mel_f[b];
        double fdiff_hi = mel_f[b + 2] - mel_f[b + 1];
        double enorm = 2.0 / (mel_f[b + 2] - mel_f[b]);
        for (int k = 0; k < kBins; ++k) {
            double freq = (double)k * sr / kNfft;
            double lower = (freq - mel_f[b]) / fdiff_lo;
            double upper = (mel_f[b + 2] - freq) / fdiff_hi;
            double w = std::max(0.0, std::min(lower, upper)) * enorm;
            if (w > 1e-12) mel_w[b].emplace_back(k, (float)w);
        }
    }
    std::vector<float> mel_db((size_t)n * kMels);
    double mel_max = -1e30;
    for (int f = 0; f < n; ++f) {
        const float* m = mag.data() + (size_t)f * kBins;
        for (int b = 0; b < kMels; ++b) {
            double pw = 0.0;
            for (auto& kw : mel_w[b]) pw += (double)m[kw.first] * m[kw.first] * kw.second;
            double db = 10.0 * std::log10(std::max(pw, 1e-10));
            mel_db[(size_t)f * kMels + b] = (float)db;
            mel_max = std::max(mel_max, db);
        }
    }
    const double db_floor = mel_max - 80.0;
    for (float& v : mel_db) v = (float)std::max((double)v, db_floor);
    std::vector<float> onset_env(n, 0.0f);
    for (int f = 2; f < n; ++f) {
        double s = 0.0;
        const float* cur = mel_db.data() + (size_t)(f - 1) * kMels;
        const float* prev = mel_db.data() + (size_t)(f - 2) * kMels;
        for (int b = 0; b < kMels; ++b)
            s += std::max(0.0, (double)cur[b] - prev[b]);
        onset_env[f] = (float)(s / kMels);
    }

    // --- Per-band contrast view, linear view, and envelope smoothing.
    std::vector<float> raw_v((size_t)kBands * n);
    for (int b = 0; b < kBands; ++b) {
        std::vector<float> logb(n), bvals(n);
        for (int f = 0; f < n; ++f) {
            float bv = bands[(size_t)b * n + f];
            bvals[f] = bv;
            logb[f] = 20.0f * std::log10(bv + 1e-7f);
        }
        float lo = percentile_of(logb, 10.0), hi = percentile_of(logb, 99.5);
        float p995 = percentile_of(bvals, 99.5);
        for (int f = 0; f < n; ++f) {
            float lv = std::clamp((logb[f] - lo) / std::max(hi - lo, 1e-8f),
                                  0.0f, 1.0f);
            float ln = std::pow(std::clamp(bvals[f] / (p995 + 1e-8f), 0.0f, 1.0f),
                                0.65f);
            raw_v[(size_t)b * n + f] = 0.55f * lv + 0.45f * ln;
        }
    }
    smooth_band_envelopes(raw_v, kBands, n, 0.62f, 0.16f, v64);

    // --- Scalar envelopes.
    std::vector<float> rms_db(n);
    for (int f = 0; f < n; ++f)
        rms_db[f] = 20.0f * std::log10(rms[f] + 1e-8f);
    energy = smooth_scalar(normalise_01(rms_db, 5.0, 95.0), 0.32f, 0.07f);

    auto band_mean = [&](int b0, int b1) {
        std::vector<float> out(n, 0.0f);
        for (int f = 0; f < n; ++f) {
            double s = 0.0;
            for (int b = b0; b < b1; ++b)
                s += raw_v[(size_t)b * n + f];
            out[f] = (float)(s / (b1 - b0));
        }
        return out;
    };
    std::vector<float> bass_raw = band_mean(0, 11);
    std::vector<float> mid_raw = band_mean(20, 40);
    std::vector<float> high_raw = band_mean(48, 64);
    high = smooth_scalar(normalise_01(high_raw, 5.0, 95.0), 0.38f, 0.08f);

    auto abs_from_percentile = [&](const std::vector<float>& v) {
        float p5 = percentile_of(v, 5.0), p95 = percentile_of(v, 95.0);
        std::vector<float> out(n);
        for (int f = 0; f < n; ++f) {
            out[f] = std::clamp((v[f] - p5) / (p95 - p5 + 1e-8f), 0.0f, 1.0f);
        }
        return out;
    };
    bass_abs = smooth_scalar(abs_from_percentile(bass_raw), 0.65f, 0.12f);
    mid_abs = smooth_scalar(abs_from_percentile(mid_raw), 0.62f, 0.12f);

    std::vector<float> onset_v =
        normalise_01(onset_env, 10.0, 99.0);
    onset_raw = onset_v;
    onset = smooth_scalar(onset_raw, 0.72f, 0.10f);

    std::vector<float> flux_env(n, 0.0f);
    for (int f = 1; f < n; ++f) {
        double s = 0.0;
        for (int b = 0; b < kBands; ++b) {
            float cur = bands[(size_t)b * n + f],
                  prev = bands[(size_t)b * n + f - 1];
            s += std::max(0.0, (double)cur - prev);
        }
        flux_env[f] = (float)(s / kBands);
    }
    flux_v = normalise_01(flux_env, 10.0, 99.0);
    flux = smooth_scalar(flux_v, 0.8f, 0.1f);

    // --- Default beat tracker; strength formula from the reference.
    detect_beats(flux_v, fps, beats);
    beat_strength.clear();
    beat_strength.reserve(beats.size());
    for (float t : beats) {
        int fi = (int)std::llround(t * fps);
        fi = std::clamp(fi, 1, n - 1);
        float s = 0.45f + 0.35f * bass_abs[fi] + 0.20f * flux_v[fi];
        beat_strength.push_back(std::clamp(s, 0.3f, 1.0f));
    }
    return true;
}

bool AudioFeatures::set_beats(const float* times, const float* strengths,
                              size_t count) {
    if (count > 0 && times == nullptr) return false;
    if (n_frames <= 0) return false;
    std::vector<std::pair<float, float>> tmp;
    tmp.reserve(count);
    const float dur = (float)n_frames / (float)fps;
    for (size_t i = 0; i < count; ++i) {
        float t = times[i];
        if (!std::isfinite(t) || t < 0.0f || t >= dur) continue;
        float s = 1.0f;
        if (strengths != nullptr) {
            s = std::clamp(strengths[i], 0.0f, 2.0f);
        } else {
            int fi = (int)std::llround(t * fps);
            fi = std::clamp(fi, 1, n_frames - 1);
            s = std::clamp(0.45f + 0.35f * bass_abs[fi] +
                               0.20f * flux_v[fi],
                           0.3f, 1.0f);
        }
        tmp.emplace_back(t, s);
    }
    std::sort(tmp.begin(), tmp.end());
    beats.clear();
    beat_strength.clear();
    for (auto& p : tmp) {
        beats.push_back(p.first);
        beat_strength.push_back(p.second);
    }
    return true;
}

float AudioFeatures::beat_pulse(float t) const {
    if (beats.empty() || t < beats.front()) return 0.0f;
    auto it = std::upper_bound(beats.begin(), beats.end(), t);
    size_t idx = (size_t)(it - beats.begin() - 1);
    float dt = std::max(0.0f, t - beats[idx]);
    return beat_strength[idx] * std::exp(-dt / 0.105f);
}

}  // namespace mv
