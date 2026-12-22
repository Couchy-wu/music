#ifndef MUSICVIZ_FFT_H
#define MUSICVIZ_FFT_H

#include <complex>
#include <vector>

namespace mv {

// In-place radix-2 Cooley–Tukey FFT.  n must be a positive power of two.
void fft_inplace(std::vector<std::complex<float>>& a);

}  // namespace mv

#endif
