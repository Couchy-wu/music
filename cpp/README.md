# musicviz C++ / RK3588 原生库

把原来 Python + NumPy + OpenCV/librosa 的「音频 → 1080p 帧」流程，重写为一个**纯 C++17、零第三方运行时**的共享库。面向 **RK3588 / Android arm64-v8a**，使用 **Android NDK r26d** 交叉编译。

本次按确认范围移植两个场景：

| 场景 ID | 名称 | Python 原实现 |
|---|---|---|
| `MV_SCENE_GLASS_ORB` = 0 | 玻璃球 + 径向频谱冠 | `src/glass_renderer.py` |
| `MV_SCENE_SPECTRUM_BARS` = 1 | 96 柱对数频谱 + 倒影 | `src/solo_renderer.py::SpectrumScene` |

音频分析、节拍、颜色、模糊、绘制、调色、颗粒、镜头运动全部在库里完成；不依赖 Python、OpenCV、librosa、FFmpeg 或任何图片/字体文件。**只缺视频编码**：库输出 RGBA/RGB 帧，MP4 编码交给宿主的 MediaCodec（或主机上的 FFmpeg 示例）。

## 目录

```
cpp/
  include/musicviz/musicviz.h  公开 C ABI（唯一需要分发给调用方的头文件）
  src/audio_features.*         48 kHz PCM → 64 段频谱/能量/onset/beat
  src/fft.*                    自实现 4096 点 radix-2 FFT
  src/image.*                  图像/蒙版、调色板、模糊、AA 绘制、仿射 warp
  src/scene.*                  场景基类、颗粒/淡入淡出、场景工厂
  src/scene_glass.*            玻璃球场景
  src/scene_spectrum.*         频谱柱场景
  src/musicviz.cpp             C API / 生命周期 / 特性视图
  tools/musicviz_cli.cpp       主机 CLI 示例（WAV 输入、RGB24 输出、PPM 抽帧）
  tools/wav_reader.*           仅 CLI 用的小型 WAV 解析器（PCM16/24/32、float32）
  tests/test_api.cpp           CTest：合成 4 秒 PCM，两场景渲染/确定性检查
  examples/beats_climax_40s.txt  可选：原 40 秒高潮段锁拍用的 88 拍时间/强度
  CMakeLists.txt
```

## 宿主机构建与测试

```bash
cmake -S cpp -B work/build-host -DCMAKE_BUILD_TYPE=Release \
      -DMUSICVIZ_BUILD_CLI=ON -DMUSICVIZ_BUILD_TESTS=ON
cmake --build work/build-host -j 6
ctest --test-dir work/build-host --output-on-failure
```

本机（Apple M3 / macOS）实测：`ctest` 通过；全 1200 帧 4 线程渲染后由 FFmpeg 写入的 `work/cpp_glass_40s.mp4`、`work/cpp_spectrum_40s.mp4` 均为 1200 帧 / 40.000 s / 视频校验 15/15 通过，音画偏移 0 采样。这是宿主机验证，不等同于 RK3588 板端性能实测。

## NDK r26d 交叉编译（arm64-v8a）

```bash
export ANDROID_NDK_HOME=/path/to/android-ndk-r26d
cmake -S cpp -B work/build-android -G "Unix Makefiles" \
  -DCMAKE_TOOLCHAIN_FILE="$ANDROID_NDK_HOME/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-26 \
  -DANDROID_STL=c++_static -DCMAKE_BUILD_TYPE=Release \
  -DMUSICVIZ_BUILD_CLI=ON -DMUSICVIZ_BUILD_TESTS=OFF
cmake --build work/build-android -j 6
```

产物：

```text
work/build-android/libmusicviz.so
work/build-android/musicviz_cli
```

仓库里也附带本次用 NDK r26d 构建并 `llvm-strip --strip-debug` 的 arm64-v8a 预编译产物，可直接放入 `jniLibs/arm64-v8a/` 或推到板子：

```text
cpp/prebuilt/arm64-v8a/libmusicviz.so
cpp/prebuilt/arm64-v8a/musicviz_cli
```

本次实际用 `android-ndk-r26d` 的 `darwin-x86_64` toolchain（Clang 17）编译成功。检查结果：

- ELF64 / AArch64；`SONAME libmusicviz.so`
- `NEEDED` 只有 `libc.so`、`libm.so`、`libdl.so`（`c++_static`，没有 `libc++_shared.so`）
- 只导出 22 个 `mv_*` 符号；内部符号 visibility hidden
- `LOAD` 对齐 0x4000（16 KB page 兼容；构建加 `-Wl,-z,max-page-size=16384`）
- 明确使用 `arm_neon.h` 的 `umull/uqxtn` 路径处理全帧加色混合，并保留标量回退路径；其余循环可由 Clang 在 `-O3` 下自动向量化

更完整的板端/MediaCodec 接入说明见 [docs/rk3588.md](docs/rk3588.md)。

## CLI 示例

```bash
# 单帧 PPM（用于检查/比对）
work/build-host/musicviz_cli --scene glass --wav work/climax.wav \
    --frame 373 --ppm work/glass.ppm

# 全片 RGB24 输出到 stdout，交给 FFmpeg 编码 MP4
work/build-host/musicviz_cli --scene spectrum --wav work/climax.wav \
    --start 0 --count 1200 --threads 4 --raw - \
  | ffmpeg -y -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 30 -i - \
           -i work/climax.wav -c:v libx264 -preset slow -crf 16 \
           -pix_fmt yuv420p -c:a aac -b:a 320k -movflags +faststart out.mp4
```

常用选项：`--frame N --ppm OUT`、`--raw OUT`（`-` 为 stdout）、`--start`、`--count`、`--threads`、`--beats-file`、`--dump-features FILE`、`--info`。

`--beats-file` 格式为每行 `time_seconds [strength]`；不提供时使用内置轻量节拍检测器。要与原 Python 成片的节拍完全一致，可用 `cpp/examples/beats_climax_40s.txt`（88 拍，时间/强度取自原 `work/features.npz`）：

```bash
work/build-host/musicviz_cli --scene glass --wav work/climax.wav \
    --beats-file cpp/examples/beats_climax_40s.txt --frame 373 --ppm work/glass.ppm
```

内置检测器给出 87 拍的均匀速度网格（约 130 BPM），适合没有预分析节拍的曲目；自动节拍的相位可能和原片略有差异，需要逐拍锁定时请用 `mv_set_beats()` 或 `--beats-file`。

## C API 最小用法

头文件：[include/musicviz/musicviz.h](include/musicviz/musicviz.h)。全部函数为 C linkage，可由 C、C++、JNI、Rust 等调用。

```c
#include <musicviz/musicviz.h>

MvConfig cfg;
mv_config_default(&cfg);
cfg.scene = MV_SCENE_GLASS_ORB;        /* 或 MV_SCENE_SPECTRUM_BARS */

MvContext* ctx = NULL;
mv_create(&ctx, &cfg);
mv_set_audio_f32(ctx, pcm_interleaved, /*channels*/ 2, /*sample_rate*/ 48000,
                 /*frames per channel*/ 1920000);
mv_analyze(ctx);                        /* 可选；首次 render 也会自动分析 */

uint8_t* rgba = malloc(1920 * 1080 * 4);
for (int f = 0; f < mv_frame_count(ctx); ++f) {
    mv_render_rgba(ctx, f, rgba, 1920 * 4);  /* top-down RGBA, A=255 */
    /* feed rgba to MediaCodec / write GL texture */
}
free(rgba);
mv_destroy(ctx);
```

主要 API：

| API | 用途 |
|---|---|
| `mv_create` / `mv_destroy` | 创建/销毁上下文；`MvConfig.scene = 0` 玻璃球，`1` 频谱柱 |
| `mv_set_audio_f32` / `mv_set_audio_s16` | 喂入 48 kHz PCM（交错通道；库内混单声道并复制保存） |
| `mv_analyze` | 提取 64 段特征、能量、onset、节拍；可选，首次渲染会补齐 |
| `mv_set_beats` | 用外部拍点覆盖自动节拍（可选） |
| `mv_frame_count` | `round(时长 × 30)`；40 s 输入为 1200 |
| `mv_render_rgba` / `mv_render_rgb` | 渲染一帧到调用方缓冲区；跨线程并行安全 |
| `mv_get_features` | 读取 `v64/energy/bass_abs/mid_abs/high/onset_raw/flux/beats` 视图 |
| `mv_scene_name` / `mv_scene_from_name`、`mv_last_error`、`mv_error_string` | 发现/错误信息 |

约束：

- 固定 1920×1080、30 fps；音频必须 48 kHz。`MvConfig` 的 `width/height/fps` 只能是 0（默认）或原生值，目前不提供任意尺寸。
- 画面做的是原片的 40 秒开头淡入 / 结尾淡出，`mv_frame_count` 由音频长度得出；对其他时长，淡出位置仍是 40 秒基准。正式使用请给 40 秒高潮段。
- 音频为 `float` 约 −1..1，或 `int16_t`（÷32768）。`sample_rate ≠ 48000` 返回 `MV_ERR_UNSUPPORTED`。
- **线程**：`mv_analyze` / `mv_set_beats` 完成之后，可以多个线程同时调用 `mv_render_*`（每线程写自己的输出缓冲区）；`mv_set_audio_*`、`mv_analyze`、`mv_set_beats`、`mv_destroy` 不能和渲染并发。CLI 的 `--threads` 已验证单线程与 4 线程输出逐字节一致。
- 错误码见头文件（`MV_OK`、`MV_ERR_INVALID_ARG`、`MV_ERR_AUDIO`、`MV_ERR_UNSUPPORTED`…）。

## 音频分析：从 Python 移植的精确度

`audio_features.cpp` 用自有 FFT 实现：

1. 48 kHz 单声道、`n_fft=4096`、`hop=1600`、周期 Hann、居中零填充 STFT；
2. 35–16000 Hz 的 64 个 geomspace 频段，逐频段 RMS；
3. 逐频段 10%/99.5% 归一化、log/lin 0.55/0.45 混合、attack=0.62/release=0.16 的包络；
4. energy / bass_abs / mid_abs / high 的百分位归一化和相应平滑；
5. 128 个 Slaney Mel 滤波器 + power_to_db(top_db=80) 的 onset flux（复刻 librosa `onset_strength`）+ 平滑；
6. 默认节拍：归一化 band-flux 自相关找周期（抛物线细化），四分之一帧搜索最优相位；`beat_strength = clip(0.45 + 0.35·bass_abs + 0.20·flux_v, 0.3, 1.0)`。

与原来的 `work/features.npz` 在同一 40 s `work/climax.wav` 上对比（C++ `--dump-features` 导出后逐数组比对）：

| 数组 | 最大绝对误差 | 相关系数 |
|---|---:|---:|
| `v64`（64×1200） | 6.74e−6 | 0.99999999999 |
| `energy` | 1.37e−6 | 0.99999999999 |
| `bass_abs` / `mid_abs` | 2.4e−7 / 3.6e−7 | ≈1 |
| `high` / `flux` | 1.37e−6 / 3.6e−7 | ≈1 |
| `onset_raw` | 4.28e−6 | 0.99999999999 |

即特征提取在浮点舍入级一致（除了原数据的 float32 运算顺序差异）。节拍强度也用原 `bass_abs`/flux 得到几乎一致的值；使用 `--beats-file` 时 88 个拍点逐字节一致。

## 渲染对比（非逐像素一致，但同构图）

Python 原版使用 OpenCV 的 LINE_AA、INTER_CUBIC、GaussianBlur 以及 NumPy `default_rng` 的随机星尘/粒子/颗粒；C++ 版使用自写 AA 距离场、双线性重采样、3-pass box 高斯近似和 `std::mt19937`。所以小颗粒/火花位置与极细的抗锯齿不同；主要几何、频谱高度、遮罩、颜色、光照和动画时序一致。

3 个抽帧与 Python 原片对照：

| 场景 / 时间 | PSNR | 灰度 SSIM |
|---|---:|---:|
| 玻璃球 3.00 s | 25.12 dB | 0.911 |
| 玻璃球 12.42 s | 24.93 dB | 0.909 |
| 玻璃球 24.00 s | 25.55 dB | 0.914 |
| 频谱柱 3.00 s | 24.62 dB | 0.889 |
| 频谱柱 12.42 s | 25.32 dB | 0.902 |
| 频谱柱 24.00 s | 25.37 dB | 0.904 |

原片中的 macOS `Avenir Next Condensed` 字体没有带入；频谱柱底部的小标签换成了内置 5×7 点阵字体（保持文本、位置、颜色/透明度）。

## 尚未覆盖 / 明确限制

- 只移植了**玻璃球和频谱柱**两个场景（按本次确认范围）；海浪、七方向等其他场景仍在 Python 脚本中。
- 库不做 MP4/音频解码编码：调用方通过 MediaCodec（Android）或 FFmpeg（主机示例）编码；Android 上可以用 `MediaExtractor/MediaCodec` 先解出 48 kHz PCM。
- 未在 RK3588 真机上跑性能/温度测试；目前只完成 **NDK r26d arm64 交叉编译 + ELF/导出符号/依赖检查**，以及 macOS 宿主机上的功能、并发与全 40 秒编码校验。板上首次运行时建议用 4 个渲染线程起步并测量。
- 没有 JNI 包装器；C ABI 已给出，JNI 里传 DirectByteBuffer 即可。接入示例见 [docs/rk3588.md](docs/rk3588.md)。
