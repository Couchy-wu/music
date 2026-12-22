# 高冲击视觉合集：七个方向，七支成片

按「每个方向都做一个」完成。七支新视频全部沿用同一段 40 秒高潮音频，各自是完整独立成片；画面中没有歌曲标题、歌词、`極` 字、BPM、时间码或任何「极乐净土」主题元素。

## 成片一览

| 方向 | 成片 | 文件大小 / 视频码率 | 视觉核心 |
|---|---|---|---|
| 粒子黑洞 / 吸积盘 | [particle_blackhole_40s_1080p.mp4](forms/particle_blackhole_40s_1080p.mp4) | 39.46 MiB / 7.95 Mb/s | 9200 粒子组成的倾斜吸积盘，绕黑洞旋转；光子环、引力透镜弧与极向喷流 |
| 3D FFT 地形 | [fft_terrain_40s_1080p.mp4](forms/fft_terrain_40s_1080p.mp4) | 82.93 MiB / 17.06 Mb/s | 76 层 FFT 历史剖面构成霓虹山脉；镜头在声谱地形上飞行，逐帧呈现 96 个频段 |
| 流体铬 / 铁磁流体 | [liquid_chrome_40s_1080p.mp4](forms/liquid_chrome_40s_1080p.mp4) | 53.21 MiB / 10.83 Mb/s | 液态镜面金属球，频谱把球面拉成不规则尖峰；铬合金环境反射与金属高光 |
| MilkDrop 式分形隧道 | [milkdrop_tunnel_40s_1080p.mp4](forms/milkdrop_tunnel_40s_1080p.mp4) | 93.47 MiB / 19.27 Mb/s | 9 重角向折叠的极坐标分形隧道，双重霓虹脊线与百蝶翼状尖瓣；低频驱动流速 |
| 体积墨烟 | [ink_smoke_40s_1080p.mp4](forms/ink_smoke_40s_1080p.mp4) | 36.24 MiB / 7.27 Mb/s | 低分辨率流体反馈：九层色彩源被 curl 流场卷起，节拍脉冲喷出光雾；烟体带体积边缘光 |
| 碎晶玻璃 | [crystal_shatter_40s_1080p.mp4](forms/crystal_shatter_40s_1080p.mp4) | 58.24 MiB / 11.89 Mb/s | Delaunay 三角剖分的晶体心，在每个节拍爆裂散开、在尾音里收拢重组 |
| Voxel 音频星球 | [voxel_planet_40s_1080p.mp4](forms/voxel_planet_40s_1080p.mp4) | 42.86 MiB / 8.66 Mb/s | 4px 网格拼成的可旋转方块星球；大陆/海洋/极冠配色、晨昏光照、闪烁城市灯与节拍碎片 |

每支视频的封面（成片 12.42 s 帧，墨烟为 12.00 s）在 `forms/poster_<name>.png`：

- [粒子黑洞封面](forms/poster_particle_blackhole.png)
- [地形封面](forms/poster_fft_terrain.png)
- [流体铬封面](forms/poster_liquid_chrome.png)
- [隧道封面](forms/poster_milkdrop_tunnel.png)
- [墨烟封面](forms/poster_ink_smoke.png)
- [碎晶封面](forms/poster_crystal_shatter.png)
- [Voxel 星球封面](forms/poster_voxel_planet.png)

统一规格：**1920×1080 / 30 fps / 40.000 秒 / 1200 帧 / H.264 High@L4.2 / yuv420p / BT.709**；音频为 **AAC-LC 48 kHz 立体声 320 kb/s**。`forms/SHA256SUMS` 含所有视频与封面的 SHA-256。

## 每个方向具体做了什么

### 1. 粒子黑洞 / 吸积盘

`src/blackhole_scene.py`：9200 个粒子按半径分布在温度色阶上（内核暖白 → 琥珀 → 桃红 → 紫 → 蓝），在 0.34 倾斜的椭圆盘面里绕中心旋转。角速度随半径变化，并额外乘以由低频、能量与节拍累积出来的「旋涡时钟」——音乐越强，盘转得越快。亮度被两臂密度波调制，粒子在前后半球分层绘制：后半盘 → 黑洞暗影、光子环 → 前半盘。

黑洞暗影内是近纯黑，外缘有细亮的光子环、较宽的爱因斯坦环与淡外晕；极向还有一束淡蓝紫喷流。节拍时外圈出现大椭圆冲击波，屏幕轻微推近。

### 2. 3D FFT 地形

`src/terrain_scene.py`：76 行谱面，每行取 96 个对数频段的高度，按透视关系排到远处。`z` 从 2.15 到 32，近景波峰较高、远景被压缩到地平线附近。随着时间推进，谱面逐行向镜头方向滑动，形成真正的「飞行」感；相机还会左右平滑摇摆。

地形由不透明深色山体填充 + 霓虹山脊 + 纵向网格线组成；背后是星空、条带太阳和地平线辉光。低音与节拍会抬高全部山脊，节拍还有轻微光晕闪动。

### 3. 流体铬 / 铁磁流体球

`src/chrome_scene.py`：将 64 频段映射到 720 个角度采样，平滑后的频谱作为径向尖峰高度；每个节拍还会额外加一圈向外冲的凸起。球体不是固定的金属洞——轮廓线是每帧实时算出的。

金属感来自三层叠加：① 视角归一化后的「伪法线」映射到一条多段高对比度环境色带（近黑 → 深蓝 → 青 → 白 → 紫 → 粉 → 青白）；② 左上软箱高光、月牙边光与右下反光；③ 轮廓内侧的距离场亮边与外部光晕。最后再叠加极轻的节拍推镜。

### 4. MilkDrop 式分形隧道

`src/tunnel_scene.py`：这是原创的程序化演绎，不是运行 Butterchurn / MilkDrop preset。它把屏幕极坐标折成 9 个镜像扇区，在「对数半径 × 折叠角」域里叠加两层霓虹脊线、一个细网格扰动和一条白热细线；色彩随角度与深度在青、紫、洋红、金之间循环。

低频会扭曲脊线的相位，`bass / energy / pulse` 推动流动时钟加速；径向每个方向还叠加当前 64 段 FFT 的亮度，使圆环边缘随音乐呼吸。中心是纯黑孔洞，周边是无限向前延伸的尖瓣隧道。

### 5. 体积墨烟

`src/ink_scene.py`：480×270 浮点反馈缓冲，每帧用多尺度正弦势函数的旋度做半拉格朗日平流、柔化与缓慢衰减；9 个位于底部的彩色墨源持续注入，再加一个随节拍出现的中央烟雾爆发。随后在显示端做 1−exp 色调映射、调色、方向性密度边缘光与 18px 的柔光 bloom。

它呈现的不是粒子，而是连贯的液态烟云：冷色在左、暖粉在右，中间的漩涡把颜色扭成条带。节拍时烟团会整体鼓起并变亮。

### 6. 碎晶玻璃

`src/crystal_scene.py`：在圆盘内用 Delaunay 剖分生成不规则三角晶面，每个晶面有自己的颜色、亮度和随机转动。每次节拍触发一个快速上升、指数衰减的冲击包络；晶片按距中心远近向外抛出、旋转，随后随包络回落重新拼合。节拍越快，碎裂—重生越频繁。

中心是逐渐显露的白热光核与射线，外圈有一层缓慢扩散的冲击环。晶片边线由霓虹色遮罩统一着色，背后用空心的深色晶面保留晶体结构。

### 7. Voxel 音频星球

`src/voxel_scene.py`：将可见球面方向逆旋转回星球纹理坐标系，逐块计算 3D 大陆噪声、峰面、极冠、海洋与城市灯；每个 4px 网格块绘成 3×3 的亮块，留 1px 的暗缝，形成方块马赛克星球。整体旋转角度由音频累计，低频会改变色温与亮度，节拍会朝外甩出 voxel 碎片。

光照用相机空间法线和固定左上方主光计算，顶侧有青蓝—洋红大气光晕，背景是稀疏星野。

## 校验结果

七支成片都通过 `src/verify.py` 的 15 项检查；全片逐帧解码，无音视频错误。各视频均 1200 帧、40.000 秒、PTS 误差 0 ms、音轨与母带对齐 0 采样、`moov` 前置、−14.06 LUFS / −3.63 dBTP。逐片 JSON 在 `analysis/verification_form_*.json`。

| 成片 | 视频码率 | 编码后大小 | 抽检帧 PSNR |
|---|---:|---:|---:|
| 粒子黑洞 | 7.95 Mb/s | 41,375,776 B | 46.08 dB |
| 3D FFT 地形 | 17.06 Mb/s | 86,953,684 B | 36.03 dB |
| 流体铬球 | 10.83 Mb/s | 55,794,812 B | 42.44 dB |
| 分形隧道 | 19.27 Mb/s | 98,012,166 B | 35.52 dB |
| 墨烟 | 7.27 Mb/s | 38,002,176 B | 47.46 dB |
| 碎晶玻璃 | 11.89 Mb/s | 61,074,064 B | 41.48 dB |
| Voxel 星球 | 8.66 Mb/s | 44,937,021 B | 36.56 dB |

PSNR 是对应封面帧与重新渲染前的源帧比较；高细节的隧道与地形相对低一些，符合它们的画面复杂度。

## 复现

在项目根目录（`work/climax.wav`、`work/features.npz` 已存在）：

```bash
# 7 个方向
.venv/bin/python src/render_solo.py --scene blackhole --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene terrain   --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene chrome    --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene tunnel    --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene crystal   --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene voxel     --render --workers 4 --crf 16 --preset slow
.venv/bin/python src/render_solo.py --scene ink       --render --workers 1 --crf 16 --preset slow
```

墨烟是有状态的反馈场景，必须单进程；其他六支可并行。`src/render_solo.py` 会在 `--scene ink` 时自动把 workers 降为 1。

从源 MP3 完全重做：

```bash
.venv/bin/python src/select_climax.py
.venv/bin/python src/prepare_assets.py
.venv/bin/python src/export_audio.py
# 然后运行上面的七条渲染命令
```

## 备注

- 7 支新视频都基于与之前版本相同的 **175.195 → 215.195 秒** 高潮段（129.2 BPM，88 个节拍）和同一份 −14 LUFS 母带。
- 为适配 GitHub 的 100 MB 单文件上限，分形隧道版以 CRF 19 重新渲染（其余 6 支为 CRF 16）；分辨率、帧率和音频规格不变。
- 「MilkDrop 式隧道」参考的是 MilkDrop / Butterchurn 的万花筒—分形—隧道美学，实现是原创确定性程序化像素运算，不是 Butterchurn 引擎输出，也没有使用现成 preset。
- 「Voxel 星球」为 voxel 风格的 3D 纹理球面映射，不是完整的立方体 mesh / 体素物理引擎。
- 所有新增画面均由 `src/*_scene.py` 生成；没有下载或使用外部图片、视频、模板。
- [视觉形式调研.md](视觉形式调研.md) 保留了最初的方案、难度与 12 个开源参考；本文件是最终落地结果。
