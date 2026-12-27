# Step 4 & Step 5 细则：排版红线、分段双进程批渲、Pixabay BGM 与无损总装

全片遵循**“全局 `30fps` 左闭右开整数帧网格锁定 → 分段双进程批渲与缺帧断点续跑 → 逐段机检与甜区绿框复核 → `-c:v copy` 无损流拷贝拼接 → 按声音路线总装（有配乐时核验曲目，有声时整轨两遍 `loudnorm`） → 跨段接缝终检”**闭环。

---

编码前正确转换色彩。分段与母版按[公共复核表的 30 fps 机检口径](video-production/review-protocol.md)核对限幅 BT.709、逐帧时间戳、单帧黑场及拼接边界。终检传 `--chunks-dir`，无水印母版与各段首末帧必须逐一对应。

批渲或恢复前，复核[选向记录](step1-5-creative.md)、实际模型和时间轴、[预演与审批材料](orchestration-and-audit.md)属同一版。按本片代表帧更新分段耗时及预算，若超出授权先停下。主机和节点都要确认本轮盲审及用户决定有效。

## 一、主字幕、结构指示短签与五大构图铁律

立项计划记录以下配色中的一组，预检、批渲和返修均从与计划一致的 `design-tokens.json` 取色。

| 舞台背景色 | 主字幕字色 | 背景标注字色 | 文字描边色 |
| --- | --- | --- | --- |
| 城砖青灰 `#254F60` | `#F2F7F8` | `#CFE1E8` | `#142D38` |
| 墨灰 `#333330` | `#F5F3EB` | `#DAD8CF` | `#1B1B19` |
| 深茶褐 `#654020` | `#FFF1DC` | `#EAD6BD` | `#352213` |

### 1. 底部主字幕规范（全片强制一致）
- **定位**：居中落于 `x = 540, y = 1455`（严格处于 `y: 1420..1490` 字幕甜区，最大行宽 `996px`），单行 **`≤ 16` 字**（含标点）绝不换行，单屏停留 `≥ 0.9s`，**彻底去除厚重黑底框**；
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
   - **每机位锁死同一规格**：`1080×1920` 或 `1920×1080`、`30/1` 严格 CFR、`libx264 -profile:v high -level:v 4.2 -pix_fmt yuv420p -crf 17 -preset medium -g 30 -keyint_min 30 -sc_threshold 0 -color_range tv -color_primaries bt709 -color_trc bt709 -colorspace bt709 -an -movflags +faststart`，保证段首第 `0` 帧强制 IDR 关键帧，为 Step 5 `-c:v copy` 无损拼接打牢基础。
   - 在[渲染清单](video-production/render-manifest.md)绑定组件、驱动、相机、灯光、材质及模拟缓存记录。运行 `project.py check` 核对变化。流体、烟雾或粒子按求解顺序烘焙，登记起始帧、预滚、种子、解算设置、检查点、缓存摘要及覆盖范围。只有缓存可按帧读取或可独立求值的区间才拆分并发。
2. **双进程并发与重负载段加权切分**：
   - 远端 GPU 严格遵循 `≤ 2` 并发 Blender 进程（详见 [opt-remote-compute.md](./opt-remote-compute.md)）；
   - 遇到前快后慢分段（如前半段实体金属 `~2s/帧`，后半段 16 bounce 半透明 X 光与粒子烟雾 `~6.5s/帧`），**禁止简单 50/50 均分帧数**，应按预估渲染耗时加权切分（例如前快+少慢 vs 纯慢），避免单进程长尾空转。
3. **中断断点续跑纪律（严禁盲目 `rm -rf` 重渲）**：
   - 遇到 SSH 断开或会话重启恢复时，先在远端只读检查：① 是否仍有存活的渲染进程（若有则继续等待不重复启动）；② 已有 `frames_C0k/frame_*.png` 中可完整解码、分辨率正确且对应冻结输入和全局帧号的区间；③ 对损坏、缺失或已失效的帧补渲。模拟输入变更时从最早受影响帧之前的有效检查点顺序重算，无有效检查点则从预滚起点重算。已齐帧先验证接缝再封装。
4. **逐段机检与甜区复核**：
   - 每段拉回后立即运行确定性校验并标记状态 `generated → technical_pass → visual_pass`：
     ```bash
     python3 <skill-dir>/scripts/qc_video_master.py \
       --video projects/<slug>/render/chunks/chunk_0k_video.mp4 \
       --chunk-only --expected-frames <len> \
       --json-out projects/<slug>/render/chunks/c0k_metrics.json
     ```
   - 抽取 `6` 帧关键帧叠加绿/蓝甜区参考线复核（重点检查悬空顶件与微缩组边界）；若某段发现构图或推镜时机瑕疵，按依赖重渲实际受影响段，核查相邻接点及模拟尾部。

---

## 三、Step 5：无损流拷贝总装、Pixabay 实页选曲与两遍 `loudnorm`

### 1. 无损流拷贝拼接（严禁二次重编码视频流）
- 全部定稿分段写入 `concat_list.txt`，执行 `ffmpeg -f concat -safe 0 -i concat_list.txt -c:v copy -an` 秒级无损拼合，精确总帧数 `N = sum(f_end - f_start)`；
- **版本递增保护**：历史成片 `*-成片-v1.mp4 / v2.mp4 / ...` 一律保留不动，任何调整（如改配乐、微调单段后重拼）均递增版本号输出新文件。

用户明确选择完全无声交付时，从拼接结果以 `-c:v copy -an` 输出新版本，跳过下列选曲和混音，直接进入本节第 4 项。无旁白但有音乐时仍走有声流程。

### 2. 选配音乐时，Pixabay Music 原页实查无 Content ID 配乐

仅口播时直接到第 3 项，跳过曲目裁剪和配乐混合。
- **唯一默认免版权检索源**：`https://pixabay.com/music/`（含 `/zh/music/`）；
- **强制逐页实查（严禁凭搜索摘要选曲或编造链接）**：
  - 使用本地浏览器工具（如 `ego-browser`）打开每一首候选曲目原页，实核以下字段：曲名、作者、精确时长、配器简介、是否纯器乐无人声、以及页面是否存在 **`Content ID Registered`**（凡标注 Content ID 注册者一票否决剔除）；
  - 若访问中出现登录或人机验证，立即交由用户在浏览器手动完成，严禁绕过。
- **按对象风格呈报 `2–3` 首备选**（如需分段情绪对比则分两类各给 `2–3` 首，附原页直链、时长、配器与无 Content ID 核验状态），交用户试听拍板：
  - 历史文物拆解：优先古琴、古筝、箫笛等克制雅乐，**无口播短片（`60–90s`）往往一首沉静单曲贯通全片比中途硬切更统一**；
  - 现代工业拆解：优先极简电子脉冲、现代室内弦乐或低频氛围器乐；
- 用户选定后在原页下载，按 SHA-256 去重后仅存共享库，登记库根和片内两份 `AUDIO_CREDITS.md`。片内只建同名单曲链接。

### 3. 整轨两遍线性 `loudnorm` 校准与合流
- 先用 `ffprobe` / 分秒 RMS 分析曲目波形，跳过开头静音前导（如 `0.95s` 静音），选取起伏最贴合视频节奏的连续乐段；片头加 `0.5s` 正弦淡入、片尾加 `2.5–3.0s` 正弦淡出（若双曲拼接则在切点做 `3.0–3.6s` 等功率正弦 `acrossfade`）；
- **全片音频必须在整条连续时间轴上一次性执行两遍 `loudnorm`**（严禁分段压 AAC 硬拼）：
  - **无口播纯器乐主导**：整轨直推 `EBU R128 -14.0 ± 0.5 LUFS`、真峰值 `≤ -1.0 dBTP`、动态范围 **`LRA 3.5–7.0 LU`（严禁压成 `< 2.5 LU` 砖墙）**，编码为 `AAC 48000 Hz stereo 192 kbps`；
  - **若用户要求叠加口播**：取立项计划中的参考 WAV 和同名 TXT，按工作区 `tts-voice-library/README.md` 将服务端 WAV 路径与逐字稿正文传给 `ref_audio` 和 `ref_text`。将旁白居中混入立体声总线，最终编码为 `AAC 48000 Hz stereo`。按常规铺底 `-26 ~ -27 LUFS`（`2.2 kHz` 轻压 `-3.0 dB` 挖空给口播让位）后再与干声合流做整轨两遍 `loudnorm`；
- 与无损视频流 `-c:v copy -c:a copy` 合流输出 `projects/<slug>/<slug>-成片-vN.mp4`。

### 4. 全项机检、跨段接缝抽帧与收尾清理
- 运行终检脚本确认 `technical_pass`。下例为有声版，完全无声的母版追加 `--silent-master`，新片每幅传 `--watermark-video <路径>`。`--chunk-only` 只验独立分段，不能代替母版终检。
  ```bash
  python3 <skill-dir>/scripts/qc_video_master.py \
    --video projects/<slug>/<slug>-成片-vN.mp4 \
    --chunks-dir projects/<slug>/render/chunks \
    --expected-frames <N> \
    --sweetspot-dir projects/<slug>/render/qc_vN \
    --json-out projects/<slug>/render/master_vN_metrics.json
  ```
- 解码母版后把策划中的必看部位、动作和结论逐项对应到实际出镜表与时间码，分别标出独立可辨、随整体出现和未出现。重看前三秒、连续转场、静止观察期和结尾，按预演标准复核。缺少已承诺的重点先返修或由用户调整范围，保留原版和变更记录。
- 导出全部**跨段前后紧邻帧**（每处切点的 `f_end - 1` 与 `f_end`）拼图 `render/master_vN_seams.jpg`，目检（及按需跨 Provider 独立终审）确认零黑帧、零跳闪、同机位运动连续后记录 `visual_pass`。按既定授权范围分别记录 `approved` 和实际交付的 `delivered`，样张批准不得冒充成片批准；
- 仅按明确授权范围清理本项目远端临时原始 PNG 序列帧目录（`frames_C0*`）与本地临时预检拼图，**保留定稿 `chunk_0k_video.mp4`、主 `.blend` 工程、3D 脚本、必要仿真检查点与适用的 `bgm/` 校准母带**，支持后续任意单段秒级返修重拼。


## 2.1 分层复用

按 [工程字段](engine.md) 操作。下文旧版手工命令的分段命名在总装目录下继续使用。三维联合光影和主视图编号来自同一帧，逐帧检查 PNG、NumPy 编号阵列、输入身份和双方摘要。三维层与短签合成层分开，镜头局部改动只重算对应分镜；公共几何变化保守重算共享场景。字幕、选曲、水印不参与三维帧缓存。画面缓存保留在节点。交付目录以新版本单独保存分段副本，任何失败均保留前版和本次诊断资料。

每镜可用 motifs 列出该镜实际保留的纹饰，未指定时保留全部。镜头规格包含 Blender 二进制摘要、版本、CPU 设备与采样设置。编码段另绑 FFmpeg 版本与参数。生产默认 lighting_layers=true，保留 48 采样浮点多层 EXR，每帧预留至少 350 MiB。测试样件可显式开启。光影层以真实遮挡后的对象编号拆分，保存直接和间接漫射、反射、透射、自发光及降噪残差。grading 下用构件 ID 指定 exposure、saturation，或用 light 下的 diffuse_direct、diffuse_indirect、glossy_direct、glossy_indirect、transmission_direct、transmission_indirect、emission 调整增益。保留原视图变换并按线性通道比例调整显示图。改灯位、遮挡、材质或几何必须重算受影响的三维镜头。

横版终检传 `--aspect 16:9 --portrait <同镜竖母版> --watermark-video <横水印版> --watermark-frame <可见帧> --guard-frame <代表帧> --json-out <报告> --sweetspot-dir <抽帧目录>`，逐镜重复 --guard-frame。竖版用 --aspect 9:16。无声均加 --silent-master。公共 aspect_guard.check_wide 拒绝纯色、黑框、镜像、模糊侧翼和对照拉伸。横版分段、字幕派生版与终检均须提供同镜竖版。只有 teardown.json 明确设为 `"aspect":"16:9"` 且无竖版的单横屏项目才可显式传 `--single-wide` 免对照，报告会标记未做拉伸比对。双机位打包前复核竖母版摘要、横母版与水印版每个代表帧的 `wide` 记录和 `stretch_checked`，缺失时重新机检。复核水印全程避让，报告绑定 watermark_video.file 与 sha256。
