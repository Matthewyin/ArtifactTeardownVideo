# Step 4 & Step 5 细则：排版红线、分段双进程批渲、Pixabay BGM 与无损总装

全片遵循**“全局 `30fps` 左闭右开整数帧网格锁定 → 分段双进程批渲与缺帧断点续跑 → 逐段机检与甜区绿框复核 → `-c:v copy` 无损流拷贝拼接 → Pixabay 原页实查无 Content ID 选曲与整轨两遍 `loudnorm` 总装 → 跨段接缝终检”**闭环。

---

## 一、主字幕、结构指示短签与五大构图铁律

立项计划记录以下配色中的一组，预检、批渲和返修均从该计划取色。

| 舞台背景色 | 主字幕字色 | 背景标注字色 | 文字描边色 |
| --- | --- | --- | --- |
| 城砖青灰 `#254F60` | `#F2F7F8` | `#CFE1E8` | `#142D38` |
| 墨灰 `#333330` | `#F5F3EB` | `#DAD8CF` | `#1B1B19` |
| 深茶褐 `#654020` | `#FFF1DC` | `#EAD6BD` | `#352213` |

### 1. 底部主字幕规范（全片强制一致）
- **定位**：居中落于 `x = 540, y = 1455`（严格处于 `y: 1420..1490` 字幕甜区，最大行宽 `996px`），单行 **`≤ 14–16` 字**（极限 `18` 字）绝不换行，单屏停留 `≥ 0.9s`，**彻底去除厚重黑底框**；
- **字体与描边**：无衬线粗体（`700`，如 `NotoSansSC-Bold`）默认 **`41px`**（超 `996px` 按 `1px` 微缩，下限 `36px`）；使用本片主字幕字色，配 `2px` 深色外描边；先叠**柔投影（`rgba(12, 16, 24, 0.24)`，`offsetY = 2`，高斯模糊 `radius ≈ 5` / `shadowBlur = 10`）**，再按本片文字描边色绘制外轮廓，最后填充字面。

### 2. 结构指示短签与标尺字号规范

章节眉标、结构短签、标尺数字和图例说明统一使用本片背景标注字色；需要描边时使用同组文字描边色。金色用于竖条、引线和锚点。

- **顶栏左上章节眉标**：衬线/楷体（如 `LxgwWenKai-Regular`）`34px`，配合细金竖条落于 `x: 48..560, y: 205..265`；
- **结构指示短签**：无衬线粗体 **`32px`**（手机竖屏清晰易读），深色细描边防亮部融底，放置于目标外侧净空底面，由字框最近边界点以细金短微线（`≤ 220px`）连至真实可见物面金点，严禁斜穿文字、严禁压物面边缘、短签间 `IoU = 0`；
- **尺寸标尺文字**：衬线/楷体 **`30px`**，上下刻度线严格像素级对齐求值后的器顶与足底屏幕 `y` 坐标。

### 3. 构图净度红线
- 全部主体、悬空爆炸件、突出短柄与左下/右下完整组合微缩参照必须 **`100%` 稳落核心甜区 `x: 36..1044, y: 280..1410`**；
- **零白底/红顶多行 PPT 卡片**、零角落带框 `floating-tag`、零底部小字图源条（出处归档于 `research/` 与 `bgm/AUDIO_CREDITS.md`）、零工程代号（`S01 / 待补 / 暂代 / 原照运镜` 等）泄露上屏。

---

## 二、Step 4：远端双进程分段渲染、负载均衡与断点续跑

1. **左闭右开整数帧网格**：
   - 按叙事章节切分为 `Chunk 01..0N`（每段 `[f_start, f_end)`，`sum(f_end - f_start) == N`），脚本原生支持 `--chunk C0k --start-idx A --end-idx B --no-encode` 与 `--encode-only`；
   - **编码锁死同一规格**：`1080×1920`、`30/1` 严格 CFR、`libx264 -profile:v high -level:v 4.2 -pix_fmt yuv420p -crf 17 -preset medium -g 30 -keyint_min 30 -sc_threshold 0 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -an -movflags +faststart`，保证段首第 `0` 帧强制 IDR 关键帧，为 Step 5 `-c:v copy` 无损拼接打牢基础。
2. **双进程并发与重负载段加权切分**：
   - 远端 GPU 严格遵循 `≤ 2` 并发 Blender 进程（详见 [opt-remote-compute.md](./opt-remote-compute.md)）；
   - 遇到前快后慢分段（如前半段实体金属 `~2s/帧`，后半段 16 bounce 半透明 X 光与粒子烟雾 `~6.5s/帧`），**禁止简单 50/50 均分帧数**，应按预估渲染耗时加权切分（例如前快+少慢 vs 纯慢），避免单进程长尾空转。
3. **中断断点续跑纪律（严禁盲目 `rm -rf` 重渲）**：
   - 遇到 SSH 断开或会话重启恢复时，先在远端只读检查：① 是否仍有存活的渲染进程（若有则继续等待不重复启动）；② 已有 `frames_C0k/frame_*.png` 中有效文件（如 `size > 10 KB`）的连续区间与缺失区间；③ 仅对缺失帧补渲或对已齐全部帧直接执行纯 CPU 封装，零浪费已完成算力。
4. **逐段机检与甜区复核**：
   - 每段拉回后立即运行确定性校验并标记状态 `generated → technical_pass → visual_pass`：
     ```bash
     python3 <skill-dir>/scripts/qc_video_master.py \
       --video projects/<slug>/render/chunks/chunk_0k_video.mp4 \
       --chunk-only --expected-frames <len> \
       --json-out projects/<slug>/render/chunks/c0k_metrics.json
     ```
   - 抽取 `6` 帧关键帧叠加绿/蓝甜区参考线复核（重点检查悬空顶件与微缩组边界）；若某段发现构图或推镜时机瑕疵，仅重渲该单段，其余过审分段 `100%` 复用。

---

## 三、Step 5：无损流拷贝总装、Pixabay 实页选曲与两遍 `loudnorm`

### 1. 无损流拷贝拼接（严禁二次重编码视频流）
- 全部定稿分段写入 `concat_list.txt`，执行 `ffmpeg -f concat -safe 0 -i concat_list.txt -c:v copy -an` 秒级无损拼合，精确总帧数 `N = sum(f_end - f_start)`；
- **版本递增保护**：历史成片 `*-成片-v1.mp4 / v2.mp4 / ...` 一律保留不动，任何调整（如改配乐、微调单段后重拼）均递增版本号输出新文件。

### 2. Pixabay Music 原页实查无 Content ID 配乐
- **唯一默认免版权检索源**：`https://pixabay.com/music/`（含 `/zh/music/`）；
- **强制逐页实查（严禁凭搜索摘要选曲或编造链接）**：
  - 使用本地浏览器工具（如 `ego-browser`）打开每一首候选曲目原页，实核以下字段：曲名、作者、精确时长、配器简介、是否纯器乐无人声、以及页面是否存在 **`Content ID Registered`**（凡标注 Content ID 注册者一票否决剔除）；
  - 若访问中出现登录或人机验证，立即交由用户在浏览器手动完成，严禁绕过。
- **按对象风格呈报 `2–3` 首备选**（如需分段情绪对比则分两类各给 `2–3` 首，附原页直链、时长、配器与无 Content ID 核验状态），交用户试听拍板：
  - 历史文物拆解：优先古琴、古筝、箫笛等克制雅乐，**无口播短片（`60–90s`）往往一首沉静单曲贯通全片比中途硬切更统一**；
  - 现代工业拆解：优先极简电子脉冲、现代室内弦乐或低频氛围器乐；
- 用户选定后通过浏览器原页下载至 `projects/<slug>/bgm/`，同步登记完整溯源表至 `projects/<slug>/bgm/AUDIO_CREDITS.md`。

### 3. 整轨两遍线性 `loudnorm` 校准与合流
- 先用 `ffprobe` / 分秒 RMS 分析曲目波形，跳过开头静音前导（如 `0.95s` 静音），选取起伏最贴合视频节奏的连续乐段；片头加 `0.5s` 正弦淡入、片尾加 `2.5–3.0s` 正弦淡出（若双曲拼接则在切点做 `3.0–3.6s` 等功率正弦 `acrossfade`）；
- **全片音频必须在整条连续时间轴上一次性执行两遍 `loudnorm`**（严禁分段压 AAC 硬拼）：
  - **无口播纯器乐主导**：整轨直推 `EBU R128 -14.0 ± 0.5 LUFS`、真峰值 `≤ -1.0 dBTP`、动态范围 **`LRA 3.5–7.0 LU`（严禁压成 `< 2.5 LU` 砖墙）**，编码为 `AAC 48000 Hz stereo 192 kbps`；
  - **若用户要求叠加口播**：取立项计划中的参考 WAV 和同名 TXT，按工作区 `tts-voice-library/README.md` 将服务端 WAV 路径与逐字稿正文传给 `ref_audio` 和 `ref_text`。将旁白居中混入立体声总线，最终编码为 `AAC 48000 Hz stereo`。按常规铺底 `-26 ~ -27 LUFS`（`2.2 kHz` 轻压 `-3.0 dB` 挖空给口播让位）后再与干声合流做整轨两遍 `loudnorm`；
- 与无损视频流 `-c:v copy -c:a copy` 合流输出 `projects/<slug>/<slug>-成片-vN.mp4`。

### 4. 全项机检、跨段接缝抽帧与收尾清理
- 运行终检脚本确认 `technical_pass`：
  ```bash
  python3 <skill-dir>/scripts/qc_video_master.py \
    --video projects/<slug>/<slug>-成片-vN.mp4 \
    --chunks-dir projects/<slug>/render/chunks \
    --expected-frames <N> \
    --json-out projects/<slug>/render/master_vN_metrics.json
  ```
- 导出全部**跨段前后紧邻帧**（每处切点的 `f_end - 1` 与 `f_end`）拼图 `render/master_vN_seams.jpg`，目检（及按需跨 Provider 独立终审）确认零黑帧、零跳闪、同机位像素级连续后标记 `visual_pass → delivered`；
- 清理远端临时原始 PNG 序列帧目录（`frames_C0*`）与本地临时预检拼图，**保留定稿 `chunk_0k_video.mp4`、主 `.blend` 工程、3D 脚本与 `bgm/` 校准母带**，支持后续任意单段秒级返修重拼。
