# 音乐频谱视觉化项目（极乐净土 + 青花瓷 + 歌唱祖国 + City of Stars）

> **视频不入库**：所有 `*.mp4` 只保存在本地，`.gitignore` 已忽略视频文件，git 不跟踪、也不推送。下文带 `.mp4` 的链接是本地文件相对路径；仓库内只保留源码、文档、海报图片与音频母带。

把 `music/` 中的演唱会 MP3 截成高潮 40 秒，用实时 FFT 频谱、海浪、频谱柱状图、中心玻璃球与粒子效果生成的 1080p 音乐视觉短片。

## 最新：歌唱祖国 · LED 频谱 · 光点动感完整版（3:08）

把同一套 dense-v3 光点动感算法用于《歌唱祖国》全曲 **188.301 秒**：音频电平驱动变速时钟 + 每帧 top2 上升光柱的弹道光点，**无歌词**，彩色 / 黑白各一支；按本曲的高音分布重新校准 dense-v2 的噪声参数（seed 492 / sigma 15.196，高音相关 0.799984）。

- [歌唱祖国 · 彩色光点动感版（完整版）](deliverables/gechangzuguo/gechangzuguo_led_spectrum_256_dense_v3_full_1080p.mp4)
- [歌唱祖国 · 黑白光点动感版（完整版）](deliverables/gechangzuguo/gechangzuguo_led_spectrum_bw_256_dense_v3_full_1080p.mp4)
- 封面：[彩色](deliverables/gechangzuguo/poster_gechangzuguo_dense_v3_color.png) · [黑白](deliverables/gechangzuguo/poster_gechangzuguo_dense_v3_bw.png)
- [算法原理详解](docs/qinghuaci_dense_v3_algorithm.md) · [动力学统计](analysis/gechangzuguo_led_dense_v3_dynamics.json) · [制作与校验说明](deliverables/gechangzuguo/README_gechangzuguo.md)

## 青花瓷 · LED 频谱 · 光点动感版（完整版 3:57）

在上一次 256 柱高音密集 v2 基础上只改光点运动：音频电平（energy + high + bass）驱动一条 **0.285×–1.307×** 的变速时钟，让整片光点的下落速度随响度变化；每帧找出上升量最大的 2 根光柱（≥6 px），从新柱顶以**上抛—回落**的弹道抛出一小群光点，力度结合上升量与音频并乘随机系数。**不带歌词**；只改 Python，C++ 未动。

- [青花瓷 · 彩色光点动感版（完整版）](deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v3_full_1080p.mp4)
- [青花瓷 · 黑白光点动感版（完整版）](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v3_full_1080p.mp4)
- 封面：[彩色](deliverables/qinghuaci/poster_qinghuaci_dense_v3_color.png) · [黑白](deliverables/qinghuaci/poster_qinghuaci_dense_v3_bw.png)
- [算法原理详解（完整版）](docs/qinghuaci_dense_v3_algorithm.md) · [动力学统计](analysis/qinghuaci_led_dense_v3_dynamics.json) · [制作与校验说明](deliverables/qinghuaci/README_qinghuaci.md)

## 青花瓷 · LED 频谱（完整版 3:57，彩色 / 黑白 / 歌词）

完整保留原曲 **237.20 秒**，按 256 条柱高音密集 v2 场景生成彩色、黑白、黑白带歌词三版；带歌词另有逐字变大版（唱到哪个字哪个字从 52→80 px，句末整句变大），共 5 支 1920×1080 / 30 fps / 7116 帧视频；全曲重新校准星尘噪声（σ=13.7，高音相关 0.801），四段配色拉伸到全曲。只改 Python，**C++ 程序未动**。

- [青花瓷 · 彩色完整版](deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v2_full_1080p.mp4)
- [青花瓷 · 黑白完整版](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_full_1080p.mp4)
- [青花瓷 · 黑白带歌词 · 逐字变大版](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_charprogress_full_1080p.mp4)（唱到哪个字哪个字变大，句末整句变大）
- [青花瓷 · 黑白带歌词 · 上一版整句字号进度](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_progress_full_1080p.mp4)
- [青花瓷 · 黑白带歌词 · 固定字号版](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_full_1080p.mp4)
- [制作与校验说明](deliverables/qinghuaci/README_qinghuaci.md)

## City of Stars · 五线谱在跳舞（40 秒高潮 · 1080p）

根据 [`music/la_la_land_-_city_of_stars_for_piano.pdf`](music/la_la_land_-_city_of_stars_for_piano.pdf) 的 3 页钢琴谱和 [`music/Lalaland_-_city_of_stars_(mp3.pm).m4a`](<music/Lalaland_-_city_of_stars_(mp3.pm).m4a>) 的 40 秒高潮段（40.031–80.031 秒，107.67 BPM）制作。成片为 **1920×1080 / 30 fps / 1200 帧 / 40.000 s / H.264 High@L4.2 / AAC 320k**；画面**只显示当前播放的一行五线谱**，舞者使用 16 个剪影舞步、每半拍换姿并每拍起跳（约 80–106 px），并带彩色小节高亮和节拍聚光。

- [City of Stars · 40 秒高潮 · 1080p 节拍舞蹈版](deliverables/lalaland/city_of_stars_sheet_dance_1920x1080_40s_dance_30fps.mp4)
- [5.65 秒跳跃峰值封面](deliverables/lalaland/poster_city_of_stars_sheet_dance_40s_dance.png)
- 音频：[40 秒高潮 MP3](deliverables/lalaland/city_of_stars_climax_40s.mp3) · [完整版 MP3](music/Lalaland_-_city_of_stars_full.mp3)
- [选段信息](analysis/climax_selection_lalaland.json) · [制作与校验说明](deliverables/lalaland/README_lalaland.md)

初版 40 秒单姿态版、早期 98 秒竖屏版（1080×2336）和 592×1280 同尺寸版仍保存在 [deliverables/lalaland](deliverables/lalaland/README_lalaland.md)。没有复刻抖音界面、账号水印、点赞评论或手机状态栏。

## 歌唱祖国 · LED 频谱（40 秒）

音源 [music/东方红合唱队 - 歌唱祖国.mp3](<music/东方红合唱队 - 歌唱祖国.mp3>)。沿用青花瓷最新 **256 条柱 · 高音密集 v2** 样式，生成彩色与黑白两支：

- [歌唱祖国 · 彩色成片](deliverables/gechangzuguo/gechangzuguo_led_spectrum_256_dense_v2_40s_1080p.mp4)
- [歌唱祖国 · 黑白成片](deliverables/gechangzuguo/gechangzuguo_led_spectrum_bw_256_dense_v2_40s_1080p.mp4)
- 封面：[彩色](deliverables/gechangzuguo/poster_gechangzuguo_led_256_dense_v2.png) · [黑白](deliverables/gechangzuguo/poster_gechangzuguo_led_bw_256_dense_v2.png)
- [40 秒母带 WAV](deliverables/gechangzuguo/gechangzuguo_climax_40s.wav) · [320k MP3](deliverables/gechangzuguo/gechangzuguo_climax_40s.mp3)
- [制作与校验说明](deliverables/gechangzuguo/README_gechangzuguo.md)

选段 143.197–183.197 秒（2:23.2–3:03.2，112.35 BPM，73 拍）。画面含 256 条柱、随机下落光点、24 颗随机游走萤火，以及每帧 20–100 颗的高音星尘；本曲通过 seed 492 / sigma 13.0 将星尘数量与高音能量的相关系数校准到 **0.800**。

## 青花瓷 · LED 频谱（40 秒）

音源 [music/周杰伦-青花瓷.mp3](music/周杰伦-青花瓷.mp3)，按参考视频 `music/4_1798022654.mp4` 的暗场 LED 频谱 / 彩虹列 / 冰蓝 / 镜面倒影效果，重新制作了 40 秒 1080p 成片：

- [青花瓷 LED 频谱成片（彩色细柱版）](deliverables/qinghuaci/qinghuaci_led_spectrum_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（黑白投影版）](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（黑白 · 灵动光点版）](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_lively_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（512 条柱 · 彩色 · 随机光点版）](deliverables/qinghuaci/qinghuaci_led_spectrum_512_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（512 条柱 · 黑白 · 随机光点版）](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_512_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（512 条柱 · 彩色 · 节奏飘落版）](deliverables/qinghuaci/qinghuaci_led_spectrum_512_rhythm_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（512 条柱 · 黑白 · 节奏飘落版）](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_512_rhythm_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（256 条柱 · 彩色 · 随机游走版）](deliverables/qinghuaci/qinghuaci_led_spectrum_256_walk_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（256 条柱 · 黑白 · 随机游走版）](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_walk_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（256 条柱 · 彩色 · 高音密集版）](deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（256 条柱 · 黑白 · 高音密集版）](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（256 条柱 · 彩色 · 高音密集 v2）](deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v2_40s_1080p.mp4)
- [青花瓷 LED 频谱成片（256 条柱 · 黑白 · 高音密集 v2）](deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_40s_1080p.mp4)
- [彩色版封面（彩虹列模式）](deliverables/qinghuaci/poster_qinghuaci_led.png) · [黑白版封面](deliverables/qinghuaci/poster_qinghuaci_led_bw.png)
- [40 秒母带 WAV](deliverables/qinghuaci/qinghuaci_climax_40s.wav) · [320k MP3](deliverables/qinghuaci/qinghuaci_climax_40s.mp3)
- [制作与校验说明](deliverables/qinghuaci/README_qinghuaci.md)

选段为原曲 173.198–213.198 秒（2:53.2–3:33.2，107.67 BPM，72 拍）；画面有三段 LED 配色自动切换和下方镜面反射，无参考视频的水印、时钟或 OSD 文字。柱子已加细到 256 条；另有专为黑白投影做的灰度版 `led_bw`（不依赖色相，纯灰度、对比度略升），以及保留原黑白版、新增漂浮明灭白点的 `led_bw_lively` 版。追加 **512 条柱**的彩色 `led_512` 与黑白 `led_bw_512` 版：柱顶光点左右轻摆、明显闪烁，画面空白处增加每帧随机闪点和节拍跳点。**节奏飘落版** `led_512_rhythm` / `led_bw_512_rhythm` 让每颗下落光点速度独立随机（约 18–310 px/s），并由节拍脉冲驱动同步加速。**256 条柱 · 随机游走版** `led_256_walk` / `led_bw_256_walk` 回到 256 条柱，将下落速度分布拉宽到约 9–540 px/s，并新增 24 颗随节拍加速的随机游走萤火。**256 条柱 · 高音密集版** `led_256_dense` / `led_bw_256_dense` 再增加由高音包络驱动的随机星尘。最新 **高音密集 v2** `led_256_dense_v2` / `led_bw_256_dense_v2` 把星尘改为每帧新增 20–100 颗（全片 79,966 颗），与高音能量的相关系数为 0.800；旧版全部保留。

## 第四轮新增：七个方向，七支成片

按「每个方向都做一个」完成，统一 1920×1080 / 30 fps / 40 s / H.264 High@L4.2 / AAC 320 kb/s：

- [粒子黑洞 / 吸积盘](deliverables/forms/particle_blackhole_40s_1080p.mp4)
- [3D FFT 地形](deliverables/forms/fft_terrain_40s_1080p.mp4)
- [流体铬 / 铁磁流体球](deliverables/forms/liquid_chrome_40s_1080p.mp4)
- [MilkDrop 式分形隧道](deliverables/forms/milkdrop_tunnel_40s_1080p.mp4)
- [体积墨烟](deliverables/forms/ink_smoke_40s_1080p.mp4)
- [碎晶玻璃](deliverables/forms/crystal_shatter_40s_1080p.mp4)
- [Voxel 音频星球](deliverables/forms/voxel_planet_40s_1080p.mp4)

合集说明与校验：[deliverables/README_forms.md](deliverables/README_forms.md) · 封面和校验和：[deliverables/forms](deliverables/forms)

## C++ 库（RK3588 / Android NDK r26d）

将「音频 → 玻璃球 / 频谱柱」两个场景的渲染流程移植为纯 C++17 共享库，零第三方运行时，输出 1080p RGBA 帧给 MediaCodec：

- 源码、C ABI、宿主 CLI 与 NDK 构建：[cpp/README.md](cpp/README.md)
- 公开头文件：[cpp/include/musicviz/musicviz.h](cpp/include/musicviz/musicviz.h)
- RK3588 接入与 JNI 示例：[cpp/docs/rk3588.md](cpp/docs/rk3588.md)

已在 NDK r26d 下交叉编译出 arm64-v8a `libmusicviz.so` 并通过宿主 40 秒成片校验；尚未在 RK3588 真机实测。

## 第三轮：更汹涌的海浪 + 中心玻璃球

- 海浪版：[ocean_wave_40s_1080p.mp4](deliverables/ocean_wave_40s_1080p.mp4)（14 层浪线、交叉涌浪、节拍飞沫、镜头推进）
- 中心玻璃球版：[glass_orb_40s_1080p.mp4](deliverables/glass_orb_40s_1080p.mp4)（焦散等离子球体 + 128 柱径向频谱）
- 频谱柱状图版：[spectrum_bars_40s_1080p.mp4](deliverables/spectrum_bars_40s_1080p.mp4)（96 根对数频率柱）
- 独立音频：[climax_40s.wav](deliverables/climax_40s.wav)（48 kHz / 16-bit 立体声）· [climax_40s.mp3](deliverables/climax_40s.mp3)（320 kb/s）
- 封面：[海浪版](deliverables/poster_ocean.png) · [玻璃球版](deliverables/poster_glass_orb.png) · [频谱版](deliverables/poster_spectrum.png)
- [最新版制作与校验说明](deliverables/README_v3.md)
- [其他高冲击视觉形式调研](deliverables/视觉形式调研.md)

三条视频均为 1920×1080 / 30 fps / 40.000 s / H.264 High@L4.2 / yuv420p / BT.709，AAC-LC 48 kHz 立体声 320 kb/s。视频画面不含「极乐净土 / 極楽浄土 / 極」等歌曲主题元素，只保留中性深色背景与纯音频视觉。

## 已有版本（保留）

- 第二轮分离版记录（海浪、频谱、独立音频）：[deliverables/README_split.md](deliverables/README_split.md)（其中海浪的校验值已被第三轮新版取代）
- 第一版合并成片：[gokuraku_jodo_abyssal_bloom_40s_1080p.mp4](deliverables/gokuraku_jodo_abyssal_bloom_40s_1080p.mp4) · [说明](deliverables/README.md) · [封面](deliverables/poster_abyssal_bloom.png)
- 高潮选段图：[deliverables/climax_selection.png](deliverables/climax_selection.png)

## 复现

```bash
python3 -m venv .venv
.venv/bin/python -m pip install numpy scipy librosa soundfile mutagen matplotlib \
  opencv-python-headless Pillow imageio-ffmpeg av

# 如需从原始 MP3 重做选段 / 音频 / 特征：
# .venv/bin/python src/select_climax.py
# .venv/bin/python src/prepare_assets.py
# .venv/bin/python src/export_audio.py

.venv/bin/python src/render_solo.py --scene ocean --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene spectrum --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene glass --render --workers 4 --crf 16 --preset slow

# 第四轮七个方向
.venv/bin/python src/render_solo.py --scene blackhole --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene terrain --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene chrome --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene tunnel --render --workers 4 --crf 19 --preset slow
.venv/bin/python src/render_solo.py --scene crystal --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene voxel --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene ink --render --workers 1 --crf 16 --preset slow

# 青花瓷 LED 频谱（选段 / 母带 / 特征 / 成片）
.venv/bin/python src/prepare_track.py \
  --input music/周杰伦-青花瓷.mp3 \
  --selection analysis/climax_selection_qinghuaci.json \
  --wav work/qinghuaci_climax.wav --features work/qinghuaci_features.npz \
  --loudness analysis/qinghuaci_loudness.json
.venv/bin/python src/render_solo.py --scene led --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_bw --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_bw_lively --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_512 --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_bw_512 --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_512_rhythm --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_bw_512_rhythm --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_256_walk --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_bw_256_walk --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_256_dense --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_bw_256_dense --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_256_dense_v2 --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene led_bw_256_dense_v2 --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_bw_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_bw_lively_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_lively.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_512_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_512.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_bw_512_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_512.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_512_rhythm_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_512_rhythm.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_bw_512_rhythm_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_512_rhythm.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_256_walk_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_256_walk.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_walk_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_256_walk.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_256_dense.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_256_dense.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v2_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_256_dense_v2.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_256_dense_v2.json work/qinghuaci_climax.wav

.venv/bin/python src/verify.py deliverables/ocean_wave_40s_1080p.mp4 analysis/verification_ocean.json
.venv/bin/python src/verify.py deliverables/spectrum_bars_40s_1080p.mp4 analysis/verification_spectrum.json
.venv/bin/python src/verify.py deliverables/glass_orb_40s_1080p.mp4 analysis/verification_glass.json
```

完整方法论、素材来源和检查项见 [deliverables/README_forms.md](deliverables/README_forms.md) 与 [deliverables/README_v3.md](deliverables/README_v3.md)。
