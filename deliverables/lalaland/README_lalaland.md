# City of Stars · 五线谱在跳舞（竖屏）

> **视频不入库**：本目录的 `*.mp4` 只保存在本地，`.gitignore` 已忽略，git 不跟踪也不推送。本文中的 `.mp4` 链接是本地相对路径；仓库只保留源码、文档、封面图和资产。

参考：`music/12_1798031588.mp4`（592×1280 手机竖屏录屏）。这里的成片借鉴了它的核心构图：暖色纸面、滚动的五线谱、站在谱表上的小舞者剪影、随节拍跳动的聚光与色块。
素材：[`music/la_la_land_-_city_of_stars_for_piano.pdf`](../../music/la_la_land_-_city_of_stars_for_piano.pdf)（3 页、14 个 grand staff、61 个检测到的小节）与
[`music/Lalaland_-_city_of_stars_(mp3.pm).m4a`](../../music/Lalaland_-_city_of_stars_%28mp3.pm%29.m4a)（98.36 秒）。
没有复刻抖音账号名、水印、点赞/评论/分享计数或手机状态栏；录屏原片只作风格参考，没有把它的画面作为成片素材。

## 最新：40 秒高潮 · 1920×1080（当前行 + 节拍舞蹈）

按后续要求重做的主版：`select_climax.py` 从 m4a 选出的 **40.031–80.031 秒**高潮段，输出 **1920×1080 / 30 fps / 1200 帧 / 40.000 s / H.264 High@L4.2 / AAC 320k**。

- **只显示当前播放的行**：画面中只有当前的一个 grand staff system，居中、约占满宽度；前后行和淡出的残影都不画。换行时当前行淡出、下一行淡入。
- **舞者会跟着节奏跳舞**：从参考录屏 4.4–8.0 秒抽出的 **16 个连续剪影**，按检测到的拍点做成循环舞步——每半拍换一个姿势，8 拍完成一个循环；每个拍点叠加约 0.54 秒的抛物线上跳（**80–106 px**，随能量变化）和轻微倾身。动画节拍分析检出 60 个 beat。
- **40 秒高潮**：选段 40.031–80.031 s，107.67 BPM（选段 JSON 记 72 拍）；响度归一后 −14.01 LUFS、true peak −4.75 dBTP、gain −4.34 dB。
- **当前小节高亮**：沿用 7 色轮换的当前/前两小节色块，但只落在当前这一行。

- [40 秒 1080p 舞蹈版视频（最新）](city_of_stars_sheet_dance_1920x1080_40s_dance_30fps.mp4)
- [5.65 秒跳跃峰值封面（舞蹈版）](poster_city_of_stars_sheet_dance_40s_dance.png)
- [初版 40 秒单姿态版](city_of_stars_sheet_dance_1920x1080_40s_30fps.mp4) · [初版封面](poster_city_of_stars_sheet_dance_1080p_40s.png)
- [选段 JSON](../../analysis/climax_selection_lalaland.json) · [选段图](../../analysis/climax_selection_lalaland.png)
- [响度测量](../../analysis/lalaland_loudness.json)
- [40 秒节拍分析](../../analysis/lalaland_dance_40s_analysis.json)
- [40 秒高潮 MP3](city_of_stars_climax_40s.mp3) · [完整版 MP3](../../music/Lalaland_-_city_of_stars_full.mp3)
- [舞蹈版校验报告](../../analysis/verification_city_of_stars_sheet_dance_40s_dance_1080p.json) · [初版校验](../../analysis/verification_city_of_stars_sheet_dance_40s_1080p.json)

验证：**1200 帧 / 30 fps / 40.000 s**，H.264 High@L4.2、1920×1080、yuv420p、BT.709、AAC 48 kHz 立体声、faststart、元数据齐全、全片解码无错误；`all_checks_pass: true`。舞蹈版文件大小 18,553,370 B / 3.42 Mb/s；初版 18,464,610 B / 3.40 Mb/s。16 个舞姿 alpha 在 `assets/lalaland_dancer_poses/`。

## 早期 98 秒竖屏版（保留）

### 成片

| 文件 | 说明 |
|---|---|
| [city_of_stars_sheet_dance_1080x2336_30fps.mp4](city_of_stars_sheet_dance_1080x2336_30fps.mp4) | **主成片**：1080×2336 / 30 fps / 98.367 s / H.264 High@L5.0 / AAC 44.1k 立体声 |
| [city_of_stars_sheet_dance_592x1280_30fps.mp4](city_of_stars_sheet_dance_592x1280_30fps.mp4) | **与录屏同尺寸**的 592×1280 版（由主成片缩编） |
| [poster_city_of_stars_sheet_dance.png](poster_city_of_stars_sheet_dance.png) | 20.00 秒封面：彩色小节块、舞者、节拍光晕 |
| [poster_city_of_stars_sheet_dance_title.png](poster_city_of_stars_sheet_dance_title.png) | 1.60 秒片头标题封面 |
| [SHA256SUMS](SHA256SUMS) | 以上四个文件的校验和 |

## 画面

- **连续五线谱**：将 PDF 的 14 个 grand staff / 61 个检测到的小节裁成宽条，用竖直滚动轨道连成「一条五线谱的长卷」。滚动时间按小节数分配；每到一个 system 自动平滑切过去。
- **舞者**：从参考录屏里抠出的 `assets/lalaland_dancer_mask.png` 小剪影，站在当前 system 的顶线附近；沿当前小节从左走到右，遇到拍点会轻轻跃起并轻微倾斜。
- **节拍**：对 m4a 用 librosa 做 beat track，检测到 107.67 BPM / 151 个拍点；拍点生成 0.23 秒衰减的脉冲，驱动聚光亮度、舞者弹跳、背景光斑和色块强度。
- **小节高亮**：当前小节及其前 2 小节用 7 色轮换的半透明色块着色，像落下的彩色残影；色块来自检测到的真实 barline，而不是固定宽度的假分段。
- **色调**：从奶油色/金色晨光 → 粉紫 → 深紫/橙色落日；深色段把谱线和音符转为米白色，并且下沿有一条细进度条。
- **片头**：0–1.7 秒为主题标题卡（La La Land · City of Stars · 爱乐之城 · A Piano Sheet Dance），1.7–2.15 淡出到背景，2.12–2.50 淡入五线谱；2.35 秒起开始滚动。
- **片尾**：最后 1.15 秒淡出。

画面没有把参考录屏的手机界面放进成片，因此是一个干净的竖屏「五线谱在跳舞」版本。

## 音频分析

- `src/prepare_dance_audio.py` 用 `imageio-ffmpeg` 解码 m4a，22050 Hz 单声道分析，30 fps 对齐到 2951 帧
- m4a：98.3598 秒；分析 tempo **107.67 BPM**，151 个 beat；能量、亮度、onset 都做了 0–1 归一化
- 分析结果：[`analysis/lalaland_dance_analysis.json`](../../analysis/lalaland_dance_analysis.json)
- 小节检测结果：[`analysis/lalaland_sheet_systems.json`](../../analysis/lalaland_sheet_systems.json)
- 成片音频：原 m4a 的 AAC-LC 44.1 kHz 立体声 192 kb/s 直接 copy，不重编码

## 校验

`analysis/verification_city_of_stars_sheet_dance.json`：**两版全部检查通过**（`all_checks_pass: true`）。

- 两版都是 2951 帧 / 30 fps / 98.366667 s，H.264 High、yuv420p、BT.709（primaries / transfer / matrix = 1）
- 主成片 1080×2336（宽高比与参考 592×1280 相同）；参考同尺寸版 592×1280
- AAC 44.1 kHz 双声道；faststart（moov 在 mdat 前）；title / artist / album / comment 元数据齐全
- ffmpeg 全片解码检查无 stderr
- 主成片 53,146,401 B / 4.12 Mb/s；592×1280 版 23,896,376 B / 1.74 Mb/s

## 复现

```bash
# 1) 解码 m4a 并准备节拍 / 能量特征（同时写 analysis/lalaland_dance_analysis.json）
.venv/bin/python src/prepare_dance_audio.py \
  --audio 'music/Lalaland_-_city_of_stars_(mp3.pm).m4a' \
  --wav work/lalaland_audio_22k.wav \
  --features work/lalaland_dance_features.npz \
  --json analysis/lalaland_dance_analysis.json

# 2) 渲染 1080×2336 主成片（依赖 pymupdf：.venv/bin/python -m pip install pymupdf）
.venv/bin/python src/render_sheet_dance.py --render --workers 4 --crf 17 --preset slow

# 3) 生成与参考录屏同尺寸的 592×1280 版
FF=$(.venv/bin/python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')
"$FF" -i deliverables/lalaland/city_of_stars_sheet_dance_1080x2336_30fps.mp4 \
  -vf 'scale=592:1280:flags=lanczos' -c:v libx264 -preset medium -crf 18 \
  -profile:v high -level:v 3.1 -pix_fmt yuv420p -threads 4 -c:a copy \
  -movflags +faststart -metadata 'title=City of Stars — Piano Sheet Dance (La La Land)' \
  -metadata 'artist=Justin Hurwitz · Piano arrangement RowanMusic' \
  deliverables/lalaland/city_of_stars_sheet_dance_592x1280_30fps.mp4
```

`src/render_sheet_dance.py` 用 `pymupdf` 把 3 页 PDF 渲染成 2× 灰度图、检测 staff system 与 barline；舞者 alpha mask 在 `assets/lalaland_dancer_mask.png`。

### 40 秒 1080p 版复现

```bash
# 用上面第 1 步解出的 22k wav 做 40 秒高潮选段
.venv/bin/python src/select_climax.py \
  --input work/lalaland_audio_22k.wav \
  --json analysis/climax_selection_lalaland.json \
  --plot analysis/climax_selection_lalaland.png

# 裁选段、0.35s 淡入 / 1.3s 淡出、响度归一化、标准特征
.venv/bin/python src/prepare_track.py \
  --input 'music/Lalaland_-_city_of_stars_(mp3.pm).m4a' \
  --selection analysis/climax_selection_lalaland.json \
  --wav work/lalaland_climax.wav \
  --features work/lalaland_features.npz \
  --loudness analysis/lalaland_loudness.json

# 为 40 秒版本重新对齐拍点 / 能量特征
.venv/bin/python src/prepare_dance_audio.py \
  --audio work/lalaland_climax.wav \
  --wav work/lalaland_climax_22k.wav \
  --features work/lalaland_dance_40s_features.npz \
  --json analysis/lalaland_dance_40s_analysis.json

# 1920×1080、只显示当前一行、每拍跳跃
.venv/bin/python src/render_sheet_dance.py \
  --features work/lalaland_dance_40s_features.npz \
  --audio work/lalaland_climax.wav \
  --width 1920 --height 1080 --single-line \
  --render --workers 4 --crf 17 --preset slow \
  --output deliverables/lalaland/city_of_stars_sheet_dance_1920x1080_40s_dance_30fps.mp4
```
