# 最新版交付：更汹涌的海浪 + 中心玻璃球

> **第四轮追加**：七个其他高冲击方向（粒子黑洞、3D FFT 地形、流体铬球、分形隧道、墨烟、碎晶玻璃、Voxel 星球）也全部做成了独立成片，见 [README_forms.md](README_forms.md)。本文件保留第三轮海浪 / 玻璃球的说明。

第三轮修改（2026-12-22）：

- **海浪版重做**：波高动态从原来的约 0.72–1.36 倍提升到 **0.55–1.95 倍**，叠加交叉涌浪、浪尖飞沫、节拍地平线闪光、镜头推近与轻微震动；共 14 层浪线，视觉明显更凶。
- **新增中心玻璃球版**：半径 248px 的玻璃球，内部有流动的焦散等离子、玻璃高光与月牙反光、暗色玻璃边缘、彩色轮廓光、内嵌星尘；外圈 128 根径向频谱柱、刻度环、冲击波与节拍粒子。
- 两条新/新版视频仍保持**无歌曲主题背景**：画面中没有「极乐净土 / 極楽浄土 / 極」字样、字体标识、球内汉字、标题、BPM 卡片或时间码；只有深色中性背景与音频视觉元素。
- 频谱柱状图版和 40 秒独立音频沿用上一轮；旧的合并成片仍保留在目录中。

## 最新文件

| 文件 | 内容 | 状态 |
|---|---|---|
| [ocean_wave_40s_1080p.mp4](ocean_wave_40s_1080p.mp4) | **更新后的巨浪海面**，14 层浪线、浪尖飞沫、节拍镜头推进 | 58.25 MiB · 11.89 Mb/s |
| [glass_orb_40s_1080p.mp4](glass_orb_40s_1080p.mp4) | **新增中心玻璃球**，128 柱径向频谱、焦散、反光、冲击波、粒子 | 60.87 MiB · 12.44 Mb/s |
| [spectrum_bars_40s_1080p.mp4](spectrum_bars_40s_1080p.mp4) | 96 根对数频谱柱（沿用上一轮） | 27.26 MiB · 5.39 Mb/s |
| [climax_40s.wav](climax_40s.wav) / [climax_40s.mp3](climax_40s.mp3) | 40 秒高潮独立音频（48 kHz 立体声） | WAV 16-bit / MP3 320 kb/s |
| [poster_ocean.png](poster_ocean.png) | 新版海浪封面（成片 12.42 s 帧） | 1920×1080 |
| [poster_glass_orb.png](poster_glass_orb.png) | 中心玻璃球封面（成片 12.42 s 帧） | 1920×1080 |
| [视觉形式调研.md](视觉形式调研.md) | 其他高冲击形式调研与推荐 | 含 10+ 个开源参考 |

三条视频统一规格：**1920×1080 / 30 fps / 40.000 s / H.264 High@L4.2 / yuv420p / BT.709**，AAC-LC 48 kHz 立体声 320 kb/s，`moov` 前置。

## 海浪版：这轮改了什么

- 海面从画面上方约 1/3 处开始，14 层浪线由远及近分别使用 108–1110 px 波长、约 0.82–2.74 rad/s 的相位速度和逐层递增的振幅。
- 新波形函数加入 **低频 / 瞬态 / 节拍三路驱动的能量包络**：`0.54 + 0.62×bass + 0.30×onset + 0.55×beat`，限制在 0.55–1.95 倍；强拍前后波峰高度和浪形有明显跃变。
- 新增与鼓点同步的**交叉涌浪**：在原有主浪上叠加一组反向传播、经过相位扭曲的次级浪；浪线更不规则、更像暴风雨海面。
- 每个节拍在浪峰位置发射约 18–28 个飞沫粒子（按节拍强度取数量），带短拖尾、重力下落和辉光；覆盖 88 个节拍事件。
- 新增**镜头推近与轻微震动**：随低频和节拍在约 1.018–1.060 倍之间缩放，并带很小幅度旋转 / 平移，让浪的抬升更有重量。
- 地平线薄雾层在节拍时增亮，画面整体也在强拍短暂提亮约 3.5%。
- 保持无标题、无 HUD、无歌曲主题图案；配色仍是青 → 蓝 → 紫 → 桃粉 → 琥珀。

## 中心玻璃球版：画面构成

- 球心 `(960, 520)`，球半径 `248 px`；不使用任何文字或汉字，球内是纯粹的流体光效。
- **球体玻璃感**：半透明深色玻璃底 + 内缘暗带 + 双层玻璃轮廓 + 内圈柔光；左上角是倾斜软箱反光、月牙形窗光反光与星形高光，右下有第二道弧形反光。
- **球内焦散**：在 320×320 极坐标网格上实时计算多谐波焦散线（层流 + 旋涡 + 高频细丝），再放大到球面；受低音、中频、能量、瞬态和节拍共同调制，亮度和流动速度随音乐变化。
- **内嵌星尘**：42 颗微小光点围绕球心随机轨道运动并闪烁。
- **径向频谱**：128 根频谱柱从半径 280 一直向外伸出，最远约 404；左右镜像映射 64 个对数频段，青到粉渐变，末端有高光点、峰值尖刺与光晕。
- **轨道结构**：120 格刻度环、外轨细环、三段旋转弧线、一个绕行光点，都是中性仪表语言，不含 BPM / 时间。
- **能量事件**：每个节拍有一圈外扩冲击波（从半径约 438 扩散到 700，1.45 秒寿命）；节拍同时喷出约 13–20 个带拖尾光粒。
- **镜头**：轻微推进 + 偏移（约 1.015–1.045 倍），强化冲击力；全片普通帧的亮度变化、无黑帧。

## 校验结果

两份新/新版视频均由 `src/verify.py` 逐帧解码验证；各 15 项检查全部通过：

| 项目 | 海浪版（更新） | 中心玻璃球版（新增） |
|---|---|---|
| 解码帧数 / 时长 | 1200 / 40.000 s | 1200 / 40.000 s |
| PTS 首 / 末 | 0.0 / 39.966667 | 0.0 / 39.966667 |
| 帧间隔误差 | 0 ms | 0 ms |
| 视频码率 | 11.89 Mb/s | 12.44 Mb/s |
| 文件大小 | 61,078,726 B | 63,831,196 B |
| H.264 High@L4.2 / yuv420p / BT.709 | 通过 | 通过 |
| AAC-LC 48 kHz 立体声 320 kb/s | 通过 | 通过 |
| 音轨响度 / 真峰值 | −14.06 LUFS / −3.63 dBTP | −14.06 LUFS / −3.63 dBTP |
| 音轨对齐母带偏移 | 0 采样 | 0 采样 |
| faststart（moov 前置） | 通过 | 通过 |
| 全片解码错误 | 0 | 0 |
| 抽检 12.42 s 相对渲染源 PSNR | 37.51 dB | 39.91 dB |

校验报告：`analysis/verification_ocean.json`（已更新）与 `analysis/verification_glass.json`。频谱柱状图版的报告仍是 `analysis/verification_spectrum.json`，全部通过。独立音频校验在 `analysis/audio_clip_verification.json`：WAV 为 48 kHz / 16-bit / stereo / 40.0 s / −14.01 LUFS；MP3 为 320 kb/s / 40.0 s。

## 复现

```bash
# 只需重新编码视频时（work/climax.wav 与 work/features.npz 已存在）
.venv/bin/python src/render_solo.py --scene ocean --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene glass --render --workers 4 --crf 16 --preset slow

# 校验
.venv/bin/python src/verify.py deliverables/ocean_wave_40s_1080p.mp4 analysis/verification_ocean.json
.venv/bin/python src/verify.py deliverables/glass_orb_40s_1080p.mp4 analysis/verification_glass.json
```

从原始 MP3 重做全部内容：

```bash
.venv/bin/python src/select_climax.py
.venv/bin/python src/prepare_assets.py
.venv/bin/python src/export_audio.py
.venv/bin/python src/render_solo.py --scene ocean --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene spectrum --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene glass --render --workers 4 --crf 16 --preset slow
```

实现：`src/solo_renderer.py` 包含增强的 `OceanScene`（暴风浪 + 飞沫 + 镜头运动）与 `SpectrumScene`；`src/glass_renderer.py` 包含 `GlassSphereScene`；`src/render_solo.py` 支持 `--scene ocean|spectrum|glass`。

## 其他高冲击形式

完整调研见 [视觉形式调研.md](视觉形式调研.md)。优先推荐：

1. **粒子黑洞 / 吸积盘引力漩涡**：数万粒子螺旋坠入黑核，drop 时爆亮；冲击力最大。
2. **流体铬 / 铁磁流体球**：把当前玻璃球升级成镜面液态金属；与现有中心球构图最兼容。
3. **3D FFT 地形 / 峡谷穿越**：频谱历史形成向远处延伸的山脉，镜头飞行穿越；速度感最强。

备选还有 Butterchurn / MilkDrop 反馈分形隧道、体积烟墨、碎晶裂变和 voxel 音频星球。调研文档中附有公开项目链接与难度对比。

## 校验文件 SHA-256

```text
66df7aaa83e0f18bce048eef7072dbb2d60d5c47a8ccfab7b895ee270e56b33f  ocean_wave_40s_1080p.mp4
0d51198f64a90f5fdac5aa6238c05727952d7954e2e4c8c7dd3caed72dd22763  glass_orb_40s_1080p.mp4
e61c8da70378d4b9a40c4c1464c93b957fa40c002fafa0c67be1fbd27088d63a  poster_ocean.png
b4c9705f7d91c796111bd44acfc52ecfcc50440f6c5ac5fba44a1b581004aa4a  poster_glass_orb.png
```

（上一轮的 spectrum、独立音频和旧版合并成片未改动，仍可使用。）
