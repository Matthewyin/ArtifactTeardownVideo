---
name: artifact-teardown-video
description: 将历史文物、古代机械或现代工业实体物件，从多角度实拍与考据出发，通过混合 3D 建模、一镜到底连续空间拆解舞台（放大特写 + 对角完整微缩参照）、动态物理机理实演、分段双进程渲染与无损总装，产成 1080×1920 竖屏可选旁白与字幕的结构拆解科普短视频（含 Pixabay 无 Content ID 配乐与可选 3:4 封面文案）。当用户要制作文物拆解、古器物原理、工业产品内部结构、爆炸图、剖视/X光导流拆装视频时使用；不适用于景点地图漫步、纯实拍开箱或软件界面录屏。
---

# 实体三维拆解科普视频全链路（Artifact Teardown Video）

将一件历史文物（青铜器、古代机械、榫卯仪轨等）或现代工业实体产品（手表、耳机、相机、精密机构等），从多视角实拍与一手考据出发，制作为可直接发布到视频号、小红书的 `9:16` 竖屏3D 拆解与原理演示短视频，并按需配套三层标题、`3:4` 封面与发布文案包。

> **核心不变量**：**结构考据先于建模，物理动效节奏先于帧网格，全要素关键帧预检（含材质对比、完整微缩构图、机构极限态与字体）先于分段批渲，跨 Provider 独立视觉盲审与用户一次拍板后再开工，全部通过后 `-c:v copy` 无损流拷贝总装。**

## 2.1 执行入口

生产步骤按下文 Phase 0 与 Step 1–6 顺序执行。命令从 [README](README.md) 进入，按需读 [工程字段与示例](references/engine.md)。统一入口为 [scripts/teardown.py](scripts/teardown.py)，默认连续镜头，明确批准后可用多镜。动作先定轴，旁白适配动作。无旁白时不得调用语音服务。可完全静音、只配乐、只旁白或混合，字幕与短签分轨。仅派生版可烧录。

每次返修保留已批准原件与旧版本。工作节点仅运行核验后的程序和清单，不自动加载工程代码。技术样件只能输出测试状态，禁用网络、定制程序及正式审批。正式输入与人工回查记录须由核验人在工程外登记，见[核验记录](references/orchestration-and-audit.md)。在同一台工作节点上按负载串行或最多两个互不重叠的 Blender 进程执行，内置命令采用单进程。公共规约、人工选型、阶段确认与跨厂商盲审继续有效。

### 制作时按阶段查阅

用户当前指令优先于 Skill。原初始化命令同时建立[本片设计参数](references/video-production/design-tokens.md)、`render-manifest.json`、`DECISIONS.md`、`HANDOFF.md`，已存在的文件保留。只做咨询、考证或文案时无需初始化。Step 1–3 将组件编号、父子装配关系和枢轴从考据带入建模，按轨迹和复位误差验收。Step 4 按仿真缓存与相机连续性判断能否补帧。

按需查[公共规范](references/video-production/README.md)。分镜或获批派发时补齐[任务书](references/video-production/shot-contract.md)，跨机装配前[冻结输入](references/video-production/reproducibility.md)，分段与续渲前[检查清单](references/video-production/render-manifest.md)，送审时[分级复检](references/video-production/review-protocol.md)，切换阶段或中断时[记录决定与恢复点](references/video-production/handoff.md)。沿用本流程的预算、审批和审核分工。

---

## 全局默认约定（用户当前明确指令可随时覆盖）

- **对象轻分流（Phase 0 锁定）**：`--type artifact`（历史文物/古器物，默认出土旧貌 PBR、查发掘报告与铭文及学界争议红线）或 `--type product`（现代工业产品，默认工业 PBR、查官方规格书与丝印/材料边界）；其余 90% 建模、舞台、渲染与交付管线完全共享。
- **项目目录与版本保护**：`projects/<project-slug>/`；成片按 `v1 / v2 / v3 ...` 递增命名（**绝不覆盖历史版本**）；封面二次合成必须保留原始底图 `*-raw.png`。
- **舞台与文字配色**：每部新片立项时，从城砖青灰 `#254F60`、墨灰 `#333330`、深茶褐 `#654020` 中等概率抽取一款。`research/结构考据与分镜计划.md` 一并记录舞台背景色、主字幕字色、背景标注字色和文字描边色。样张、分段批渲和断点续跑读取同一组色值。章节眉标、结构短签、尺寸数字及图例使用背景标注字色；器物自身的铭文、丝印按实物呈现。
- **配音选择**：每部新片开工先问「本片用人声旁白、AI声旁白，还是沿用无旁白？」选择无旁白时直接制作纯视觉成片。本次请求已明确类别时直接采用。收到「人声」或「AI声」后，在工作区根目录运行 `python3 <skill-dir>/scripts/pick_voice.py "<已确认类别>"`。脚本从 `tts-voice-library/<类别>/` 的直属合格样本中等概率抽取一条。将返回的相对路径记入 `research/结构考据与分镜计划.md`，同一部片的分段、续作和返修沿用该记录。
- **音频声道**：TTS 克隆参考使用 **24 kHz、16 位 PCM、单声道 WAV**，配同名 UTF-8 逐字稿。有声成片统一输出 **48 kHz AAC 立体声（2 声道）**，旁白居中，配乐及环境声保留原有的左右声场。
- **成片硬规格**：`1080×1920`（`9:16`），严格 CFR **`30 fps`（`30/1`）**，`h264 yuv420p tv/bt709/bt709/bt709`，`AAC 48000 Hz stereo`，整轨两遍线性 `loudnorm` 至 `EBU R128 -14.0 ± 0.5 LUFS`、`True Peak ≤ -1.0 dBTP`、`LRA 3.5–7.0 LU`（完全无声成片输出 `-an`，终检传 `--silent-master`，无旁白但有配乐仍为有声）。
- **状态分级纪律**：任何渲染或合成任务必须区分 **`generated` → `technical_pass` → `visual_pass` → `approved` → `delivered`**，严禁把进程退出码 `0` 或文件存在等同于视觉通过。
- **本机与远端算力分离**：读取工作区 `.env` 与 `AGENTS.md`（零硬编码私有 IP/密钥）；考据检索、前景抠图、**所有云端 API 请求（图转 3D、云端生图等 API Key 严禁外传远端）**、各阶段目视审核、用户拍板、Pixabay 原页实查与 Step 6 封面文案留在本机；当配置了 `REMOTE_COMPUTE_SSH` 时，Blender 建模切分、单进程关键帧预检、双进程（`≤ 2`）分段批渲与无损总装迁往远端执行（**严禁擅自本机装 Blender 或将 3D 拆解降级为 2D 纸片动画**），启用时读取 [opt-remote-compute.md](./references/opt-remote-compute.md)。
- **跨 Provider 异构盲审与派发前人工审批**：不预设固定宿主、模型或推理强度；凡涉及独立视觉资产盲审或成片终审，**派发前均须实时拉取可用模型按底层 Provider 家族去重并停下交用户人工确认（严禁同模型自审或静默派发）**，统一遵循 [orchestration-and-audit.md](./references/orchestration-and-audit.md)。
- **默认无口播（可选极简字幕/旁白）**：默认以“视觉因果 + `32px` 极简原位结构短签 + `41px` 底部浅色状态说明 + 纯器乐 BGM”驱动；用户明确要求加口播或水印时，沿用 `x: 645..1040, y: 208..260` 顶栏右上动态避让水印规范（绝不覆盖无水印母版）。

---

## 竖屏黄金甜区硬约束（`1080×1920`，全片强制执行）

默认面向**视频号 / 小红书**全宽甜区构图（仅当项目显式声明发抖音需右侧交互避让时例外）：

| 纵向区间 (`px`) | 分区 | 硬性规范 |
| --- | --- | --- |
| `y: 0 .. 200` | 顶部平台避让区 | 手机状态栏/搜索栏区；仅纯色/暗背景延展，**`0` 文字 / `0` 水印 / `0` 关键主体** |
| `y: 205 .. 265` | 顶栏统一区 | 左上章节眉标 `x: 48..560`（`34px` 衬线/楷体）；右上净空留作可选水印区 `x: 645..1040` |
| `y: 280 .. 1410` | **核心视觉甜区（`x: 36..1044`，`1008×1130`）** | 主视觉器物、放大组件、对角完整组合微缩参照与 `32px` 原位结构短签须 `100%` 稳落本区；**零白底/红顶多行 PPT 卡片**；禁止角落浮签；短签与器物零压边、相互 `IoU = 0` |
| `y: 1420 .. 1490` | 底部主字幕甜区 | 无底框浅色字幕（`NotoSansSC-Bold` 默认 **`41px`**，超宽 `996px` 按 `1px` 微缩至下限 `36px`；本片主字幕字色 + `2px` 配套深色外描边 + `rgba(12,16,24,0.24)` 柔投影；居中 `x=540, y=1455`；**单行 `≤ 16` 字（含标点）、停留 `≥ 0.9s`**） |
| `y: 1500 .. 1920` | 底部平台避让区 | 平台文案栏与进度条区；仅展台/暗底延展，**`0` 字幕 / `0` 正文 / `0` 图源注脚** |

---

## 按需加载路由表（进入对应阶段时再读取）

| 阶段 / 触发条件 | 必读参考分册 | 配套确定性脚本 |
| --- | --- | --- |
| **Phase 0 立项建目录** | 本文件 Phase 0 | [scripts/init_teardown_project.py](./scripts/init_teardown_project.py) |
| **子 Agent / 跨 Provider 盲审派发与审核表** | [references/orchestration-and-audit.md](./references/orchestration-and-audit.md) | `shasum -a 256` + [scripts/qc_video_master.py](./scripts/qc_video_master.py) |
| **Step 1 结构考据、多视角实拍与防错红线** | [references/step1-subject-and-facts.md](./references/step1-subject-and-facts.md) | — |
| **Step 2 混合 3D 建模、洁净分件与材质光效** | [references/step2-hybrid-3d-modeling.md](./references/step2-hybrid-3d-modeling.md) | [scripts/tripo_multiview.py](./scripts/tripo_multiview.py) |
| **Step 3 一镜到底对角微缩舞台与关键帧预检** | [references/step3-continuous-stage-and-qc.md](./references/step3-continuous-stage-and-qc.md) | — |
| *└─ 按需：配置了 `REMOTE_COMPUTE_SSH` 远端节点* | [references/opt-remote-compute.md](./references/opt-remote-compute.md) | — |
| **Step 4–5 分段批渲、Pixabay BGM 与无损总装** | [references/step4-5-render-bgm-and-master.md](./references/step4-5-render-bgm-and-master.md) | [scripts/qc_video_master.py](./scripts/qc_video_master.py) |
| **Step 6（可选）三层标题、`3:4` 封面与发布文案** | [references/step6-cover-and-publish.md](./references/step6-cover-and-publish.md) | [scripts/check_subtitles_and_copy.py](./scripts/check_subtitles_and_copy.py) |

---

## 标准状态机与阶段门禁（Phase 0 + Step 1–6）

### Phase 0：立项、分流与目录初始化
1. 与用户确认目标对象、对象类型（`artifact` 文物 / `product` 工业品）、外观材质偏好（如文物默认推荐“全片真实出土旧貌”）、是否配乐/极简短签与项目短名 `<project-slug>`。
2. 运行 `python3 scripts/init_teardown_project.py --slug <project-slug> --type <artifact|product>` 初始化 `projects/<project-slug>/` 标准目录与 `research/结构考据与分镜计划.md`。

### Step 1：多视角采集、一手考据与争议红线（读 `step1-subject-and-facts.md`）
- 收集 `3–4` 张无遮挡多角度参考实拍（正/侧/背/细节）存入 `assets/refs/`；
- 依据一手权威来源（文物查发掘报告/馆藏档案；工业品查官方规格书/专利图）锁定真实物理尺寸、可拆组件清单、铭文/丝印准确位置与**《结构防错与争议红线清单》**（学界/业界存疑机制一律不画或明示推测）。

### Step 2：混合 3D 建模与真实质感资产（读 `step2-hybrid-3d-modeling.md`）
- **双轨建模选择**：纯规则几何器物直接 Blender 参数化建模；含复杂雕塑或有机曲面者，先在本机前景抠图去展柜反光，调用 [scripts/tripo_multiview.py](./scripts/tripo_multiview.py)（或同类多视图 3D 服务，付费用量前须先核实余额并获授权）生成带真实 UV 的雕塑底模；
- 导入 Blender 执行焊接去重 + `bisect_plane` 质心分区 + `SOLIDIFY` 薄壁掏空（严禁对高面数重建网格直接硬做 `EXACT` 布尔），再参数化精建活动机构、滑槽、啮合榫头与铭文/丝印带，冻结可复现的引擎、构件与 `render/assembly-<摘要>.blend`，定制项目另存建模脚本。

### Step 3：一镜到底连续空间舞台、关键帧预检与盲审拍板（读 `step3-continuous-stage-and-qc.md` + `orchestration-and-audit.md`）
- 使用 `timeline.json` 与内置舞台，必要时加入已核准的 `custom.py`：构建**完整亮相 → 原地爆炸拆开 → 逐件刚体枢轴无偏心放大特写（右侧件放大时左下稳立完整组合微缩参照，左侧件放大时右下稳立完整组合微缩参照，`OBJECT` 材质槽隔离剖视/X 光）→ 微缩回正并物理套接复原 → 物理机理动态实演（调光/流体/电路/传动）**；提前连续化跨段相机、焦距与灯光方程消除接缝跳闪。
- **一次拍板硬门禁**：单进程渲染 `8–12` 张覆盖全要素的关键帧样张（含新/旧材质对比、完整态、爆炸态、全组件放大+完整微缩态、机构极限态、剖视/粒子态、`32px` 短签与 `41px` 主字幕的深底配色与排版）→ 经用户人工确认跨 Provider 异构模型做独立视觉盲审（`research/审核记录-视觉资产阶段.md` `PASS`）→ 用户一次看图拍板后，方可启动全量渲染。

### Step 4：远端双进程分段批渲与断点续跑（读 `step4-5-render-bgm-and-master.md` + `opt-remote-compute.md`）
- 按叙事节拍锁定总帧数 `N` 与左闭右开整数帧区间 `Chunk 01..0N`（对透明/流体/体积渲染重负载段做前后耗时加权切分），远端严格 `≤ 2` 并发 Blender 进程；每段产出无音无水印 `render/chunks/chunk_0k_video.mp4`（段首 IDR）。
- 中断恢复严禁盲目 `rm -rf` 重渲：先检查已有有效 PNG 帧区间与远端残留进程，仅补渲缺失帧后封装；每段完成后跑 [scripts/qc_video_master.py](./scripts/qc_video_master.py) `--chunk-only --expected-frames <len>` 并抽 `6` 帧甜区绿框图复核，按用户授权模式逐段确认或连续推进。

### Step 5：无损流拷贝总装、Pixabay 实页无 Content ID 配乐与接缝终检（读 `step4-5-render-bgm-and-master.md`）
- 全部 `chunk_0k_video.mp4` 以 `ffmpeg -f concat -safe 0 -c:v copy` 无损拼接；无声成片跳过选曲、混音、响度检测，核验母版及可选水印版无音轨。
- **BGM 实页核验**（仅选配音乐时）：在 `https://pixabay.com/music/` 使用浏览器逐页实查（剔除任何 `Content ID Registered` 与不匹配人声曲，触发人机验证须交用户手动处理严禁绕过），向用户呈报纯器乐候选清单；确认后按 SHA-256 去重存入共享库，登记总台账，本片 `bgm/` 建同名链接并写入 `bgm/AUDIO_CREDITS.md`；
- 有声版在整条连续音轨上一次性执行**两遍线性 `loudnorm`** 校准至 `EBU R128 -14.0 ± 0.5 LUFS`、`TP ≤ -1.0 dBTP`、`LRA 3.5–7.0 LU`（`AAC 48000 Hz stereo`），与无损视频流合流递增输出 `*-成片-vN.mp4`。
- 两种交付方式均传 `--chunks-dir`，无声版加 `--silent-master`。跑通 [scripts/qc_video_master.py](./scripts/qc_video_master.py) 全项音视频机检并抽查全部跨段紧邻帧（零黑帧零跳闪），仅在已授权范围内清理本次临时帧与预检图，保留审核证据、定稿分段 MP4 和 3D 脚本。

### Step 6（可选）：三层标题、`3:4` 封面与发布文案包（读 `step6-cover-and-publish.md`）
- 仅当用户要求产出发布素材时进入：先拍板三层互补标题并跑 [scripts/check_subtitles_and_copy.py](./scripts/check_subtitles_and_copy.py) 验字数与禁词 → 确认 `A–H` 封面风格出 `3:4` 封面（主标统一使用本机优设标题黑 `YouSheBiaoTiHei`，保留 `*-raw.png`）→ 交付完整发布包。

---

## 停止与授权红线

- 付费云端 3D/图像生成前，必须先核实余额并明确说明预估成本、获得用户授权后调用；失败不静默切换付费供应商。
- 跨 Provider 盲审派发前、关键帧样张开工全量渲染前、Pixabay 选曲定稿前必须停下等待用户明确确认。
- 遇到验证码或登录弹窗时交由用户在浏览器手动操作，绝不绕过；同一失败原因连续两轮无新进展时停止重复尝试并报告已验证事实与卡点。
