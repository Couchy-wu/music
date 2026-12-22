#include "musicviz/musicviz.h"

#include "wav_reader.h"

#include <algorithm>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

namespace {

void usage(const char* argv0) {
    std::fprintf(stderr,
                 "musicviz_cli — 1080p30 offline renderer (RK3588 C++ library demo)\n"
                 "\n"
                 "Usage:\n"
                 "  %s --scene glass|spectrum --wav in.wav [options]\n"
                 "\n"
                 "Options:\n"
                 "  --frame N --ppm OUT       render one frame as binary PPM\n"
                 "  --raw OUT                 write RGB24 frames (OUT may be '-' for stdout)\n"
                 "  --start N --count N       frame range for --raw (default 0, all)\n"
                 "  --threads N               render chunks of N frames concurrently\n"
                 "  --beats-file FILE         override auto beats: lines 'time [strength]'\n"
                 "  --dump-features FILE      write MVFEAT01 feature binary for testing\n"
                 "  --info                    print frame/beat info to stderr\n"
                 "  --list-scenes             list scene names\n"
                 "  --help\n"
                 "\n"
                 "Example (host FFmpeg encodes; the library itself has no codec deps):\n"
                 "  %s --scene glass --wav climax.wav --raw - | \\\n"
                 "    ffmpeg -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 30 -i - \\\n"
                 "           -i climax.wav -c:v libx264 -crf 16 -c:a aac -b:a 320k out.mp4\n",
                 argv0, argv0);
}

bool write_ppm(const char* path, const uint8_t* rgb, int w, int h) {
    FILE* fp = std::fopen(path, "wb");
    if (!fp) return false;
    std::fprintf(fp, "P6\n%d %d\n255\n", w, h);
    std::fwrite(rgb, 1, (size_t)w * h * 3, fp);
    std::fclose(fp);
    return true;
}

bool dump_features(const char* path, const MvFeatureView& fv) {
    FILE* fp = std::fopen(path, "wb");
    if (!fp) return false;
    char magic[8] = {'M', 'V', 'F', 'E', 'A', 'T', '0', '1'};
    int32_t hdr[5] = {fv.n_frames, fv.fps, fv.sample_rate, (int32_t)fv.n_beats, 64};
    std::fwrite(magic, 1, 8, fp);
    std::fwrite(hdr, sizeof(int32_t), 5, fp);
    std::fwrite(fv.v64, sizeof(float), (size_t)fv.n_frames * 64, fp);
    for (const float* p : {fv.energy, fv.bass_abs, fv.mid_abs, fv.high, fv.onset_raw,
                           fv.flux}) {
        std::fwrite(p, sizeof(float), (size_t)fv.n_frames, fp);
    }
    std::fwrite(fv.beats, sizeof(float), fv.n_beats, fp);
    std::fwrite(fv.beat_strength, sizeof(float), fv.n_beats, fp);
    std::fclose(fp);
    return true;
}

bool read_beats_file(const char* path, std::vector<float>& times,
                     std::vector<float>& strengths) {
    std::ifstream in(path);
    if (!in) return false;
    std::string line;
    bool all_strength = true;
    while (std::getline(in, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream ss(line);
        float t = 0.0f, s = 0.0f;
        if (!(ss >> t)) continue;
        times.push_back(t);
        if (ss >> s)
            strengths.push_back(s);
        else {
            strengths.push_back(1.0f);
            all_strength = false;
        }
    }
    if (!all_strength) strengths.clear();
    return !times.empty();
}

}  // namespace

int main(int argc, char** argv) {
    std::string scene, wav, ppm, raw, beats, dump;
    int frame = -1, start = 0, count = -1, threads = 1;
    bool info = false, list = false;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        auto next = [&](const char* name) -> const char* {
            if (i + 1 >= argc) {
                std::fprintf(stderr, "missing value for %s\n", name);
                std::exit(2);
            }
            return argv[++i];
        };
        if (a == "--scene") scene = next("--scene");
        else if (a == "--wav") wav = next("--wav");
        else if (a == "--frame") frame = std::atoi(next("--frame"));
        else if (a == "--start") start = std::atoi(next("--start"));
        else if (a == "--count") count = std::atoi(next("--count"));
        else if (a == "--threads") threads = std::atoi(next("--threads"));
        else if (a == "--ppm") ppm = next("--ppm");
        else if (a == "--raw") raw = next("--raw");
        else if (a == "--beats-file") beats = next("--beats-file");
        else if (a == "--dump-features") dump = next("--dump-features");
        else if (a == "--info") info = true;
        else if (a == "--list-scenes") list = true;
        else if (a == "--help" || a == "-h") { usage(argv[0]); return 0; }
        else { std::fprintf(stderr, "unknown option: %s\n", a.c_str()); return 2; }
    }
    if (list) {
        for (int i = 0; i < mv_scene_count(); ++i)
            std::printf("%s\n", mv_scene_name(i));
        return 0;
    }
    if (scene.empty() || wav.empty()) { usage(argv[0]); return 2; }
    int scene_id = mv_scene_from_name(scene.c_str());
    if (scene_id < 0) { std::fprintf(stderr, "unknown scene: %s\n", scene.c_str()); return 2; }
    if (threads < 1) threads = 1;

    WavAudio wave;
    std::string err;
    if (!read_wav(wav.c_str(), &wave, &err)) {
        std::fprintf(stderr, "wav: %s\n", err.c_str());
        return 2;
    }
    if (wave.sample_rate != MV_AUDIO_SAMPLE_RATE) {
        std::fprintf(stderr, "musicviz needs 48 kHz audio; file is %d Hz\n", wave.sample_rate);
        return 2;
    }
    MvConfig cfg;
    mv_config_default(&cfg);
    cfg.scene = scene_id;
    MvContext* ctx = nullptr;
    int rc = mv_create(&ctx, &cfg);
    if (rc != MV_OK) { std::fprintf(stderr, "mv_create: %s\n", mv_error_string(rc)); return 1; }
    size_t frames = wave.interleaved.size() / (size_t)wave.channels;
    rc = mv_set_audio_f32(ctx, wave.interleaved.data(), wave.channels, wave.sample_rate, frames);
    if (rc != MV_OK) { std::fprintf(stderr, "mv_set_audio_f32: %s\n", mv_error_string(rc)); mv_destroy(ctx); return 1; }
    rc = mv_analyze(ctx);
    if (rc != MV_OK) { std::fprintf(stderr, "mv_analyze: %s (%s)\n", mv_error_string(rc), mv_last_error(ctx)); mv_destroy(ctx); return 1; }
    if (!beats.empty()) {
        std::vector<float> bt, bs;
        if (!read_beats_file(beats.c_str(), bt, bs)) {
            std::fprintf(stderr, "cannot read beats file\n"); mv_destroy(ctx); return 2;
        }
        rc = mv_set_beats(ctx, bt.data(), bs.empty() ? nullptr : bs.data(), bt.size());
        if (rc != MV_OK) { std::fprintf(stderr, "mv_set_beats: %s\n", mv_error_string(rc)); mv_destroy(ctx); return 1; }
    }
    MvFeatureView fv;
    mv_get_features(ctx, &fv);
    const int total = fv.n_frames;
    if (info) {
        std::fprintf(stderr, "scene=%s frames=%d fps=%d beats=%zu samples=%zu\n",
                     mv_scene_name(scene_id), total, fv.fps, fv.n_beats, wave.interleaved.size() / (size_t)wave.channels);
    }
    if (!dump.empty()) {
        if (!dump_features(dump.c_str(), fv)) {
            std::fprintf(stderr, "cannot write feature dump\n"); mv_destroy(ctx); return 2;
        }
    }
    if (frame >= 0) {
        if (frame >= total) frame = total - 1;
        std::vector<uint8_t> rgba((size_t)1920 * 1080 * 4);
        rc = mv_render_rgba(ctx, frame, rgba.data(), 1920 * 4);
        if (rc != MV_OK) {
            std::fprintf(stderr, "mv_render_rgba: %s (%s)\n", mv_error_string(rc), mv_last_error(ctx));
            mv_destroy(ctx); return 1;
        }
        if (!ppm.empty()) {
            std::vector<uint8_t> rgb((size_t)1920 * 1080 * 3);
            for (size_t i = 0; i < (size_t)1920 * 1080; ++i) {
                rgb[i * 3 + 0] = rgba[i * 4 + 0];
                rgb[i * 3 + 1] = rgba[i * 4 + 1];
                rgb[i * 3 + 2] = rgba[i * 4 + 2];
            }
            if (!write_ppm(ppm.c_str(), rgb.data(), 1920, 1080)) {
                std::fprintf(stderr, "cannot write %s\n", ppm.c_str());
                mv_destroy(ctx); return 2;
            }
        }
    }
    if (!raw.empty()) {
        if (start < 0) start = 0;
        if (start >= total) start = total - 1;
        if (count < 0) count = total - start;
        count = std::min(count, total - start);
        FILE* out = raw == "-" ? stdout : std::fopen(raw.c_str(), "wb");
        if (!out) { std::fprintf(stderr, "cannot open %s\n", raw.c_str()); mv_destroy(ctx); return 2; }
        std::vector<std::vector<uint8_t>> bufs((size_t)threads,
                                               std::vector<uint8_t>((size_t)1920 * 1080 * 3));
        int done = 0;
        while (done < count) {
            int m = std::min(threads, count - done);
            std::vector<std::thread> workers;
            std::vector<int> codes((size_t)m, 0);
            for (int j = 0; j < m; ++j) {
                workers.emplace_back([&, j] {
                    codes[(size_t)j] = mv_render_rgb(ctx, start + done + j, bufs[(size_t)j].data(), 1920 * 3);
                });
            }
            for (auto& th : workers) th.join();
            for (int j = 0; j < m; ++j) {
                if (codes[(size_t)j] != MV_OK) {
                    std::fprintf(stderr, "render failed at frame %d: %s\n",
                                 start + done + j, mv_error_string(codes[(size_t)j]));
                    if (out != stdout) std::fclose(out);
                    mv_destroy(ctx); return 1;
                }
            }
            for (int j = 0; j < m; ++j)
                std::fwrite(bufs[(size_t)j].data(), 1, (size_t)1920 * 1080 * 3, out);
            done += m;
        }
        if (out != stdout) std::fclose(out);
        else std::fflush(stdout);
    }
    mv_destroy(ctx);
    return 0;
}
