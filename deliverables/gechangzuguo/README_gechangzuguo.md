# 歌唱祖国 · LED 频谱（40 秒）

> **视频不入库**：本目录的 `*.mp4` 只保存在本地，`.gitignore` 已忽略，git 不跟踪也不推送。本文中的 `.mp4` 链接是本地相对路径；仓库只保留文档、封面图和音频母带。

音源：`music/东方红合唱队 - 歌唱祖国.mp3`（188.301 秒）。
视觉：沿用青花瓷最新版的 **256 条柱 · 高音密集 v2**（`led_256_dense_v2` / `led_bw_256_dense_v2`），彩色与黑白各一支，规格同样为 1920×1080 / 30 fps / 40.000 s / H.264 / AAC 320k。

## 成片

| 文件 | 说明 |
|---|---|
| [gechangzuguo_led_spectrum_256_dense_v2_40s_1080p.mp4](gechangzuguo_led_spectrum_256_dense_v2_40s_1080p.mp4) | **彩色 · 高音密集 v2** |
| [gechangzuguo_led_spectrum_bw_256_dense_v2_40s_1080p.mp4](gechangzuguo_led_spectrum_bw_256_dense_v2_40s_1080p.mp4) | **黑白投影 · 高音密集 v2** |
| [poster_gechangzuguo_led_256_dense_v2.png](poster_gechangzuguo_led_256_dense_v2.png) | 彩色版 4.80 秒高音段封面 |
| [poster_gechangzuguo_led_bw_256_dense_v2.png](poster_gechangzuguo_led_bw_256_dense_v2.png) | 黑白版 4.80 秒高音段封面 |
| [gechangzuguo_climax_40s.wav](gechangzuguo_climax_40s.wav) | 40 秒 48 kHz / 16-bit 立体声母带 |
| [gechangzuguo_climax_40s.mp3](gechangzuguo_climax_40s.mp3) | 40 秒高潮音频，320 kbps / 48 kHz / 立体声 MP3 |
| [SHA256SUMS](SHA256SUMS) | 以上文件的校验和 |

## 选段与音频

- 选段由 `src/select_climax.py` 自动选出的 40 秒高潮段：**143.197–183.197 秒**（2:23.2–3:03.2）
- **112.35 BPM**，段内 73 个拍点；原曲 188.301 秒
- 选段前后：−9.16 LUFS → −14.00 LUFS，增益 −4.84 dB；true peak −5.69 dBTP
- 成片解码响度 **−14.01 LUFS**，true peak −5.68 dBTP
- 选段：`analysis/climax_selection_gechangzuguo.json` / `.png`
- 响度测量：`analysis/gechangzuguo_loudness.json`
- 特征文件：`work/gechangzuguo_features.npz`（不进入 git）；裁剪后母带：`work/gechangzuguo_climax.wav`

## 画面参数

- LED 柱：**256 条**，柱宽约 5.2 px，1.4 px 暗缝；三段配色自动切换；倒影、柔光、节拍光点都在
- 下落光点：每拍 18–27 颗，速度服从加宽后的对数正态分布，平均约 80 px/s；逐粒随机节拍响应
- 屏幕随机游走萤火：24 颗，随机转向，随节拍加速
- 高音密集 v2 星尘：**每帧随机新增 20–100 颗**（全片 79,198 颗），平均值 66.0 颗；每帧数量与 `high` 包络的皮尔逊相关系数为 **0.799987（记为 0.800）**
  - 分布：10%–90% 分位 36–94 颗；20–100 颗均落在规定范围内
  - 本曲的 `high` 分布与青花瓷不同，因此用 `--dense-v2-seed 492 --dense-v2-sigma 13.0` 校准相关至 0.800
  - 统计：`analysis/gechangzuguo_led_256_dense_v2_sparks.json`
- 黑白版是严格灰度（封面色度差 0）；彩色版保留配色切换

## 校验

`analysis/verification_gechangzuguo_led_256_dense_v2.json` 与 `analysis/verification_gechangzuguo_led_bw_256_dense_v2.json`：**两支都 15/15 通过**。

- 1920×1080、30 fps、1200 帧、40.000 s、PTS 规则；H.264 High@L4.2、yuv420p、BT.709
- AAC-LC 48 kHz 双声道、约 −14 LUFS、true peak ≤ −1 dBTP；faststart
- 与实际合用的 `work/gechangzuguo_climax.wav` 比对：音画偏移 **0.0 ms**，相关系数 **0.999992**
- 全片 `ffmpeg -f null -` 解码无错误
- 彩色版 34,486,705 B / 6.64 Mb/s；黑白版 27,020,748 B / 5.15 Mb/s
- 元数据：title 为 `歌唱祖国 — LED Spectrum 256 ...`，artist 为 `东方红合唱队`，album 为 `歌唱祖国 — LED Spectrum Study`

## 复现

```bash
# 1) 选 40 秒段
.venv/bin/python src/select_climax.py \
  --input 'music/东方红合唱队 - 歌唱祖国.mp3' \
  --json analysis/climax_selection_gechangzuguo.json \
  --plot analysis/climax_selection_gechangzuguo.png

# 2) 裁剪、淡入淡出、响度归一化、提取特征
.venv/bin/python src/prepare_track.py \
  --input 'music/东方红合唱队 - 歌唱祖国.mp3' \
  --selection analysis/climax_selection_gechangzuguo.json \
  --wav work/gechangzuguo_climax.wav \
  --features work/gechangzuguo_features.npz \
  --loudness analysis/gechangzuguo_loudness.json

# 3) 渲染彩色 / 黑白（本曲专用的 dense-v2 噪声参数）
.venv/bin/python src/render_solo.py --scene led_256_dense_v2 \
  --features work/gechangzuguo_features.npz \
  --audio work/gechangzuguo_climax.wav \
  --dense-v2-seed 492 --dense-v2-sigma 13.0 \
  --title '歌唱祖国 — LED Spectrum 256 (20–100 Treble Sparks per Frame, 40s)' \
  --artist '东方红合唱队' --album '歌唱祖国 — LED Spectrum Study' \
  --comment '256-column colour LED spectrum for 歌唱祖国 with 20–100 new treble sparks per frame, 0.80 high-energy correlation.' \
  --render --workers 4 --crf 16 --preset slow \
  --output deliverables/gechangzuguo/gechangzuguo_led_spectrum_256_dense_v2_40s_1080p.mp4

.venv/bin/python src/render_solo.py --scene led_bw_256_dense_v2 \
  --features work/gechangzuguo_features.npz \
  --audio work/gechangzuguo_climax.wav \
  --dense-v2-seed 492 --dense-v2-sigma 13.0 \
  --title '歌唱祖国 — LED Spectrum 256 (Monochrome, 20–100 Treble Sparks per Frame, 40s)' \
  --artist '东方红合唱队' --album '歌唱祖国 — LED Spectrum Study' \
  --comment '256-column monochrome LED spectrum for 歌唱祖国 with 20–100 new treble sparks per frame, 0.80 high-energy correlation.' \
  --render --workers 4 --crf 16 --preset slow \
  --output deliverables/gechangzuguo/gechangzuguo_led_spectrum_bw_256_dense_v2_40s_1080p.mp4

# 4) 校验
.venv/bin/python src/verify.py \
  deliverables/gechangzuguo/gechangzuguo_led_spectrum_256_dense_v2_40s_1080p.mp4 \
  analysis/verification_gechangzuguo_led_256_dense_v2.json work/gechangzuguo_climax.wav
.venv/bin/python src/verify.py \
  deliverables/gechangzuguo/gechangzuguo_led_spectrum_bw_256_dense_v2_40s_1080p.mp4 \
  analysis/verification_gechangzuguo_led_bw_256_dense_v2.json work/gechangzuguo_climax.wav
```

完整画面/光点设计说明见 [青花瓷 LED 频谱的 README](../qinghuaci/README_qinghuaci.md)。
