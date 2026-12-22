#include "fft.h"

#include <cmath>
#include <stdexcept>
#include <utility>

namespace mv {

void fft_inplace(std::vector<std::complex<float>>& a) {
    const int n = (int)a.size();
    if (n <= 1) return;
    if ((n & (n - 1)) != 0) throw std::invalid_argument("fft size must be power of two");

    for (int i = 1, j = 0; i < n; ++i) {
        int bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) std::swap(a[(size_t)i], a[(size_t)j]);
    }
    const double kTwoPi = 6.283185307179586476925286766559;
    for (int len = 2; len <= n; len <<= 1) {
        double ang = -kTwoPi / (double)len;
        float wlen_re = (float)std::cos(ang);
        float wlen_im = (float)std::sin(ang);
        int half = len >> 1;
        for (int i = 0; i < n; i += len) {
            float wre = 1.0f, wim = 0.0f;
            for (int j = 0; j < half; ++j) {
                std::complex<float> u = a[(size_t)(i + j)];
                std::complex<float> v = a[(size_t)(i + j + half)] *
                                        std::complex<float>(wre, wim);
                a[(size_t)(i + j)] = u + v;
                a[(size_t)(i + j + half)] = u - v;
                float nw = wre * wlen_re - wim * wlen_im;
                wim = wre * wlen_im + wim * wlen_re;
                wre = nw;
            }
        }
    }
}

}  // namespace mv
