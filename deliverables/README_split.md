# 分离版交付：OCEAN / SPECTRUM + 40 秒独立音频

> **历史记录 · 2026-12-22 第三轮更新**：海浪版已升级为更汹涌的 14 层暴风浪，并新增「中心玻璃球」独立视频；最新交付、校验值与哈希见 [README_v3.md](README_v3.md)。本文件保留为第二轮分离版的制作记录，其中海浪版的文件大小 / 校验值 / PSNR 已被第三轮覆盖。

按第二轮反馈完成：

1. 把 40 秒高潮音频单独剪出来，提供 WAV 与 MP3。
2. 拆成两个独立视频：**海浪版** 与 **频谱柱状图版**。
3. 两条视频都去掉上一版的歌曲主题背景：不再出现「極楽浄土 / 极乐净土 / GOKURAKU JODO / GARNiDELiA / 極」字样、球体、星场、标题、BPM 卡片等；改为只服务对应动态元素的中性深色背景。
4. 两条视频均无大标题、无时间码、无进度条。频谱版只保留底部的小号频率刻度（50 Hz – 12.8 kHz）作为图表信息。

## 文件

| 文件 | 内容 | 规格 |
|---|---|---|
| `ocean_wave_40s_1080p.mp4` | 海浪版：14 层发光浪线，单独成片 | H.264 High@L4.2 · 1920×1080 · 30 fps · 40.000 s · 34.30 MiB |
| `spectrum_bars_40s_1080p.mp4` | 频谱柱状图版：96 根对数频率柱，单独成片 | H.264 High@L4.2 · 1920×1080 · 30 fps · 40.000 s · 27.26 MiB |
| `climax_40s.wav` | 40 秒高潮独立音频，无损 PCM 母带 | 48 kHz · 立体声 · 16-bit · 1,920,000 采样点 · 7.32 MiB |
| `climax_40s.mp3` | 同上音频，方便试听 / 分享 | MP3 320 kb/s CBR · 48 kHz · 立体声 · 1.53 MiB |
| `poster_ocean.png` | 海浪版封面（成片 12.00 s 帧） | 1920×1080 |
| `poster_spectrum.png` | 频谱版封面（成片 12.00 s 帧） | 1920×1080 |

两条视频内的音轨仍是同一个 40 秒高潮段：AAC-LC 48 kHz 立体声 320 kb/s、−14.06 LUFS、真峰值 −3.63 dBTP。WAV 与 MP3 则是独立音频文件：WAV −14.01 LUFS / 真峰值 −3.73 dBTP；MP3 −14.01 LUFS / 真峰值 −3.63 dBTP。

## 剪辑范围（与第一版一致）

- 源文件：`music/极乐净土 .日本演唱会.-GARNiDELiA#itvVT.mp3`，分析时长 232.073 秒。
- 截取：**175.195 → 215.195 秒**（源文件 02:55.195 → 03:35.195），共 **40.000 秒**。
- 该段为节拍对齐的高能高潮段：129.2 BPM，88 个节拍，按整曲能量（RMS 58% + 频谱质心 17% + 频谱通量 15% + 频谱对比度 10%）与色度乐句新颖度选出。
- 首尾分别做 0.35 s 淡入、1.30 s 淡出；线性增益 +3.16 dB，达到约 −14 LUFS。没有二次压限；源录音本身动态较紧。
- 两个视频和独立音频使用同一份母带 `work/climax.wav`。

## 海浪版怎么做的

- 画面上方是简洁的深蓝 / 靛紫渐变夜空与柔光，不使用任何文字、标志或球体。
- 海面占画面约三分之二，由 **14 层**不同波长（108–1110 px）、相位速度与振幅的浪线叠加而成；越靠近前景，浪峰越高、越粗。
- 海浪的浪高实时受 **低频包络、整体能量、瞬态强度和节拍脉冲** 调制；强拍时整个海面抬升并加速翻涌。
- 每层都有发光浪脊、由浪峰约束的细碎浪花、随节拍闪动的冷色 / 暖色光泽；中央光带是音频驱动的断续水面倒影。
- 颜色仍使用青 → 蓝 → 紫 → 桃粉 → 琥珀的横向渐变。没有频谱柱、球体或歌曲信息。

## 频谱柱状图版怎么做的

- 背景是低对比的深蓝黑渐变与柔和光晕；没有海浪、球体、标题或歌曲信息。
- 把 64 个对数频段（35 Hz – 16 kHz）插值成 **96 根垂直频谱柱**，自下而上跳动；每根柱有纵向高光渐变、圆角顶帽与柔和外发光。
- 底部有 **峰值保持线**（下降较慢的短横线）、柱子在水面般暗底上的短倒影，以及极淡的八度频率网格线。
- 节拍到来时会有亮色粒子从柱顶逸出；背景光、柱高与倒影会同步脉冲。
- 画面只保留底部频率轴刻度：50、100、200、400、800、1.6k、3.2k、6.4k、12.8k，以及一行小字 `FREQUENCY / HZ`。
- 每帧仍有 30 fps 的颗粒与轻微暗角。

## 校验

两份视频都通过 `src/verify.py` 的 15 项检查，逐帧解码全片，结果分别写入 `analysis/verification_ocean.json` 与 `analysis/verification_spectrum.json`：

| 检查项 | 海浪版 | 频谱版 |
|---|---|---|
| H.264 High@L4.2 / yuv420p / 1920×1080 / 30 fps | 通过 | 通过 |
| 解码帧数 / 时长 | 1200 帧 / 40.000 s | 1200 帧 / 40.000 s |
| 首帧 PTS / 末帧 PTS | 0.0 / 39.966667 | 0.0 / 39.966667 |
| 帧间隔误差 | 0 ms | 0 ms |
| AAC-LC / 48 kHz / stereo | 通过 | 通过 |
| 音轨对齐母带偏移 | 0 采样（0 ms） | 0 采样（0 ms） |
| 音轨与母带相关系数 | 0.99974 | 0.99974 |
| 成片响度 / 真峰值 | −14.06 LUFS / −3.63 dBTP | −14.06 LUFS / −3.63 dBTP |
| moov 前置（faststart） | 通过 | 通过 |
| 全片解码错误 | 0 | 0 |
| 抽检 12.00 s 帧相对渲染源 PSNR | 38.34 dB | 40.18 dB |
| 视频码率 / 文件大小 | 6.86 Mb/s / 35,969,243 B | 5.39 Mb/s / 28,588,364 B |

独立音频校验见 `analysis/audio_clip_verification.json`：

- WAV：PCM s16le，48 kHz，双声道，1,920,000 帧 = 40.000 s，−14.01 LUFS，真峰值 −3.73 dBTP。
- MP3：MP3 CBR 320 kb/s，48 kHz，双声道，40.0 s，−14.01 LUFS，真峰值 −3.63 dBTP；标题 `Climax Cut (40s)`。
- 两条视频的音轨与 `work/climax.wav` 对比的波形相关系数为 0.99974，对齐延迟 0 样本；因此独立音频可以直接替换视频音轨而不破坏对齐。

## 校验文件 / 复现

```bash
# 独立音频：work/climax.wav → deliverables/climax_40s.wav + .mp3
.venv/bin/python src/export_audio.py

# 海浪版与频谱版（各 1200 帧，4 个渲染进程）
.venv/bin/python src/render_solo.py --scene ocean --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene spectrum --render --workers 4 --crf 16 --preset slow

# 校验（第二个参数是报告输出路径）
.venv/bin/python src/verify.py deliverables/ocean_wave_40s_1080p.mp4 analysis/verification_ocean.json
.venv/bin/python src/verify.py deliverables/spectrum_bars_40s_1080p.mp4 analysis/verification_spectrum.json
```

预览抽帧：

```bash
.venv/bin/python src/render_solo.py --scene ocean --stills 3 12 24 35 --outdir previews/ocean
.venv/bin/python src/render_solo.py --scene spectrum --stills 3 12 24 35 --outdir previews/spectrum
```

实现文件：`src/solo_renderer.py`（OceanScene / SpectrumScene）、`src/render_solo.py`（并行渲染与编码）、`src/export_audio.py`（独立音频）、`src/verify.py`（校验）。它们复用第一版的音频特征与配色工具，但没有调用旧版带标题、球体和 HUD 的 `frame()`。

## 与第一版的关系

第一版的合并成片 `gokuraku_jodo_abyssal_bloom_40s_1080p.mp4` 及其说明仍留在目录中，方便对比；本次新增的两条视频是独立的、无歌曲主题背景的最终交付。旧版中以 **極** 球体、星空、标题排版构成的视觉系统不属于这两个新视频。

## 开源检索与使用的工具

沿用第一轮对 [audiospectr](https://github.com/bradsec/audiospectr)、[AudioVisualizer](https://github.com/bawfng04/AudioVisualizer)、[FFmpeg 波形可视化指南](https://github.com/josiahsiegel/claude-plugin-marketplace/blob/5a1b1123b9e50aa9a66a61005ca6fe012cc7442d/plugins/ffmpeg-effects/skills/ffmpeg-waveforms-visualization/SKILL.md) 与 [FFmpeg 滤镜文档](https://ffmpeg.org/ffmpeg-filters.html) 的调研；实现使用 [librosa](https://librosa.org/)（FFT / 节拍 / 频谱包络）、[OpenCV](https://opencv.org/)（光栅化）、[Pillow](https://python-pillow.org/)（排版）、[FFmpeg](https://ffmpeg.org/)（H.264 / AAC）与 [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)。

两条新视频的新增画面仍全部由 `src/solo_renderer.py` 程序化生成，没有使用网络图片、视频或现成模板。唯一的外部内容是用户提供的演唱会录音，其权利归原权利人所有。

## SHA-256

```text
2022b98268c49307357f3a9bacb70c995740e674776dd5256feee25b1a65a5bc  ocean_wave_40s_1080p.mp4
15e666045db85f3ee424aa5d89dd82ef925a7afaf1a33ca150fa7bb2124c1ede  spectrum_bars_40s_1080p.mp4
431897fe58daec0357096be8c8e64bc83b90f4688af2d86a1f2d102cbf3e9efe  climax_40s.wav
e0e8e4f3423d4d03e24b7f65ebe02045a5bcd0d5503933d98f204ba591c5e09e  climax_40s.mp3
642666128e046b44715c9dfae57a205a9f21a353ea89c6bb015ad395f1c8420e  poster_ocean.png
b5a89f0149911d02d94e07ba8fb1e30e08225e3ef0c33d60ec0854a71042ecbc  poster_spectrum.png
```
