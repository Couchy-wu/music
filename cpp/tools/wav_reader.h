#ifndef MUSICVIZ_WAV_READER_H
#define MUSICVIZ_WAV_READER_H

#include <cstdint>
#include <string>
#include <vector>

struct WavAudio {
    int sample_rate = 0;
    int channels = 0;
    std::vector<float> interleaved;  // nominal -1..1, interleaved channels
};

// Minimal RIFF/WAVE reader supporting PCM 16/24/32 and IEEE float32.
bool read_wav(const char* path, WavAudio* out, std::string* error);

#endif
