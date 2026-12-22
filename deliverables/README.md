# 极乐净土 · ABYSSAL BLOOM

**40 秒高潮 · 1080p · 音频频谱驱动的原创潮汐视觉短片**

> **2026-12-22 第三轮更新**：海浪版已升级为更汹涌的暴风浪，并新增「中心玻璃球」独立视频。最新文件与校验见 [README_v3.md](README_v3.md)，其他高冲击形式调研见 [视觉形式调研.md](视觉形式调研.md)。下面保留第一版合并成片的原始记录；第二轮分离版见 [README_split.md](README_split.md)。

![ABYSSAL BLOOM 封面](poster_abyssal_bloom.png)

## 成片

| 项目 | 规格 |
|---|---|
| 主文件 | `gokuraku_jodo_abyssal_bloom_40s_1080p.mp4` |
| 时长 / 帧数 | 40.000 秒 / 1200 帧 |
| 画面 | 1920×1080，30 fps，H.264 High@L4.2，yuv420p，BT.709 |
| 视频编码 | libx264，CRF 16，preset slow，11.04 Mb/s |
| 音频 | AAC-LC，48 kHz，立体声，320 kb/s |
| 响度 | −14.06 LUFS，真峰值 −3.63 dBTP，LRA 0.8 LU |
| 封装 | MP4，`moov` 前置（faststart），54.23 MiB |
| 成片 SHA-256 | `74a51b49b26b9e5aae130e9ed76f424f3a171d78dcda56f89ef09e6a3bc9e528` |
| 封面 | `poster_abyssal_bloom.png`（取自成片 12.40 s 帧） |

### 剪辑范围

- 源文件：`music/极乐净土 .日本演唱会.-GARNiDELiA#itvVT.mp3`（232.073 秒，MP3 128 kb/s，44.1 kHz 立体声）。
- 截取范围：**175.195 → 215.195 秒**，即源音频 **02:55.195 → 03:35.195**。
- 入场淡入 0.35 秒、尾部淡出 1.30 秒；对截取段作 +3.16 dB 线性增益，达到约 −14 LUFS，未额外压缩动态。
- 高潮段包含 88 个节拍（129.2 BPM）。选段详情在 `analysis/climax_selection.json`，可视化见 `deliverables/climax_selection.png`。

### 为什么是这 40 秒

在整首演唱会录音上提取 RMS 能量（58%）、频谱质心（17%）、频谱通量（15%）和频谱对比度（10%），以节拍为步长滑动 40 秒窗口。最高能量得分是 0.72105；在得分距最优值 0.4% 以内的窗口中，再选色度新颖度（乐句边界）最高的位置，得到 175.195 秒。它既是整首歌曲最持续高能的 40 秒窗口之一，也正好落在乐句 / 节拍边界上，而不是从半句中间切下去。

截取后 40 秒音频的平均 RMS 约 −21.26 dBFS（分析尺度），随后 +3.16 dB 线性增益至 −14 LUFS。源录音整体动态已经被混音压缩得很紧，这是原音频本身的特征，并非再次压限。

## 声音如何驱动画面

所有效果在 30 fps 上逐帧计算，和音频帧严格对齐：

- **64 段对数频谱**：35 Hz – 16 kHz，48 kHz / 4096 点 STFT；对数对比与线性能量混合归一化；攻击 0.62 / 释放 0.16 的包络平滑。
- **128 根径向频谱柱**：以圆环为中心，左右镜像映射 64 个频段，向外放射；柱长随各频段实时伸缩，节拍到来时整体上冲少量脉冲。
- **64 根底部柱状图**：横跨画面下方，从青到粉再到琥珀的横向色带；带实时峰值保持（peak-hold）短横线、发光晕染与水中倒影。
- **9 层海浪潮线**：148 – 640 px 的不同波长、相位速度与振幅叠加，形成多层起伏。整体波高受低频、能量、瞬态与节拍脉冲调制，强拍时浪峰明显抬升；每层有被浪峰限制的碎沫粒子和独立光晕。
- **中心玻璃球 / 潮汐反应堆**：内嵌「極」字，球内有随中频与时间流动的焦散纹理；球体发光、外圈刻度、旋转弧线与轨道光点。
- **节拍冲击环**：每个节拍从圆环外扩一圈，并在 1.25 秒内衰减；在天空和海面上方都能看到。
- **粒子与水面闪光**：强拍从圆环向外抛出带拖尾的发光粒子；海面中央有一条断续的受光反射带，随高频闪烁。
- **电影质感**：暗角、分层星场、轻微动态颗粒、顶部信息排版和底部时间码 / 进度轨；开头 0.36 秒和结尾约 1.2 秒做匹配音频的淡入淡出。
- **配色与字体**：深墨蓝夜空 + 青 / 紫 / 桃粉 / 琥珀霓虹；标题用 macOS 系统字体 Songti SC Bold，信息字用 Avenir Next Condensed，时间码用 DIN Alternate。

画面对应关系（音频与画面使用同一组节拍 / 频段特征）：

| 音频特征 | 视觉响应 |
|---|---|
| 64 段 FFT 包络 | 径向 128 柱、底部 64 柱 |
| 低频能量 + 瞬态 + 节拍衰减包络 | 海浪振幅、中心球光晕、粒子喷射 |
| 每个节拍的 onset / 强度 | 外扩冲击环、球体 / 频率柱脉冲 |
| 中频包络 | 球内焦散、背景紫光 |
| 高频包络 | 星点闪烁 |

## 视觉方向

概念名 **ABYSSAL BLOOM / 潮汐频率研究 01**：把演唱会录音想象成一只悬浮在夜海上方的「频谱反应堆」。中心放射的柱状图构成光环，九层霓虹浪线是它的潮汐谱，海浪、光粒、冲击环都从音频特征直接取样，而不是叠一个无关的酷炫背景。整体保持冷色夜空、暖白「極」字、青粉对撞的方向，主标题和元信息留在画面上方，给动态中心留空间。

## 校验结果

`analysis/verification.json` 由 `src/verify.py` 生成，全部 15 项检查通过：

- 解码视频全部 **1200 帧**，首帧 PTS = 0.0，末帧 PTS = 39.966667；帧间隔误差 **0 ms**，无缺帧。
- 视频编码确认为 **h264 / High / yuv420p / 1920×1080 / 30 fps / 40.0 s / 1200 帧**；颜色标签为 **BT.709**（tv 范围）。
- 音频为 **AAC-LC / 48 kHz / stereo / 40.0 s**；解码 PCM 为 1,920,000 采样点。
- 成片音轨与处理后的母带 WAV 对比：**对齐偏移 0 采样**，相关系数 0.99974；响度 −14.06 LUFS，真峰值 −3.63 dBTP。
- 全片添加并保留标题 / 艺人元数据；`moov` 位于 `mdat` 之前，适合渐进式播放。
- 全片 H.264 解码无错误；非首尾帧没有异常黑帧；抽检 12.40 s 帧相对渲染源 PSNR 为 35.87 dB。

## 文件结构

```text
deliverables/
  gokuraku_jodo_abyssal_bloom_40s_1080p.mp4   成片
  poster_abyssal_bloom.png                    封面 / 12.40 s 帧
  climax_selection.png                        高潮 40 秒选段图
  README.md                                   本说明
analysis/
  climax_selection.json                       选段指标、节拍表、候选项
  climax_selection.png                        选段总览（同上）
  verification.json                           成片技术校验报告
  loudness.json                               处理前后响度
  structure_overview.png                      整首歌结构分析图
src/
  select_climax.py                            高潮选段 + 图表
  prepare_assets.py                           截取 / 增益 / 特征提取
  tidal_renderer.py                           逐帧程序化视觉渲染器
  render_video.py                             多进程渲染 + libx264 / AAC 编码
  verify.py                                   MP4 容器 / 流 / 对齐校验
work/
  climax.wav                                  处理后的 40 秒母带（48 kHz）
  features.npz                                30 fps 音频特征
```

## 复现

在项目根目录执行（macOS；脚本使用系统字体路径）：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install numpy scipy librosa soundfile mutagen matplotlib \
  opencv-python-headless Pillow imageio-ffmpeg av

# 1. 选高潮 40 秒，2. 截取、响度处理、提取特征
.venv/bin/python src/select_climax.py
.venv/bin/python src/prepare_assets.py

# 3. 4 个进程逐帧渲染，原始 RGB 帧经管道送入 FFmpeg 编码
.venv/bin/python src/render_video.py --render --workers 4 --crf 16 --preset slow

# 4. 技术校验
.venv/bin/python src/verify.py
```

抽帧预览：

```bash
.venv/bin/python src/render_video.py --stills 3.0 12.0 24.0 34.0 --outdir previews
```

如更换歌曲，可先执行 `src/select_climax.py --input "music/另一首.mp3"`，再执行 `prepare_assets.py`；但 `tidal_renderer.py` 中的标题字、时间区间元信息和配色 / 视觉参数是按本次这版剪辑定制的，需要相应修改。`prepare_assets.py` 会刷新 `work/` 并重算特征。

## 开源检索与工具

制作前检索并参考了公开的音频可视化项目 / 文档，最后选择自写渲染器，没有直接复制其代码或使用其画面素材：

- [audiospectr](https://github.com/bradsec/audiospectr)：Python CLI，先做逐帧 FFT 预分析，再把原始帧流式送入 FFmpeg 输出 H.264 / AAC MP4。这个「离线分析 + 流式编码」的思路与我们的管线一致。
- [AudioVisualizer](https://github.com/bawfng04/AudioVisualizer)：把 MP3 变成可视化 MP4，提供 bins、colormap、bar width、smoothing、gravity 等频谱参数。它启发了我们对柱状频谱、包络平滑和峰值回落的取舍。
- [FFmpeg Waveforms and Audio Visualization 指南](https://github.com/josiahsiegel/claude-plugin-marketplace/blob/5a1b1123b9e50aa9a66a61005ca6fe012cc7442d/plugins/ffmpeg-effects/skills/ffmpeg-waveforms-visualization/SKILL.md) 与 [FFmpeg 滤镜文档](https://ffmpeg.org/ffmpeg-filters.html)：评估了 `showwaves`、`showcqt` 等现成滤镜；它们适合快速出片，但要做多层浪线、径向频谱、节拍冲击环和排版，自写渲染器更可控。
- 实际使用：[librosa](https://librosa.org/)（节拍、色度、频谱特征）、[OpenCV](https://opencv.org/)（光栅化）、[Pillow](https://python-pillow.org/)（文字、合成）、[FFmpeg](https://ffmpeg.org/)（H.264 / AAC）、[imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)（自带 FFmpeg 可执行文件）。

**素材说明**：成片没有使用网络照片、视频或现成模板。海浪、星点、球体焦散、频柱、粒子、冲击环、光晕全部由 `src/tidal_renderer.py` 程序化生成；字体为 macOS 本地系统字体。唯一的外部内容是你提供的音乐会录音。音乐及原录音的权利归原权利人所有，本剪辑适合作为个人 / 学习用途的视觉化练习；公开传播或商用前请自行确认录音授权。

## 备注

- 顶部标题使用官方日文写法「極楽浄土」；文件名与元数据保持可检索的 `GOKURAKU JODO` / `GARNiDELiA`。
- 这个版本的截取段不是源文件结尾：源曲在 227 秒后还有尾奏，所以成片末尾是完整的 1.3 秒音乐淡出。
- 生成日期：2026-12-22。
