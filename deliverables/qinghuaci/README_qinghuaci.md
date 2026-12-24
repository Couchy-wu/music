# 青花瓷 · LED 频谱（40 秒 + 3:57 完整版 + 光点动感版）

> **视频不入库**：本目录的 `*.mp4` 只保存在本地，`.gitignore` 已忽略，git 不跟踪也不推送。本文中的 `.mp4` 链接是本地相对路径；仓库只保留文档、封面图和音频母带。

新音源：`music/周杰伦-青花瓷.mp3`（原曲 237.2 秒）。
参考效果：`music/4_1798022654.mp4`（黑暗场景里的横向 LED 频谱、按高度变色、彩虹列与镜面倒影）。

这版把参考里的视觉语言重新做成了 1080p 程序化场景：**没有抖音水印、没有手机时钟、没有「颜色:14」之类的 OSD 文字**；画面只保留 LED 频谱主体、发光粉尘、顶部峰值光点和下沿的镜面反射。

> **2026-12-23 修订**：柱子从 160 条加细到 **256 条**（柱宽约 5.2 px），并新增专门为 **黑白投影** 优化的 `led_bw` 场景：高度由灰度渐变表达、无彩虹配色依赖、对比度更高。本次只重做了这个 LED 频谱效果，其他场景没有重渲染，C++ 代码没有改动。

> **2026-12-23 追加**：原文件一律保留。另增 `led_bw_lively`（**黑白 · 灵动光点版**）：在 `led_bw` 之上让柱顶的白色峰值点上下浮动、明暗闪烁，并把节拍光点改成带正弦摆动、引力弧线和四芒闪光的萤火粒子，静音拍间也有缓慢的浮尘。原 `led_bw` 的静态白点版、256 条彩色版、参考视频都没有删除或覆盖。

> **2026-12-23 再次追加**：原文件全部保留，新增 **512 条柱**的彩色与黑白两支（`led_512`、`led_bw_512`）。柱子数量翻倍、柱宽约 2.48 px；柱顶点进一步左右轻摆并大幅闪烁，画面空白处加入每帧随机闪点和节拍随机跳点，光点更多也更灵动。

> **2026-12-23 再次追加（节奏飘落版）**：原文件全部保留，新增 `led_512_rhythm` 与 `led_bw_512_rhythm` 两支。每颗下落光点的速度独立随机（约 18–310 px/s，中位 81 px/s），并由一条随节拍脉冲加速的“下落时钟”驱动——节奏到来时一起加速，粒子之间仍各有快慢。

> **2026-12-23 最新（256 条柱 · 随机游走版）**：光柱回到 **256 条**；下落光点速度分布进一步拉宽（约 9–540 px/s，中位 79.5），并增加每颗独立的节拍响应随机量；屏幕上新增 24 颗持续随机游走的萤火，每帧随机转向、随节拍加速，彩色和黑白各一支。

> **2026-12-23 最新（256 条柱 · 高音密集版）**：在随机游走版之上增加由高音能量驱动的星尘——不再固定一柱一点；高音段每一帧随机多出 0–13 颗（高音能量四分位均值 4.26 对比低音区 0.40），并优先落在右侧高频区，彩色和黑白各一支。

> **2026-12-23 最新（高音密集版 v2）**：按确认把星尘数量改成 **每帧随机新增 20–100 颗**（实际为 20–100）；全片 79,966 颗；新增数量与高音包络的皮尔逊相关系数校准为 **0.800**。彩色和黑白各重新生成一支，旧的高音密集版保留。

> **2026-12-24 完整版**：按“青花瓷完整版，彩色 / 黑白 / 黑白带歌词，C++ 程序不改”的要求，完整保留原曲 **237.20 秒**，新增 3 支 1080p 视频。复用 256 条柱高音密集 v2 的 Python LED 场景，按整曲重新校准星尘噪声（σ=13.7，高音相关 **0.801**，全片 **485,129** 颗）并把四段配色按原比例拉伸到全曲；黑白带歌词版叠加从 MP3 内嵌 LRC（ID3 TEXT，GBK 解码）取得的 40 句歌词。**没有改动 C++ 源程序。**

> **2026-12-24 字号进度版**：按确认保留固定字号歌词版，另生成一版 **逐句字号进度**：每句歌词从 **52 px** 线性放大到 **80 px**，下一句出现时重新从小号开始，字号直接显示本句播放进度；不重渲染频谱，只把新 ASS 字幕烧录到原黑白完整版。新视频 `..._lyrics_progress_full_1080p.mp4`，旧固定字号版保留。**C++ 仍未改动。**

> **2026-12-24 逐字变大版（修正）**：按更正要求，字号进度改成**逐字**：唱到哪个字，哪个字从 52 px 放大到 80 px 并保持大号，还没唱到的字保持小号；到句末整句都变成大号，下一句重新从小号开始。原来的整句同步放大版与固定字号版都保留。只重编码带歌词视频，频谱、音频与 C++ 均未改动。

> **2026-12-24 光点动感版（dense v3）**：在 256 柱高音密集 v2 上只改光点运动，不改频谱/音频/C++。① 用音频电平（energy + high + bass）生成一条归一化的**变速时钟**，整片密集光点的下落速度随音乐由 0.285× 到 1.307× 连续变化；每颗再保留随机 vy/重力抖动。② 每帧找出**上升量最大的两根光柱**（上升 ≥6 px），从新柱顶向上**抛出带重力的小光点和短拖尾**；力度混合上升量与音频，再乘 0.62–1.58 的随机系数。旧完整版、歌词版全部保留。

## 最新：光点动感版（完整版 3:57.20）

| 文件 | 说明 |
|---|---|
| [qinghuaci_led_spectrum_256_dense_v3_full_1080p.mp4](qinghuaci_led_spectrum_256_dense_v3_full_1080p.mp4) | **彩色 · 光点动感版**：256 柱高音密集 v2 + 音频变速 + 柱顶抛射 |
| [qinghuaci_led_spectrum_bw_256_dense_v3_full_1080p.mp4](qinghuaci_led_spectrum_bw_256_dense_v3_full_1080p.mp4) | **黑白 · 光点动感版**：同规格纯灰度 |
| [poster_qinghuaci_dense_v3_color.png](poster_qinghuaci_dense_v3_color.png) · [poster_qinghuaci_dense_v3_bw.png](poster_qinghuaci_dense_v3_bw.png) | 光点动感版封面 |
| [dense-v3 动力学统计](../../analysis/qinghuaci_led_dense_v3_dynamics.json) | 音频时钟、抛射数量/速度/寿命与随机参数 |
| [彩色校验](../../analysis/verification_qinghuaci_led_256_dense_v3_full.json) · [黑白校验](../../analysis/verification_qinghuaci_led_bw_256_dense_v3_full.json) | 完整版容器/音画/解码检查 |
| [算法原理详解（独立文档）](../../docs/qinghuaci_dense_v3_algorithm.md) | 从特征、公式、随机项到渲染流程的完整说明 |

- **音频变速时钟**：`rate = 0.35 + 1.30 × (0.55·energy + 0.25·high + 0.20·bass_abs)`，再归一化到均值 1.0；实际范围 **0.285×–1.307×**，与 energy 的 r=0.978。Dense-v2 的每颗光点用积分后的时钟代替原始时间下落，所以响度高的段落整片光点更快，安静段变慢。
- **柱顶抛射**：每帧取上升量最大的 2 根光柱，只有上升 ≥6 px 才触发；`force = 0.25 + 0.35·min(1,rise/40) + 0.45·(0.5·energy + 0.3·bass_abs + 0.2·high)`，再乘逐粒子 lognormal(0,0.22) 截断 0.62–1.58 的随机系数。初速为 `-(140 + 420·force)` px/s，重力 520–760 px/s²，回到原柱顶时结束。
- **实测**：全曲 **44,079** 个抛射光点（6.19 个/帧，平均同时 304 个，峰值 415）；初速均值 **511 px/s**（169–885），寿命均值 1.62 s（最长 3.38 s）；dense-v2 的 20–100 颗/帧与 0.801 相关性保持不变。每个光点有独立的横向随机初速、上抛-下落弧线、拖尾与闪烁。
- **保留项**：dense-v2 的 20–100 颗/帧光尘、题头峰值、萤火、音律下落与游走层仍按原版开启；光线/配色/字幕文件不动，本版**不带歌词**。

验证：彩色 **19/19**、黑白 **20/20** 项检查全部通过。两版均为 1920×1080 / 30 fps / 7116 帧 / 237.200 s / H.264 High@L4.2 / yuv420p / BT.709 / AAC 48 kHz 立体声 320k / faststart，全片解码无错误，音画同步 0 ms，响度 −14.02 LUFS、true peak −1.92 dBTP。彩色 **230,487,011 B（7.45 Mb/s）**、黑白 **187,629,259 B（6.00 Mb/s）**；抽查的彩色帧有真实色彩，黑白最大 RGB 通道差为 0。

## 完整版（3:57.20，上一版，保留）

| 文件 | 说明 |
|---|---|
| [qinghuaci_led_spectrum_256_dense_v2_full_1080p.mp4](qinghuaci_led_spectrum_256_dense_v2_full_1080p.mp4) | **彩色完整版**：1920×1080 / 30 fps / 7116 帧 / 237.200 s / H.264 High@L4.2 / AAC 320 kbps |
| [qinghuaci_led_spectrum_bw_256_dense_v2_full_1080p.mp4](qinghuaci_led_spectrum_bw_256_dense_v2_full_1080p.mp4) | **黑白完整版**：同规格纯灰度 LED 频谱 |
| [qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_charprogress_full_1080p.mp4](qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_charprogress_full_1080p.mp4) | **黑白带歌词 · 逐字变大版（最新）**：唱到哪个字哪个字 52 → 80 px，句末整句变大 |
| [qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_progress_full_1080p.mp4](qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_progress_full_1080p.mp4) | **黑白带歌词 · 整句字号进度（上一版，保留）**：每句 52 → 80 px，下一句重置 |
| [qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_full_1080p.mp4](qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_full_1080p.mp4) | **黑白带歌词 · 固定字号版（保留）**：62 px 固定字号，旧字幕版 |
| [poster_qinghuaci_full_color.png](poster_qinghuaci_full_color.png) · [poster_qinghuaci_full_bw.png](poster_qinghuaci_full_bw.png) · [poster_qinghuaci_full_bw_lyrics.png](poster_qinghuaci_full_bw_lyrics.png) · [poster_qinghuaci_full_bw_lyrics_progress.png](poster_qinghuaci_full_bw_lyrics_progress.png) · [poster_qinghuaci_full_bw_lyrics_charprogress.png](poster_qinghuaci_full_bw_lyrics_charprogress.png) | 完整版封面 |

- **全曲不裁剪**：源 MP3 237.20 秒 → 48 kHz / 16-bit 立体声 WAV；0.35 s 淡入、1.3 s 淡出；响度 −11.84 → **−14.00 LUFS**（增益 −2.16 dB，true peak −1.96 dBTP）。全片 7116 帧、410 个 beat（105.88 BPM）。
- **配色时间轴**：沿用 40 秒版的 26 / 25.5 / 25.5 / 23% 比例并拉伸到全曲 —— 热力 0–61.67 s、彩虹 61.67–122.16 s、冰蓝 122.16–182.64 s、热力 182.64–237.20 s。
- **歌词**：来自音频文件内嵌的 `ID3 TEXT` LRC（不是重新听写）；`latin-1 → GBK` 解码后 40 句。首句 00:21.97，末句 03:32.40；每句自然长句保持 3–6.5 秒，换句/长间奏留白。`.ass` 字幕用 Songti SC 白字黑边；左上角常驻「周杰伦 · 青花瓷」与词曲编信息，字幕在片头/片尾与视频一起淡入淡出。上一版整句字号进度版每句用 ASS `\fs52 → \fs80` 的整句动画，实测墨迹宽度 **672 → 809 → 958 px**，见 [上一版测量](../../analysis/qinghuaci_lyrics_font_progress.json)。
- **逐字变大（最新）**：原 LRC 只有句级时间戳，按每句显示时长 ÷ 字符数等分每字时刻；唱到哪个字，该字用 ASS `\t` 从 52 px 放大到 80 px 并保持，还没唱到的字保持小号，句末整句 80 px。首句在 22.3 / 23.0 / 24.0 / 25.5 s 的已变大字数实测为 **1 → 3 → 7 → 12**，墨迹宽度 **675 → 752 → 837 → 976 px**，见 [逐字进度测量](../../analysis/qinghuaci_lyrics_charprogress.json)。句末留约 0.2 s 整句大写后再淡出。
- **分析文件**：[全曲分析](../../analysis/qinghuaci_full_analysis.json) · [全曲选段/beat](../../analysis/qinghuaci_full_selection.json) · [响度](../../analysis/qinghuaci_full_loudness.json) · [歌词时间轴](../../analysis/qinghuaci_full_lyrics.json) · [ASS 字幕](../../analysis/qinghuaci_full_lyrics.ass) · [星尘统计](../../analysis/qinghuaci_led_256_dense_v2_full_sparks.json)
- **校验**：[彩色](../../analysis/verification_qinghuaci_led_256_dense_v2_full.json) · [黑白](../../analysis/verification_qinghuaci_led_bw_256_dense_v2_full.json) · [黑白带歌词（固定字号）](../../analysis/verification_qinghuaci_led_bw_256_dense_v2_lyrics_full.json) · [黑白带歌词（整句字号进度）](../../analysis/verification_qinghuaci_led_bw_256_dense_v2_lyrics_progress_full.json) · [黑白带歌词（逐字变大）](../../analysis/verification_qinghuaci_led_bw_256_dense_v2_lyrics_charprogress_full.json)

验证：彩色 **19/19**、黑白 **20/20**、黑白带歌词固定字号 **22/22**、整句字号进度 **22/22**、逐字变大 **22/22** 项检查全部通过。五版均为 7116 帧 / 30 fps / 237.200 s、H.264 High@L4.2、1920×1080、yuv420p、BT.709、AAC 48 kHz 立体声 320k、faststart、全片解码无错误；解码音频 −14.02 LUFS / true peak −1.92 dBTP，与 48 kHz 母带相关 0.999941、同步偏移 0 ms。黑白各版的抽查帧最大 RGB 通道差为 0；逐字变大版在 25.8 s 的字幕区平均像素差 13.52，而在 15.0 s 间奏仅 0.035，确认歌词只在对应时间出现。文件大小：彩色 196,712,847 B（6.31 Mb/s）· 黑白 156,659,831 B（4.96 Mb/s）· 固定字号歌词 154,505,958 B（4.89 Mb/s）· 整句字号进度 168,858,047 B（5.37 Mb/s）· 逐字变大 161,151,098 B（5.11 Mb/s）。

## 成片

| 文件 | 说明 |
|---|---|
| [qinghuaci_led_spectrum_40s_1080p.mp4](qinghuaci_led_spectrum_40s_1080p.mp4) | **彩色版（256 条细柱）**：1920×1080 / 30 fps / 40.000 s / H.264 High@L4.2 / AAC 320 kb/s |
| [qinghuaci_led_spectrum_bw_40s_1080p.mp4](qinghuaci_led_spectrum_bw_40s_1080p.mp4) | **黑白投影版（256 条细柱）**：同样的时长/规格，纯灰度、无 hue 依赖 |
| [qinghuaci_led_spectrum_bw_lively_40s_1080p.mp4](qinghuaci_led_spectrum_bw_lively_40s_1080p.mp4) | **黑白 · 灵动光点版**：保留原黑白版，此文件为追加；白点更活跃 |
| [qinghuaci_led_spectrum_512_40s_1080p.mp4](qinghuaci_led_spectrum_512_40s_1080p.mp4) | **512 条柱 · 彩色 · 随机光点版**（新增） |
| [qinghuaci_led_spectrum_bw_512_40s_1080p.mp4](qinghuaci_led_spectrum_bw_512_40s_1080p.mp4) | **512 条柱 · 黑白投影 · 随机光点版**（新增） |
| [qinghuaci_led_spectrum_512_rhythm_40s_1080p.mp4](qinghuaci_led_spectrum_512_rhythm_40s_1080p.mp4) | **512 条柱 · 彩色 · 节奏飘落版**（新增） |
| [qinghuaci_led_spectrum_bw_512_rhythm_40s_1080p.mp4](qinghuaci_led_spectrum_bw_512_rhythm_40s_1080p.mp4) | **512 条柱 · 黑白投影 · 节奏飘落版**（新增） |
| [qinghuaci_led_spectrum_256_walk_40s_1080p.mp4](qinghuaci_led_spectrum_256_walk_40s_1080p.mp4) | **256 条柱 · 彩色 · 随机游走版**（最新） |
| [qinghuaci_led_spectrum_bw_256_walk_40s_1080p.mp4](qinghuaci_led_spectrum_bw_256_walk_40s_1080p.mp4) | **256 条柱 · 黑白投影 · 随机游走版**（最新） |
| [qinghuaci_led_spectrum_256_dense_40s_1080p.mp4](qinghuaci_led_spectrum_256_dense_40s_1080p.mp4) | **256 条柱 · 彩色 · 高音密集版**（旧版，0–13 颗/帧） |
| [qinghuaci_led_spectrum_bw_256_dense_40s_1080p.mp4](qinghuaci_led_spectrum_bw_256_dense_40s_1080p.mp4) | **256 条柱 · 黑白投影 · 高音密集版**（旧版，0–13 颗/帧） |
| [qinghuaci_led_spectrum_256_dense_v2_40s_1080p.mp4](qinghuaci_led_spectrum_256_dense_v2_40s_1080p.mp4) | **256 条柱 · 彩色 · 高音密集 v2**（最新，20–100 颗/帧，相关 0.800） |
| [qinghuaci_led_spectrum_bw_256_dense_v2_40s_1080p.mp4](qinghuaci_led_spectrum_bw_256_dense_v2_40s_1080p.mp4) | **256 条柱 · 黑白投影 · 高音密集 v2**（最新，20–100 颗/帧，相关 0.800） |
| [poster_qinghuaci_led.png](poster_qinghuaci_led.png) | 彩色版 12.42 秒（彩虹列模式）封面 |
| [poster_qinghuaci_led_bw.png](poster_qinghuaci_led_bw.png) | 黑白投影版 12.42 秒封面 |
| [poster_qinghuaci_led_bw_lively.png](poster_qinghuaci_led_bw_lively.png) | 黑白 · 灵动光点版 12.42 秒封面 |
| [poster_qinghuaci_led_512.png](poster_qinghuaci_led_512.png) | 512 条柱彩色版 12.42 秒封面 |
| [poster_qinghuaci_led_bw_512.png](poster_qinghuaci_led_bw_512.png) | 512 条柱黑白版 12.42 秒封面 |
| [poster_qinghuaci_led_512_rhythm.png](poster_qinghuaci_led_512_rhythm.png) | 512 条柱彩色节奏飘落版 12.42 秒封面 |
| [poster_qinghuaci_led_bw_512_rhythm.png](poster_qinghuaci_led_bw_512_rhythm.png) | 512 条柱黑白节奏飘落版 12.42 秒封面 |
| [poster_qinghuaci_led_256_walk.png](poster_qinghuaci_led_256_walk.png) | 256 条柱彩色随机游走版 12.42 秒封面 |
| [poster_qinghuaci_led_bw_256_walk.png](poster_qinghuaci_led_bw_256_walk.png) | 256 条柱黑白随机游走版 12.42 秒封面 |
| [poster_qinghuaci_led_256_dense.png](poster_qinghuaci_led_256_dense.png) | 256 条柱彩色高音密集版 37.23 秒封面（高音段） |
| [poster_qinghuaci_led_bw_256_dense.png](poster_qinghuaci_led_bw_256_dense.png) | 256 条柱黑白高音密集版 37.23 秒封面（高音段） |
| [poster_qinghuaci_led_256_dense_v2.png](poster_qinghuaci_led_256_dense_v2.png) | 256 条柱彩色高音密集 v2 的 37.23 秒封面 |
| [poster_qinghuaci_led_bw_256_dense_v2.png](poster_qinghuaci_led_bw_256_dense_v2.png) | 256 条柱黑白高音密集 v2 的 37.23 秒封面 |
| [qinghuaci_climax_40s.wav](qinghuaci_climax_40s.wav) | 用于成片的 48 kHz / 16-bit / 立体声裁剪母带 |
| [qinghuaci_climax_40s.mp3](qinghuaci_climax_40s.mp3) | 40 秒高潮音频，320 kbps / 48 kHz / 立体声 MP3 |
| [SHA256SUMS](SHA256SUMS) | 以上文件的校验和 |

## 音源与选段

- 使用 `src/select_climax.py` 的同一套「能量 + 频谱质心 + 通量 + 色度新颖度 + 拍点对齐」选段逻辑，对青花瓷全曲分析：
  - 选段：**173.198 → 213.198 秒**（原曲 2:53.2–3:33.2）
  - 107.67 BPM，72 个拍点
  - 40 秒里有冷色与暖色段，正好容纳多种 LED 配色
- 音频流程和之前一样：48 kHz 双声道；0.35 s 淡入、1.3 s 淡出；按 EBU R128 调整约 −14 LUFS；
  - 调整前 → 后：`−10.30 → −14.00 LUFS`，增益 **−3.70 dB**，true peak **−3.50 dBTP**
  - 成片解码后的整体响度 **−14.03 LUFS**，true peak **−3.59 dBTP**
- 原始 `work/climax.wav` / `work/features.npz` 没有改动，旧版极乐净土成片全部保留。
- 选段 JSON / 曲线：[analysis/climax_selection_qinghuaci.json](../../analysis/climax_selection_qinghuaci.json) · [analysis/climax_selection_qinghuaci.png](../../analysis/climax_selection_qinghuaci.png)
- 新音源的特征文件是 `work/qinghuaci_features.npz`（不进入 git），由 `src/prepare_track.py` 生成。

## 画面设计

`src/led_spectrum_scene.py`（彩色场景名 `led`，黑白场景名 `led_bw`）：

- **256 条**对数频段 LED 柱（初版 160 条），由 64 段 `v64` 插值得到，左右从低频→高频；槽宽 6.56 px，留 1.4 px 暗缝，柱宽约 5.2 px；
- 每个柱子有白色顶帽、独立峰值保持短线、4px 行扫描线（配合细柱的 LED 质感）；节拍会有少量向上飘的脉冲光点；
- 背景是黑场，带非常轻的蓝绿色舞台雾和底部反射光；柱体有柔光 bloom；
- 频谱下方是从频谱本体镜像、模糊并逐渐淡出的倒影，模拟参考视频的发光台面反射；
- 配色按段落自动切换（1 秒交叉淡化）：
  - `0–10.4 s`：**热力渐变** — 底部深蓝→青→绿→金→橙，峰值越高的柱越暖（参考的「颜色4」气质）；
  - `10.4–20.6 s`：**彩虹列** — 按横向位置从黄→青→蓝→紫→洋红的连续棱镜色谱（参考「颜色12/14」）；
  - `20.6–30.8 s`：**冰蓝 / 粉白** — 深蓝底、青白中段、粉紫高峰（参考「颜色2」）；
  - `30.8–40 s`：回到热力渐变收尾，并在最后 1.3 秒淡出。
- 画面没有文字、标题、水印、时钟或歌名；元数据里 title 为 `QINGHUACI — LED Spectrum Display (40s)`，artist 为 `周杰伦`。

### 黑白投影优化

`led_bw` 不是把彩色成片简单去色，而是从亮度层面重新绘制：

- 所有柱子统一用**高度灰度渐变**（底部约 16/255，中段约 96–142，顶部白色 255），不依赖色相区分高低；
- 仍保留 256 条细柱、白色顶帽、峰值短线、扫描线与倒影，但关掉三套彩色主题切换；
- 全帧转为严格灰度（R=G=B），背景保持近黑，亮度对比略作提升（`(gray−5)×1.06`），方便黑白投影机输出；
- 实测：封面像素 `max(R,G,B)−min(R,G,B) = 0`，全画面中位亮度约 2–3/255（黑场），高亮峰值接近 255。

### 灵动光点版（`led_bw_lively`）

在 `led_bw` 原版不变的前提下，额外做了一版更活跃的白色光点：

- **柱顶峰值点**：每一颗白色峰值短线有独立的上下浮动（约 ±2–3 px）和亮度闪烁，偶尔在顶端再冒出一个小亮点（四芒闪光）；
- **节拍光点**：数量由约 5–17 个/拍增加到约 8–25 个/拍；每颗粒子多了一个正弦横向摆动、1.4–4.2 rad/s 的摆动频率、亮度闪烁和重力弧线，飞行轨迹不再是直线；
- **拍间浮尘**：每 4 帧从当前较高的柱子随机放出 1–2 个更小更暗的光粒；这样两次拍之间上方也一直有轻微流动，不会显得定格；
- 亮度仍为严格灰度：全帧 `max(R,G,B)−min(R,G,B) = 0`；背景保持黑场，光点没有压掉频谱主体。

本版只是新增文件，不覆盖 `led`（彩色细柱）和 `led_bw`（原黑白静态白点版）。如果要回到最初的 160 条粗柱版本，它在 git 提交 `f10c818` 的历史里仍可取出。

### 512 条柱 · 随机跳动光点版（`led_512` / `led_bw_512`）

在原版本之外再追加的一版，**彩色和黑白同步**使用同一套光点升级：

- 柱子 **256 → 512 条**（槽宽 3.28 px，暗缝 0.8 px，柱宽约 2.48 px）；峰值短线的半宽相应缩到 1.1 px，避免 512 根柱互相粘连；
- 光柱顶部的峰值点：上下浮动扩大到约 ±3.8 px，新增左右轻摆（±1.15 px），闪烁幅度加大，并继续在亮起时冒出小闪光点；
- 节拍柱顶粒子：每拍约 8–25 个（原来约 5–17 个），仍然带正弦弯摆和重力弧线；
- **新增随机闪点**：每帧在画面上方随机冒出 1–2 个很短的闪烁点（亮约 0.13–0.54 s，快速抖动并消失）；
- **新增节拍随机跳点**：每个节拍在上半屏随机位置放 8–24 个大一点的跳动光点，随机横向/向上速度和重力弧线，部分带四芒星闪光；
- 黑白版仍为严格灰度；色彩版保留 3 段配色自动切换。

在当前 12.42 s 抽帧上可数到的活跃光点由旧版约 46 个增加到约 79 个（约 +72%）。不会覆盖旧的 256 条柱版本。

### 节奏飘落版（`led_512_rhythm` / `led_bw_512_rhythm`）

针对“下落速度要随机、又要与节奏关联”的需求，在 512 条柱的灵动版之上另加了一层节拍驱动的下落粒子：

- 每个节拍从上半屏撒出 **18–27 颗**下落光点（72 拍共 1631 颗），每颗有自己的尺寸、亮度、摆动和生命周期；
- 每颗光点的**基础下落速度独立随机**：对数正态分布，实际采样约 **18–310 px/s**（10% 分位 40.8，中位 81，90% 分位 157.6），不是统一速度；
- 另有一条累计的“下落时钟”：速率 = `0.68 + 0.22×energy + 0.18×bass_abs + 0.72×beat_pulse`；
  - 平均速率约 1.016（保持原有整体速度），幅度 0.703–1.601；
  - 与节拍脉冲的相关系数 **0.903**；节拍到来时所有正在下落的光点同步加速，节拍间歇时放缓；
  - 已有柱顶/节拍粒子的重力项也改用这条时钟，因此在强拍处下落都会更有“冲一下”的感觉，但每颗粒子的基础重力仍是随机值。
- 下落的粒子带有随机正弦横摆、亮度闪烁、拖尾和四芒闪光；彩色版按 x 位置取色，黑白版仍为严格灰度（封面色度差为 0）。
- 速度统计保存在 `analysis/qinghuaci_led_512_rhythm_motion.json`。

### 256 条柱 · 随机游走版（`led_256_walk` / `led_bw_256_walk`）

这一版把光柱数量调回 **256 条**（槽宽 6.56 px，1.4 px 暗缝，柱宽约 5.2 px），光点升级同时应用到彩色和黑白：

- **下落速度更随机**：对数正态分布的双轴加宽（sigma 从 0.52 提高到 0.84），并加入每颗 0.72–1.30 的随机速度抖动；
  - 实际 1631 颗的采样范围 **9–540 px/s**；10% 分位 26.9、中位 79.5、90% 分位 241.1（上一版是 40.8 / 81 / 157.6）；
  - 每颗另有独立节拍响应量 `beat_gain`（10%–90% 分位 0.37–1.73）：同样一个拍，有的只轻微加速，有的突然变快；
  - 共享的下落时钟与节拍脉冲相关系数仍为 **0.903**，保证整体跟拍。
- **随机游走光点**：屏幕上方新增 24 颗持续游走的萤火（2–3 px）；
  - 每帧随机转向，节拍时刻叠加额外随机转向和向前冲刺；平均步长 0.88–2.32 px/帧，平均步长与拍点脉冲相关系数 **0.575**；
  - 碰到越界边界会反射，亮度随节拍脉冲和自身闪烁相位变化，并带一帧拖尾与四芒闪光；
  - 它们与 1631 颗节拍下落点、原有的随机闪点同时存在，画面上半区会一直有随机的游走和明灭。
- 黑白版继续是严格灰度（封面色度差 0），彩色版保留三段配色切换；旧版全部保留。
- 统计：`analysis/qinghuaci_led_256_walk_motion.json`。

### 256 条柱 · 高音密集版（`led_256_dense` / `led_bw_256_dense`）

在 256 条柱随机游走版之上，把额外的光点数量交给 **高音能量** 控制，不再坚持“一柱一点”的固定关系：

- 归一化高音包络 `boost = clip((high − 0.30) / 0.65, 0, 1)`；每帧的额外星尘数量用泊松分布抽样，均值
  `0.20 + 9.0 × boost^1.9 × (0.65 + 0.65 × beat_pulse)`：
  - 全片 2440 颗额外星尘，每帧 0–13 颗，341 帧没有额外星尘；
  - 高音能量最高四分位的平均 4.26 颗/帧，最低四分位只有 0.40 颗/帧；
  - 星尘数量与 `high` 的相关系数 **0.667**，与拍点脉冲的相关系数 0.307，强拍和强高音叠加时最密。
- 这些星尘与 256 根柱子没有一一对应：62% 随机落在右侧高频区（后 45% 柱子上方），其余 38% 随机散在全屏上方；每颗有独立尺寸、摆动、亮度闪烁和生命周期。
- 原有的随机游走萤火、节拍下落光点、柱顶白点仍然保留；原有 512 条柱版本也不受影响。
- 黑白版仍是严格灰度，彩色版保留三段配色；封面为 37.23 秒的高音段（与其它封面的 12.42 秒不同，便于看到密集星尘）。
- 统计：`analysis/qinghuaci_led_256_dense_sparks.json`。

### 高音密集版 v2（`led_256_dense_v2` / `led_bw_256_dense_v2`）

按确认把高音星尘的数量改为 **每帧随机新增 20–100 颗**，并重新生成彩色与黑白：

- 每帧新增数量 `= clip(round(20 + 80 × high + N(0, 10.5)), 20, 100)`；
  - 实测最小 20、最大 100、平均 66.64；10%–90% 分位 43–88；
  - 全片共 **79,966 颗**（20–100 颗 × 1200 帧；比旧高音密集版的 2440 颗多约 32 倍）；
  - **新生成光点数量与 high 包络的皮尔逊相关系数 = 0.79992（报告中记为 0.800）**。
- 粒子寿命 0.14–0.48 秒，按出生帧分桶绘制；同时可见的额外星尘平均约 614 颗，最大 851 颗（含全部存活粒子，不只是新生成的）；
- 位置与旧版相同：62% 落在右侧高频区，38% 全屏上方随机；尺寸、摆动、亮度闪烁、部分四芒闪光各自独立；
- 原有的随机游走萤火、节拍下落光点、原有 512 条柱版本等全部保留，旧高音密集版也保留。
- 统计：`analysis/qinghuaci_led_256_dense_v2_sparks.json`。

## 校验

`analysis/verification_qinghuaci_led.json`、`analysis/verification_qinghuaci_led_bw.json`、`analysis/verification_qinghuaci_led_bw_lively.json`、`analysis/verification_qinghuaci_led_512.json`、`analysis/verification_qinghuaci_led_bw_512.json`、`analysis/verification_qinghuaci_led_512_rhythm.json`、`analysis/verification_qinghuaci_led_bw_512_rhythm.json`、`analysis/verification_qinghuaci_led_256_walk.json`、`analysis/verification_qinghuaci_led_bw_256_walk.json`、`analysis/verification_qinghuaci_led_256_dense.json`、`analysis/verification_qinghuaci_led_bw_256_dense.json`、`analysis/verification_qinghuaci_led_256_dense_v2.json`、`analysis/verification_qinghuaci_led_bw_256_dense_v2.json`：**十三支都 15/15 全部通过**。

- 1920×1080、30 fps、1200 帧、40.000 s、PTS 规则
- H.264 High@L4.2、yuv420p、BT.709
- AAC-LC 48 kHz 双声道、约 −14 LUFS、true peak ≤ −1 dBTP
- faststart，`moov` 在 `mdat` 前
- title / artist 元数据存在
- 与实际合用的 `work/qinghuaci_climax.wav` 比对：各支音画偏移均为 **0.0 ms**，相关系数均 **0.999913**
- 全片 `ffmpeg -f null -` 解码无错误
- 彩色版 28,293,699 B / 5.33 Mb/s；黑白版 20,751,886 B / 3.82 Mb/s；黑白灵动版 21,601,558 B / 3.99 Mb/s
- 512 条柱彩色版 33,359,359 B / 6.34 Mb/s；512 条柱黑白版 25,987,582 B / 4.86 Mb/s
- 512 条柱彩色节奏飘落版 34,186,723 B / 6.50 Mb/s；512 条柱黑白节奏飘落版 26,741,949 B / 5.02 Mb/s
- 256 条柱彩色随机游走版 31,737,531 B / 6.01 Mb/s；256 条柱黑白随机游走版 23,928,506 B / 4.45 Mb/s
- 256 条柱彩色高音密集版 32,163,146 B / 6.10 Mb/s；256 条柱黑白高音密集版 24,339,935 B / 4.54 Mb/s
- 256 条柱彩色高音密集 v2 35,706,094 B / 6.81 Mb/s；256 条柱黑白高音密集 v2 27,884,912 B / 5.24 Mb/s

## 复现

```bash
# 1) 选 40 秒段（已生成可直接跳过）
.venv/bin/python src/select_climax.py \
  --input 'music/周杰伦-青花瓷.mp3' \
  --json analysis/climax_selection_qinghuaci.json \
  --plot analysis/climax_selection_qinghuaci.png

# 2) 裁剪、去首尾、淡入淡出、响度归一化、提取特征
.venv/bin/python src/prepare_track.py \
  --input 'music/周杰伦-青花瓷.mp3' \
  --selection analysis/climax_selection_qinghuaci.json \
  --wav work/qinghuaci_climax.wav \
  --features work/qinghuaci_features.npz \
  --loudness analysis/qinghuaci_loudness.json

# 3) 渲染成片：彩色细柱版 + 黑白投影版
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

# 4) 校验（verify.py 第 3 个参数是参考的 48 kHz 母带）
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_lively_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_lively.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_512_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_512.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_512_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_512.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_512_rhythm_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_512_rhythm.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_512_rhythm_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_512_rhythm.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_256_walk_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_256_walk.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_walk_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_256_walk.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_256_dense.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_256_dense.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v2_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_256_dense_v2.json work/qinghuaci_climax.wav
.venv/bin/python src/verify.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_40s_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_256_dense_v2.json work/qinghuaci_climax.wav
```

`render_solo.py` 为 `led`、`led_bw`、`led_bw_lively`、`led_512`、`led_bw_512`、`led_512_rhythm`、`led_bw_512_rhythm`、`led_256_walk`、`led_bw_256_walk`、`led_256_dense`、`led_bw_256_dense`、`led_256_dense_v2`、`led_bw_256_dense_v2` 读取 `work/qinghuaci_features.npz`、混入 `work/qinghuaci_climax.wav`；也可以用 `--features` / `--audio` 指定别的路径。

### 完整版复现（3:57.20）

```bash
# 1) 全曲解码、-14 LUFS、0.35s/1.3s 淡入淡出、全曲 64 段特征和 410 个 beat
.venv/bin/python src/prepare_full_track.py --input 'music/周杰伦-青花瓷.mp3'

# 2) 从 MP3 内嵌 ID3 TEXT 抽歌词，生成 JSON 时间轴 + ASS 字幕
.venv/bin/python src/make_qinghuaci_lyrics.py --input 'music/周杰伦-青花瓷.mp3'

# 3) 全曲彩色 / 黑白；旧的 40s 场景为 1200 帧，完整版自动使用 7116 帧
.venv/bin/python src/render_solo.py --scene led_256_dense_v2 \
  --features work/qinghuaci_full_features.npz --audio work/qinghuaci_full.wav \
  --dense-v2-sigma 13.7 --render --workers 8 --crf 16 --preset slow \
  --output deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v2_full_1080p.mp4
.venv/bin/python src/render_solo.py --scene led_bw_256_dense_v2 \
  --features work/qinghuaci_full_features.npz --audio work/qinghuaci_full.wav \
  --dense-v2-sigma 13.7 --render --workers 8 --crf 16 --preset slow \
  --output deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_full_1080p.mp4

# 4) 黑白 → 黑白带歌词逐字变大版（默认 --mode char；只重编码视频，音频直接 copy）
FF=$(.venv/bin/python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')
"$FF" -hide_banner -loglevel warning -y \
  -i deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_full_1080p.mp4 \
  -vf 'ass=analysis/qinghuaci_full_lyrics.ass:fontsdir=/System/Library/Fonts/Supplemental' \
  -c:v libx264 -preset slow -crf 16 -profile:v high -level:v 4.2 \
  -x264-params keyint=60:min-keyint=30:scenecut=0:aq-mode=3 -pix_fmt yuv420p \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv \
  -c:a copy -t 237.200 -movflags +faststart \
  -metadata 'title=青花瓷 — LED 频谱 256 柱（黑白 · 歌词 · 逐字变大 · 完整版）' \
  -metadata 'artist=周杰伦' -metadata 'album=青花瓷 — LED Spectrum Study' \
  -metadata 'comment=Monochrome full-song LED spectrum; each sung lyric character grows from 52 to 80 px, so the whole line is large by its end.' \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_charprogress_full_1080p.mp4

# 5) 校验（完整版）
.venv/bin/python src/verify_full_qinghuaci.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v2_full_1080p.mp4 \
  analysis/verification_qinghuaci_led_256_dense_v2_full.json
.venv/bin/python src/verify_full_qinghuaci.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_full_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_256_dense_v2_full.json --monochrome
.venv/bin/python src/verify_full_qinghuaci.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_lyrics_charprogress_full_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_256_dense_v2_lyrics_charprogress_full.json \
  --monochrome \
  --lyrics-diff deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v2_full_1080p.mp4
```

逐字变大是新默认模式（`--mode char`）。想复现上一版整句字号进度，在生成 ASS 时加
`--mode line`，输出用旧的 `..._lyrics_progress_full_1080p.mp4` 文件名；想复现最初的固定字号版（62 px），则用
`--mode line --fs-start 62 --fs-end 62` 并按旧 `..._lyrics_full_1080p.mp4` 文件名输出。

### 光点动感版（dense v3）复现

```bash
.venv/bin/python src/render_solo.py --scene led_256_dense_v3 \
  --features work/qinghuaci_full_features.npz --audio work/qinghuaci_full.wav \
  --dense-v2-sigma 13.7 --render --workers 8 --crf 16 --preset slow \
  --output deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v3_full_1080p.mp4
.venv/bin/python src/render_solo.py --scene led_bw_256_dense_v3 \
  --features work/qinghuaci_full_features.npz --audio work/qinghuaci_full.wav \
  --dense-v2-sigma 13.7 --render --workers 8 --crf 16 --preset slow \
  --output deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v3_full_1080p.mp4

.venv/bin/python src/verify_full_qinghuaci.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v3_full_1080p.mp4 \
  analysis/verification_qinghuaci_led_256_dense_v3_full.json
.venv/bin/python src/verify_full_qinghuaci.py \
  deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v3_full_1080p.mp4 \
  analysis/verification_qinghuaci_led_bw_256_dense_v3_full.json --monochrome
```
