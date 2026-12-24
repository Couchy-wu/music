# 青花瓷 LED 频谱「光点动感版」算法详解（dense-v3）

> 对应提交：`02d46d8`（在 `6734fe8` 的上一版基础上新增光点运动层）。
> 适用成片：彩色 / 黑白两支 **237.20 秒完整版**，无歌词。
> 本文说明的是当前版本，不包含已撤回的“暴雨落地”实验。

## 0. 一分钟版本

上一版已经有 **256 根 LED 柱 + 每帧 20–100 颗高音光尘（dense-v2）**。本版只改这些光点怎么动，做两件事：

1. **给 dense-v2 光尘加一个音频积分时钟**。整体速度随响度变化，强弱范围 0.285×–1.307×，平均仍是 1.0×。每颗粒子另有随机的初速度和重力系数。
2. **光柱上升时触发真正的抛射**。每帧只看上升量最大的 2 根柱（上升 ≥ 6 px），从新柱顶发射 1–4 颗粒子；发射力度混合“上升高度 + 音频”，再乘随机系数。粒子沿 `y = y0 + v0·t + ½·g·t²` 的抛物线飞出，再落回原柱顶高度。

输入 → 特征 → 两个运动系统 → 逐帧合成 → 并行编码：

```text
MP3
 │  解码、响度、特征
 ▼
features.npz (7116 帧 × 64 频段 + energy/bass/high/pulse/beats)
 │
 ├─► dense-v2 光尘（既有）：20–100 颗/帧
 │      └─► 新建：音频积分时钟 + 每颗粒子随机抖动
 │
 └─► 新建：柱高差 → 每帧 top2 上升柱 → 柱顶抛射粒子
              （随机方向 / 速度 / 重力 / 寿命 / 闪烁）
 │
 ▼
每帧：LED 柱、倒影、原有粒子、dense-v2、抛射粒子
 ▼
8 个 worker 并行 → ffmpeg → H.264 + AAC
```

## 1. 时间和坐标

| 项目 | 值 |
|---|---|
| 帧率 | 30 fps |
| 总帧数 | 7116 |
| 时长 | 237.20 s |
| 画面 | 1920×1080 |
| 光柱区 | x = 120…1800 |
| 光柱数量 | 256 |
| 柱宽槽位 `slot` | `(1800-120)/256 = 6.5625 px` |
| 第 k 根柱中心 `bar_x[k]` | `120 + (k+0.5)·slot` |
| 地面线 `BASE_Y` | 690 |
| 最大柱高 `MAX_H` | 380 |
| 最大柱高裁切 | `MAX_H + 4 = 384` |

屏幕坐标 y 向下为正，所以向上是负 y，向下是正 y。

## 2. 音频输入与特征

### 2.1 音频预处理

- 原曲：`music/周杰伦-青花瓷.mp3`，完整 237.20 秒，不裁剪。
- 解码为 48 kHz、16-bit、立体声 WAV。
- 0.35 s 淡入，1.3 s 淡出；按 EBU R128 把整体响度从 -11.84 LUFS 调到约 **-14.00 LUFS**（体积增益 -2.16 dB）。
- 该 WAV 也被编码成 AAC 320 kbps 48 kHz 立体声轨道，进入 MP4。

### 2.2 30 fps 特征帧

特征提取核心在 [`src/prepare_assets.py`](../src/prepare_assets.py#L73)，全曲准备入口在 [`src/prepare_full_track.py`](../src/prepare_full_track.py)。

- `N_FFT = 4096`
- `hop_length = 48000 / 30 = 1600` 样本 → **每秒 30 帧**
- `n_frames = 7116`
- 64 个对数频段，覆盖约 35 Hz–16 kHz

每个频段在每帧得到一个正数幅度。先做对数视角和线性视角的混合：

```text
log_v = clip((20·log10(band) - p10) / (p99.5 - p10), 0, 1)
lin_v = clip(band / p99.5, 0, 1)^0.65
raw   = 0.55·log_v + 0.45·lin_v
v64   = smooth(raw)
```

然后 64 段被插值成 256 段（用于 256 根柱子）：

```text
v160[k,f] = interp(k, src=0..63, v64[:,f])
vis160[k,f] = clip((v160[k,f] - 0.06) / 0.90, 0, 1)^0.92
```

本书所说的 `high`、`bass_abs`、`energy` 均是已经归一化到 0–1 并做过时间平滑的控制信号，不是原始采样值：

- **`energy`**：短时频谱的 RMS 大小，再归一化 + 平滑，代表整体响度
- **`bass_abs`**：前 11 个低频段（约 35–155 Hz）的归一化能量
- **`mid_abs`**：中频归一化能量（v3 光点运动没有直接用它）
- **`high`**：第 48–63 个高频段的归一化能量
- **`onset_raw`、`flux`、`onset`**：起始点强度
- **`beats[410]`、`beat_strength`**：全曲检测到的 410 个拍点及强度

`beat_pulse` 是“上一拍余震”：

```text
idx = 最后一个 ≤ t 的 beat
pulse(t) = beat_strength[idx] · exp(-(t - beats[idx]) / 0.105)
```

### 2.3 柱高公式

实际画柱子的高度：

```text
h[k,f] = min(
    8 + (380-8)·vis160[k,f]·(0.90 + 0.12·energy[f]) + 9·pulse(f),
    384
)
```

光柱的亮白顶边、彩色柱体、镜面倒影与配色都沿用上一版，不是这次新增的部分。

## 3. dense-v2：被改造的既有光尘层

### 3.1 粒子数量

每帧新增量：

```text
n[f] = clip(round(20 + 80·high[f] + N(0, 13.7)), 20, 100)
```

- 正态噪声 seed = 17。
- 全曲运行使用 `--dense-v2-sigma 13.7`；这是把“新增数量与 high 的 Pearson r”校准到 **0.8009** 后的取值。
- 总共 **485,129 颗**，每帧 20–100 颗。
- 随机数生成器 seed = `20261230`。

### 3.2 每颗粒子的初始属性

对每帧 `f` 的 n 颗粒子：

- 62% 在柱区：选第 140–255 根柱（`right_start = int(256·0.55)`），
  `x0 = bar_x[k] + U(-slot, slot)`，
  `y0 = BASE_Y - h[k,f] - U(4, 105)`。
- 38% 在天空：`x0 = U(24, 1896)` 等宽随机，`y0 = U(24, 360)`。
- `vx = U(-32, 32)` px/s。
- `vy = U(-95, -8)` px/s（负值，初始向上）。
- `life = U(0.14, 0.48)` s。
- `delay = U(0, 0.04)` s（同一帧内错开出生）。
- `size = 1…3`。
- 正弦摆动振幅 `sway_amp = U(2,14)` px，角频率 `sway_freq = U(1.8,4.8)` rad/s，初相 `phase = U(0,2π)`。
- 闪烁角频率 `tw_freq = U(5,14)`，初相 `tw_phase = U(0,2π)`。
- `gravity = U(30,92)`，在公式里是 `d²` 的系数，相当于 `½a`。
- `strength = U(0.22,0.62) · (0.65 + 0.35·boost)`，
  其中 `boost = clip((high-0.30)/0.65, 0, 1)`。

### 3.3 原来怎么画（v2）

对每颗粒子，出生时间为 `t0 = f0/30`，年龄 `age = t - t0`，有效年龄 `d = age - delay`。生命周期内：

```text
prog = d / life
sway = sway_amp · sin(sway_freq·d + phase) · fade_sway
fade_sway = min(1, 2.5d) · (1 - 0.35·prog)

x = x0 + vx·d + sway
y = y0 + vy·d + gravity·d²
```

再在 `d - 0.045` 到 `d` 之间补一段短拖尾线，并在头部画圆点。透明度：

```text
tw = 0.58 + 0.42·sin(tw_freq·d + tw_phase)
alpha = (1 - prog)^1.35 · strength · tw
```

所有这些光点先画到一个单通道 uint8 mask，再乘到帧上：

- 主色 tint：gain = 0.64，往白偏 0.50
- 外发光：GaussianBlur σ=4.2，gain = 0.36，往白偏 0.12

v2 原本的坐标是用真实时间 `d` 算的。这就是“所有点像跟着同一套时间一起起伏”的根源。

## 4. 新加的音频变速时钟

### 4.1 控制信号

在 [`src/led_spectrum_scene.py`](../src/led_spectrum_scene.py#L630) 的 `_setup_spark_dynamics` 里：

```text
drive[f] = 0.55·energy[f] + 0.25·high[f] + 0.20·bass_abs[f]
raw_rate[f] = 0.35 + 1.30·drive[f]
rate[f] = raw_rate[f] / mean(raw_rate)
```

三个权重是经验值：`energy` 最大，负责“音乐响不响”；高频和低频给一点频谱色彩。

除以全曲均值之后：

```text
mean(rate) = 1.0
min(rate)  = 0.2852
max(rate)  = 1.3072
corr(rate, energy) = 0.9784
```

均值 1 的意义：相对上一版，平均运动速度没有被整体改变；只是在不同时刻压缩/拉伸。

### 4.2 积分成时间

把逐帧速度倍率积分：

```text
F[0] = 0
F[f+1] = F[f] + rate[f] / 30         （f = 0…7114）
```

`F` 是“音频动作时间”（单位秒），但以 `rate` 的倍率流动。对出生帧 f0 的粒子：

```text
md = max(0, F[f] - F[f0] - delay)
```

然后把原来位置公式里的运动时间换成 `md`：

```text
x = x0 + vx·md + sway(d)
y = y0 + vy·md + gravity·md²
```

注意：

- 摆动、闪烁、寿命判定与渐隐仍用真实 `d`。
- `md` 只负责线性运动与重力。
- `delay` 是从积分时钟里直接减的，最多 0.04 s；这是一个很小的近似。
- 因为 `rate` 是**全帧共享**的，所以响度上去时是整片光尘一起加速，而不是逐颗各自改速度；逐颗的差异由下一节的随机项提供。
- `rhythm_fall` / `walker` 原有两个粒子系统仍用它们原本的时钟，不在这次修改范围内。

## 5. dense-v2 的逐粒子随机抖动

在 dense-v2 生成粒子时，如果 `spark_dynamics=True`，在原来的 `vy`、`gravity` 之后额外乘同一个随机数：

```text
jit = clip(lognormal(0, 0.20), 0.58, 1.62)
vy     ← vy · jit
gravity ← gravity · jit
```

为什么乘同一个数：在 `y = y0 + vy·t + g·t²` 中，若 `vy` 与 `g` 同乘 j，轨迹的顶点高度也按约 j 放大；于是同样一帧、同样的音频，光点的上抛高度、出发速度、坠落时间都不一样。

## 6. 柱高上升检测

在初始化时一次性算出：

```text
hmat[k,f] = 8 + (380-8)·vis160[k,f]·(0.90+0.12·energy[f]) + 9·pulse(f)
dh[k,f] = hmat[k,f] - hmat[k,f-1]
```

（`_bar_heights` 画柱时有最后的 `min(..., 384)`；hmat 这里只用于做差，少了这一步截断。）

只在 `dh > 0` 时称为“上升”。每帧：

```text
top = np.argpartition(dh[:,f], -2)[-2:]   # 上升量最大的两根柱
```

对每根 top 柱：

```text
if rise < 6 px: skip
rise_n = min(1, rise / 40)
audio = 0.5·energy + 0.3·bass_abs + 0.2·high
force = min(1, 0.25 + 0.35·rise_n + 0.45·audio)
count = 1 + round(1.8·rise_n + 1.4·high)   # 1–4 颗
```

解释：

- **只有 top2 + rise≥6**：不会在每根柱子上一起放光点，只有变化最明显的柱顶才有“被抛出的火花”。
- **force** 中 35% 来自上升幅度、45% 来自音频，其余 25% 是基础力度。
- 如果 rise 超过 40 px，幅度项封顶；如果 force 超过 1，也封顶。
- `count` 随着上升幅度和高频增加，进一步让声大的段落更热闹。

## 7. 抛射粒子的参数与轨迹

每个被选中的柱顶会生成 `count` 个光点。每个光点：

```text
jitter = clip(lognormal(0, 0.22), 0.62, 1.58)
g      = U(520, 760) px/s²
v0     = -(140 + 420·force) · jitter   # 负号=向上
life   = 2·|v0| / g
x0     = bar_x[k] + U(-slot, slot)
y0     = BASE_Y - hmat[k,f] - 3
vx     = U(-55,55) · (0.6 + 0.5·force)
size   = 1…3
strength = clip(0.48 + 0.40·force, 0, 1) · U(0.80, 1.18)
tw_freq  = U(6,14)
tw_phase = U(0,2π)
```

位置（真实时间 `d = t - f/30`）：

```text
x = x0 + vx·d
y = y0 + v0·d + 0.5·g·d²
```

`life = 2|v0|/g` 正是忽略空气阻力时“回到出发高度所需时间”：抛上去，再回落。到 `d ≥ life` 就不再绘制。

发射初速的统计（全曲 44,079 颗）：

```text
均值      511 px/s
范围      169–885 px/s
寿命均值  1.62 s
寿命 P90  2.20 s
最长      3.38 s
```

v3 的抛射层使用**真实时间**，不是音频积分时钟。音频只通过 `force` 决定初速度大小，所以轨迹的时长仍由 `g` 决定，行为更好预期。

## 8. 抛射粒子的绘制

在 [`_draw_lift_sparks`](../src/led_spectrum_scene.py#L720) 里逐帧绘制：

1. 扫描最近 `ceil(max_life·30)+2 ≈ 104` 个出生帧 bucket；
2. 只取 `0 < age < life` 的粒子；
3. 画一条从 `age-0.05 s` 的位置到当前位置的短拖尾线（宽 `size-1`，亮度 0.55·val）；
4. 在头部画圆点；
5. 亮度随寿命衰减，并带闪烁：

```text
u = age / life
tw = 0.56 + 0.44·sin(tw_freq·age + tw_phase)
alpha = (1-u)^1.25 · strength · tw
```

- `size` 也随寿命从 `size` 缩到约 `0.68·size`。
- alpha 小于 7/255 就跳过；x 超出左右边界或 y<2 跳过。
- mask 用 `add_mask(gain=0.82, white=0.48)`，再用 `add_glow_mask(gain=0.46, σ=4.0, white=0.14)` 加光晕。

## 9. 随机性一览

| 来源 | 分布 / 范围 | 作用 |
|---|---|---|
| dense-v2 `vy` | U(-95,-8) | 初始上抛速度 |
| dense-v2 `gravity` | U(30,92) | 二次项系数 |
| v3 dense-v2 抖动 | lognormal(0,0.20)，截断 0.58–1.62 | 同一帧不同落点弧高 |
| 抛射初速抖动 | lognormal(0,0.22)，截断 0.62–1.58 | 同一根柱多次发射弧高不同 |
| 抛射重力 | U(520,760) | 不同的空气阻力般的回落节奏 |
| 抛射横向 vx | U(-55,55)·(0.6+0.5f) | 不同左右倾角 |
| 抛射点大小 | 1–3 | 颗粒大小随机 |
| 闪烁频率/相位 | U(6,14) / U(0,2π) | 亮度非同步闪 |
| dense-v2 摆动 | U(2,14) px, U(1.8,4.8) rad/s | 不规则漂移 |
| 出生延迟 | U(0,0.04) / U(0,0.16) 等 | 避免整齐齐射 |

随机数种子是固定的，所以同一参数、同一特征会得到完全相同的视频。颜色版本和黑白版本共用相同的随机种子、粒子事件和轨迹。

## 10. 逐帧渲染顺序

`LedSpectrumScene.frame(f)` 的执行顺序（v3 相关部分加粗）：

1. 取帧 f、时间 t、`energy/bass/mid/pulse`
2. 画背景氛围光
3. 计算柱高 → 256 柱体、亮白顶边、发光、镜面倒影
4. 原有粒子：`lively_dots`（柱顶跳动光点）、`rhythm_fall`（节拍下落光点）、`walkers`（游走萤火）
5. `dense_v2` 光尘（已经用音频积分时钟）——`_draw_dense_v2_sparks`
6. **新增的柱顶抛射粒子**——`_draw_lift_sparks`
7. 如果黑白：整体转灰度
8. 暗角、细颗粒噪声、片头片尾淡入淡出
9. 返回 BGR 帧

```
frame(f)
 ├─ background()
 ├─ bars + glow + reflection
 ├─ lively/rhythm_fall/walkers
 ├─ dense_v2 (audio clock)
 ├─ lift_sparks (audio + rise)
 ├─ [monochrome] gray-convert
 └─ vignette + grain + fade
```

## 11. 为什么要预计算、能否并行

- 所有会随帧改变的粒子，在场景初始化时已经按“出生帧”分桶保存。
- 每帧只读 `buckets[f0]`，不需要把前一帧的粒子状态带到下一帧。
- `frame(f)` 是纯函数；8 个 worker 可以任意顺序取帧渲染，结果一致。
- dense-v2 用 `lookback = ceil(dense_v2_maxlife·30)+2`（因为寿命最长 0.48 s，即约 17 帧）；抛射层用 `ceil(lift_shot_maxlife·30)+2`（约 104 帧）。每帧只查看自己之前的这些 bucket，复杂度不会随整首歌增长。

渲染流水线：

```text
8 个 Python worker ── 每帧 RGB24 bytes ──► ffmpeg stdin
                                              │
                                              ├─ libx264 High@L4.2
                                              ├─ yuv420p / BT.709 / 30 fps
                                              └─ AAC 320k 48 kHz
                                           ──► MP4 faststart
```

## 12. 与上一版比较：变了什么、没变什么

### 新增

- `LedSpectrumScene(..., spark_dynamics=True)` 开关（默认关闭，旧渲染不变）。
- `_setup_spark_dynamics`：音频积分时钟、柱高差、top2 抛射事件预计算。
- `_draw_lift_sparks`：抛射轨迹与拖尾绘制。
- dense-v2 每颗粒子额外的 lognormal 抖动（仅 `spark_dynamics=True`）。
- 两个新场景名：`led_256_dense_v3`、`led_bw_256_dense_v3`。

### 不变

- 256 柱的高度、配色、热力/彩虹/冰蓝时段、背景、倒影、暗角、颗粒。
- dense-v2 每帧 20–100 颗、高音相关系数 0.8009 的发光层（仍完整保留）。
- 原有 lively 光点、萤火、节拍下落、游走层。
- 音源、歌词文件、音频响度、30 fps / 237.2 s / 1080p 的规格。
- **C++ 源码完全未动。**

## 13. 结果与校验

- 全曲 7116 帧。
- 抛射光点 **44,079** 颗，平均 **6.19** 颗 / 帧（峰值 8 颗 / 帧）。
- 同时活跃的抛射光点平均 **304** 个，峰值 **415**。
- 初速均值 **511 px/s**（169–885 px/s）。
- 平均寿命 **1.62 s**，90 分位 **2.20 s**，最长 **3.38 s**。
- 音频时钟：**0.2852–1.3072**，均值 1.0，和 `energy` 的 Pearson r=0.9784。
- 验证：彩色 19/19、黑白 20/20 通过（7116 帧、30 fps、237.200 s、H.264 High@L4.2、yuv420p、BT.709、AAC 48 kHz 立体声 320k、faststart、解码无错、音画 0 ms）。
- 完整数字见 [`analysis/qinghuaci_led_dense_v3_dynamics.json`](../analysis/qinghuaci_led_dense_v3_dynamics.json)。
- 文件：
  - 彩色：[`deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v3_full_1080p.mp4`](../deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v3_full_1080p.mp4)
  - 黑白：[`deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v3_full_1080p.mp4`](../deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v3_full_1080p.mp4)

## 14. 复现

```bash
# 特征已经由 prepare_full_track.py 生成到 work/qinghuaci_full_features.npz
.venv/bin/python src/render_solo.py --scene led_256_dense_v3 \
  --features work/qinghuaci_full_features.npz --audio work/qinghuaci_full.wav \
  --dense-v2-sigma 13.7 --render --workers 8 --crf 16 --preset slow \
  --output deliverables/qinghuaci/qinghuaci_led_spectrum_256_dense_v3_full_1080p.mp4

.venv/bin/python src/render_solo.py --scene led_bw_256_dense_v3 \
  --features work/qinghuaci_full_features.npz --audio work/qinghuaci_full.wav \
  --dense-v2-sigma 13.7 --render --workers 8 --crf 16 --preset slow \
  --output deliverables/qinghuaci/qinghuaci_led_spectrum_bw_256_dense_v3_full_1080p.mp4
```

## 15. 调参入口

全部在 [`src/led_spectrum_scene.py`](../src/led_spectrum_scene.py)：

| 想调什么 | 代码位置 / 变量 | 当前值 |
|---|---|---|
| 整体速度变化幅度 | `_setup_spark_dynamics` 的 `rate` | `0.35 + 1.30·drive` |
| 音频三频权重 | `drive` | energy .55 / high .25 / bass .20 |
| 哪些柱触发抛射 | `top = np.argpartition(...,-2)[-2:]` | top 2 |
| 触发阈值 | `if rise < 6.0` | 6 px |
| 上升幅度归一化 | `rn = min(1, rise/40)` | 40 px 封顶 |
| 力度权重 | `force` | .25 + .35·rise + .45·audio |
| 抛射数量 | `ns` | `1+round(1.8·rn+1.4·high)` |
| 抛射初速基准 / 强度 | `v0` | `-(140+420·force)` |
| 抛射重力 | `g` | U(520,760) |
| 横向散开 | `vx` | U(-55,55)·(0.6+0.5·force) |
| 抛射随机力度 | `jitter` | lognormal(0,.22) 0.62–1.58 |
| dense-v2 随机幅度 | `jit` | lognormal(0,.20) 0.58–1.62 |
| 抛射亮度 | `_draw_lift_sparks` 的 `alpha` / mask gain | `(1-u)^1.25`, gain .82 |
| 轨迹拖尾长度 | `dp = d - 0.05` | 50 ms |

改完参数后重渲染，并重新运行 `src/verify_full_qinghuaci.py` 验证；旧版视频不会被覆盖，除非你在 `--output` 中使用旧文件名。

## 16. 该算法的边界（避免误解）

- 这是**视觉映射**，不是物理声学/流体仿真；所有音频权重、阈值和范围都是为画面效果调出来的。
- 使用归一化特征值，不是原始振幅或真实声压；更换歌曲后要重新校准。
- `rate` 做了全曲均值归一化，所以换歌时相同的数值代表“相对响度”，不是绝对分贝。
- 抛射层不受音频积分时钟影响，只受“力度”影响；它按真实时间走弹道。
- 光点彼此不碰撞、不拖曳、不再与光柱表面发生二次碰撞。
- 只有每帧 top2 的上升柱触发；如果多根柱同时快速上升，只会选最大两根。
- 在每帧顶部的光点可以在同一根柱连续上升的若干帧里反复发射，所以看起来像持续喷发。
- 输出无歌词；歌词版本是另外的 ASS 字幕叠加文件，不参与这套光点算法。

## 17. 阅读代码的最短路径

1. [`src/prepare_assets.py`](../src/prepare_assets.py#L73)：64 段特征提取。
2. [`src/prepare_full_track.py`](../src/prepare_full_track.py)：全曲响度、特征、beat。
3. [`src/led_spectrum_scene.py`](../src/led_spectrum_scene.py#L568)：dense-v2 粒子建立 + v3 随机抖动。
4. [`src/led_spectrum_scene.py`](../src/led_spectrum_scene.py#L630)：音频时钟与抛射事件预计算。
5. [`src/led_spectrum_scene.py`](../src/led_spectrum_scene.py#L720)：抛射光点逐帧绘制。
6. [`src/led_spectrum_scene.py`](../src/led_spectrum_scene.py#L803)：dense-v2 用 `md` 的绘制。
7. [`src/render_solo.py`](../src/render_solo.py#L120)：新场景注册与编码。
