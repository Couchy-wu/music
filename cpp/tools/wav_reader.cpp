#include "wav_reader.h"

#include <cstring>
#include <fstream>

namespace {

uint16_t le16(const uint8_t* p) {
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}

uint32_t le32(const uint8_t* p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

}  // namespace

bool read_wav(const char* path, WavAudio* out, std::string* error) {
    if (!path || !out) return false;
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        if (error) *error = "cannot open WAV file";
        return false;
    }
    in.seekg(0, std::ios::end);
    std::streamoff sz = in.tellg();
    in.seekg(0, std::ios::beg);
    if (sz < 44) {
        if (error) *error = "WAV file too short";
        return false;
    }
    std::vector<uint8_t> bytes((size_t)sz);
    if (!in.read((char*)bytes.data(), (std::streamsize)sz)) {
        if (error) *error = "cannot read WAV file";
        return false;
    }
    if (std::memcmp(bytes.data(), "RIFF", 4) != 0 ||
        std::memcmp(bytes.data() + 8, "WAVE", 4) != 0) {
        if (error) *error = "not a RIFF/WAVE file";
        return false;
    }
    uint16_t format = 0, channels = 0, bits = 0;
    uint32_t sample_rate = 0;
    const uint8_t* data = nullptr;
    uint32_t data_size = 0;
    size_t pos = 12;
    while (pos + 8 <= bytes.size()) {
        const uint8_t* id = bytes.data() + pos;
        uint32_t csize = le32(bytes.data() + pos + 4);
        size_t body = pos + 8;
        if (body + csize > bytes.size()) break;
        if (std::memcmp(id, "fmt ", 4) == 0 && csize >= 16) {
            format = le16(bytes.data() + body);
            channels = le16(bytes.data() + body + 2);
            sample_rate = le32(bytes.data() + body + 4);
            bits = le16(bytes.data() + body + 14);
        } else if (std::memcmp(id, "data", 4) == 0) {
            data = bytes.data() + body;
            data_size = csize;
        }
        pos = body + csize + (csize & 1u);
    }
    if (!data || channels == 0 || sample_rate == 0) {
        if (error) *error = "WAV has no fmt/data chunk";
        return false;
    }
    int bytes_per_sample = bits / 8;
    if (bytes_per_sample <= 0) {
        if (error) *error = "invalid WAV bit depth";
        return false;
    }
    size_t frames = data_size / ((size_t)bytes_per_sample * channels);
    out->sample_rate = (int)sample_rate;
    out->channels = channels;
    out->interleaved.resize(frames * channels);
    for (size_t i = 0, n = frames * channels; i < n; ++i) {
        const uint8_t* p = data + i * bytes_per_sample;
        float v = 0.0f;
        if (format == 3 && bits == 32) {
            std::memcpy(&v, p, 4);
        } else if (format == 1 && bits == 16) {
            int16_t s = (int16_t)le16(p);
            v = (float)s / 32768.0f;
        } else if (format == 1 && bits == 24) {
            int32_t s = (int32_t)((uint32_t)p[0] | ((uint32_t)p[1] << 8) |
                                  ((uint32_t)p[2] << 16));
            if (s & 0x800000) s |= ~0xFFFFFF;
            v = (float)((double)s / 8388608.0);
        } else if (format == 1 && bits == 32) {
            int32_t s = (int32_t)le32(p);
            v = (float)((double)s / 2147483648.0);
        } else {
            if (error) *error = "unsupported WAV format (use PCM16 / float32)";
            return false;
        }
        out->interleaved[i] = v;
    }
    if (frames == 0) {
        if (error) *error = "WAV contains no samples";
        return false;
    }
    return true;
}
