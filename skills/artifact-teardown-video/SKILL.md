---
name: artifact-teardown-video
description: 为历史文物、古代机械、古建筑构造和现代工业产品策划并制作横竖双机位三维科普视频。适用于结构拆解、工作原理、微观纹饰、实物对比、观展互动与评论选题、建筑空间游览与使用情境复原。先考据和评估建模深度，再选路线、建模、动态预演、分段渲染、制作封面文案，审核通过后存入视频号、小红书和 YouTube Studio 草稿箱。不适用于景点地图漫步、纯实拍开箱或软件界面录屏。
metadata:
  version: "2.2.0"
---

# 实体三维拆解科普视频全链路（Artifact Teardown Video）

先让观众看清一个问题，再用实物证据和三维运动给出答案。可拍单件、成组对象或古建筑，新片默认同出原生 9:16 与 16:9，完整制作包含三层标题、`3:4` 封面与发布文案。

> **新片顺序**　考据后先确定观看路线和制作深度，再建模。动作节奏先于帧网格。实物对照、全要素样张、代表性动态选段和连续全片预演一起送审，跨 Provider 独立视觉盲审通过并由用户确认后才批渲，合格分段用 `-c:v copy` 总装。

## 2.2.0 执行入口

生产步骤按下文 Phase 0 与 Step 1–7 顺序执行。命令从 [README](README.md) 进入，按需读 [工程字段与示例](references/engine.md)。统一入口为 [scripts/teardown.py](scripts/teardown.py)，默认连续镜头，明确批准后可用多镜。动作先定轴，旁白适配动作。无旁白时不得调用语音服务。可完全静音、只配乐、只旁白或混合，字幕与短签分轨。仅派生版可烧录。

每次返修保留已批准原件与旧版本。工作节点仅运行核验后的程序和清单，不自动加载工程代码。技术样件只能输出测试状态，禁用网络、定制程序及正式审批。正式输入与人工回查记录须由核验人在工程外登记，见[核验记录](references/orchestration-and-audit.md)。在同一台工作节点上按负载串行或最多两个互不重叠的 Blender 进程执行，内置命令采用单进程。公共规约、人工选型、阶段确认与跨厂商盲审继续有效。

### 仅升级后新立项的完整制作

按[新片制作补充流程](references/video-production/reel.md)在原节点运行 [reel.py](references/video-production/scripts/reel.py)。在制、冻结、续作、旧片补做及单项任务沿旧流程，不迁移、不补审。
- 立项 find 同类案例、实耗、可复用视听素材及获准反馈。Step 1.5 写情绪、三个记忆点、开场、高潮与留白。批量前用代表镜定调。用全貌、材质和结构揭示。动作只走原 Blender 物理运动，frames 不生成文物。
- 用本片参数和分镜，草案期有配乐才按需 timing，只调自由窗。mix 预演核对事件与口播避让。Step 3 将代表镜 tone、timeline.json 对应的全片 board、原 8–12 张关键帧、代表性动作及连续预演一起送原盲审和用户确认，过后才批渲。
- 原适用节点按已批分工 freeze 同版，工程和审美各自独立，经理 check 合并意见，执行返修。保留原跨厂商选型审批、预算、独立终审和用户确认，不增加用户审看。Step 6 在原主题、优设标题黑和系列题签下用 covers 重排 3:4、4:3、16:9，实看缩略图，不扩大发布范围。收尾 archive 并 find 回查。沿用原三维缓存、无声路线或核准配乐，禁止为卡拍改构件运动或套用他片授权。

### 制作时按阶段查阅

用户当前指令优先于 Skill。原初始化命令同时建立[本片设计参数](references/video-production/design-tokens.md)、`render-manifest.json`、`DECISIONS.md`、`HANDOFF.md`，已存在的文件保留。只做咨询、考证或文案时无需初始化。Step 1–3 将组件编号、父子装配关系和枢轴从考据带入建模，按轨迹和复位误差验收。Step 4 按仿真缓存与相机连续性判断能否补帧。

**可选 GSAP 动效 1.0**　Step 3 在 timeline.json 的目标镜加 motion。构件特征逐帧投影到 anchors 并填 part，用编号图核对遮挡，批渲与预演共用，照旧送审连续三维运动。将 S 指向本技能目录，在片内运行 `python3 -B "$S/scripts/motion.py assets/move.json`，见[七项动效、适用边界和复验命令](references/video-production/motion.md)。未选镜头不填该字段。

按需查[公共规范](references/video-production/README.md)。分镜或获批派发时补齐[任务书](references/video-production/shot-contract.md)，跨机装配前[冻结输入](references/video-production/reproducibility.md)，分段与续渲前[检查清单](references/video-production/render-manifest.md)，送审时[分级复检](references/video-production/review-protocol.md)，切换阶段或中断时[记录决定与恢复点](references/video-production/handoff.md)。沿用本流程的预算、审批和审核分工。

---

## 全局默认约定（用户当前明确指令可随时覆盖）

- **对象与现状**　`--type artifact` 用于历史文物、古器物与古建筑，`--type product` 用于工业产品。先识别具体藏品、建筑年代和现状或产品型号，区分出土、修复、当今实景与历史复原。观看方式由 Step 1.5 选择。
- **项目目录与版本保护**：`projects/<project-slug>/`；成片按 `v1 / v2 / v3 ...` 递增命名（**绝不覆盖历史版本**）；封面二次合成必须保留原始底图 `*-raw.png`。
- **舞台与文字配色**：每部新片立项时，从城砖青灰 `#254F60`、墨灰 `#333330`、深茶褐 `#654020` 中等概率抽取一款。`research/结构考据与分镜计划.md` 一并记录舞台背景色、主字幕字色、背景标注字色和文字描边色。样张、分段批渲和断点续跑读取同一组色值。章节眉标、结构短签、尺寸数字及图例使用背景标注字色；器物自身的铭文、丝印按实物呈现。
- **配音选择**：每部新片开工先问「本片用人声旁白、AI声旁白，还是沿用无旁白？」选择无旁白时沿用纯视觉叙事流程，照常选向和预演。本次请求已明确类别时直接采用。收到「人声」或「AI声」后，在工作区根目录运行 `python3 <skill-dir>/scripts/pick_voice.py "<已确认类别>"`。脚本从 `tts-voice-library/<类别>/` 的直属合格样本中等概率抽取一条。将返回的相对路径记入 `research/结构考据与分镜计划.md`，同一部片的分段、续作和返修沿用该记录。
- **音频声道**：TTS 克隆参考使用 **24 kHz、16 位 PCM、单声道 WAV**，配同名 UTF-8 逐字稿。有声成片统一输出 **48 kHz AAC 立体声（2 声道）**，旁白居中，配乐及环境声保留原有的左右声场。
- **成片硬规格**：`1080×1920`（`9:16`）与 `1920×1080`（`16:9`），严格 CFR **`30 fps`（`30/1`）**，`h264 yuv420p tv/bt709/bt709/bt709`，`AAC 48000 Hz stereo`，整轨两遍线性 `loudnorm` 至 `EBU R128 -14.0 ± 0.5 LUFS`、`True Peak ≤ -1.0 dBTP`、`LRA 3.5–7.0 LU`（完全无声成片输出 `-an`，终检传 `--silent-master`，无旁白但有配乐仍为有声）。
- **状态分级纪律**：任何渲染或合成任务必须区分 **`generated` → `technical_pass` → `visual_pass` → `approved` → `delivered`**，严禁把进程退出码 `0` 或文件存在等同于视觉通过。
- **本机与远端算力分离**：读取工作区 `.env` 与 `AGENTS.md`（零硬编码私有 IP/密钥）；考据检索、前景抠图、**所有云端 API 请求（图转 3D、云端生图等 API Key 严禁外传远端）**、各阶段目视审核、用户拍板、Pixabay 原页实查与 Step 6 封面文案留在本机；当配置了 `REMOTE_COMPUTE_SSH` 时，Blender 建模切分、单进程关键帧预检、双进程（`≤ 2`）分段批渲与无损总装迁往远端执行（**严禁擅自本机装 Blender 或将 3D 拆解降级为 2D 纸片动画**），启用时读取 [opt-remote-compute.md](./references/opt-remote-compute.md)。
- **跨 Provider 异构盲审与派发前人工审批**：不预设固定宿主、模型或推理强度；凡涉及独立视觉资产盲审或成片终审，**派发前均须实时拉取可用模型按底层 Provider 家族去重并停下交用户人工确认（严禁同模型自审或静默派发）**，统一遵循 [orchestration-and-audit.md](./references/orchestration-and-audit.md)。
- **默认无口播（可选极简字幕/旁白）**：默认以“视觉因果 + `32px` 极简原位结构短签 + `41px` 底部浅色状态说明 + 纯器乐 BGM”驱动；国内与 YouTube 草稿均须从无水印母版另压水印版。竖版沿用 `x: 645..1040, y: 208..260` 顶栏右上动态避让水印规范（绝不覆盖无水印母版）。

---

## 原生横版与双机位

新片默认 `--aspect dual`，在制旧片沿用单幅，单项可指定 `--aspect 9:16` 或 `--aspect 16:9`。同一 Blender 分件、物理轨迹和帧号分别走 `artifact` 与 `artifact-16x9` 相机和渲染缓存。禁止将竖屏扩边、加黑框、填底色或模糊边、镜像或拉伸成横屏。

横版平台净空 y 0–36 和 1024–1080，顶栏 y 40–96，水印 `[1420,44,1864,96]`。主视图、对角完整组合参照与 32px 原位结构短签在 `[64,108,1856,924]` 内。字幕带 y 936–1016，中心 (960,976)，42px。预检、分段、总装逐幅执行，按[工程字段](references/engine.md)核对同镜竖帧、实际水印与摘要。

## 竖屏黄金甜区硬约束（`1080×1920`，全片强制执行）

默认面向**视频号 / 小红书**全宽甜区构图（仅当项目显式声明发抖音需右侧交互避让时例外）：

| 纵向区间 (`px`) | 分区 | 硬性规范 |
| --- | --- | --- |
| `y: 0 .. 200` | 顶部平台避让区 | 手机状态栏/搜索栏区；仅纯色/暗背景延展，**`0` 文字 / `0` 水印 / `0` 关键主体** |
| `y: 205 .. 265` | 顶栏统一区 | 左上章节眉标 `x: 48..560`（`34px` 衬线/楷体）；右上净空留作水印区 `x: 645..1040` |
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
| **Step 1.5 创作策划与范围选择** | [选题、三案与三档评估](references/step1-5-creative.md) | `shasum -a 256` 核对所选版本 |
| **新片互动、实物辨认、置顶草稿或评论复盘** | [观众观察与经验](references/audience-memory.md) | 随选向设计，按实物与预演核对。单做复盘不建模 |
| **Step 2 混合 3D 建模、洁净分件与材质光效** | [references/step2-hybrid-3d-modeling.md](./references/step2-hybrid-3d-modeling.md) | [scripts/tripo_multiview.py](./scripts/tripo_multiview.py) |
| **Step 3 观看路径、关键帧与动态预演** | [references/step3-continuous-stage-and-qc.md](./references/step3-continuous-stage-and-qc.md) | — |
| *└─ 按需：配置了 `REMOTE_COMPUTE_SSH` 远端节点* | [references/opt-remote-compute.md](./references/opt-remote-compute.md) | — |
| **Step 4–5 分段批渲、Pixabay BGM 与无损总装** | [references/step4-5-render-bgm-and-master.md](./references/step4-5-render-bgm-and-master.md) | [scripts/qc_video_master.py](./scripts/qc_video_master.py) |
| **Step 6 三层标题、`3:4` 封面与发布文案** | [references/step6-cover-and-publish.md](./references/step6-cover-and-publish.md) | [scripts/check_subtitles_and_copy.py](./scripts/check_subtitles_and_copy.py) |
| *└─ 可选 Step 6.5：小红书 3D 互动小工具（含旧片单补）* | [小红书互动小工具](references/video-production/minitool.md) | 复用 `$XHS_MINITOOLS_ROOT/`+ `redapp-cli` |
| **Step 7 三平台草稿箱** | [三平台草稿](references/video-production/platform-drafts.md) | 本机 `$ego-browser` |

---

## 标准状态机与阶段门禁（Phase 0 + Step 1–7）

### Phase 0：立项、分流与目录初始化
1. 从用户要求和已有资料提取目标、对象类型、实物状态、声音、短签和项目短名。明确的决定直接沿用。初始化文件中的默认舞台只作候选。
2. 运行 `python3 scripts/init_teardown_project.py --slug <project-slug> --type <artifact|product>` 初始化 `projects/<project-slug>/` 标准目录与 `research/结构考据与分镜计划.md`。

### Step 1：多视角采集、一手考据与争议红线（读 `step1-subject-and-facts.md`）
- 收集 `3–4` 张无遮挡多角度参考实拍（正/侧/背/细节）存入 `assets/refs/`；
- 依据一手权威来源（文物查发掘报告/馆藏档案；工业品查官方规格书/专利图）锁定真实物理尺寸、可拆组件清单、铭文/丝印准确位置与**《结构防错与争议红线清单》**（学界/业界存疑机制一律不画或明示推测）。
- 按[互动指南](references/audience-memory.md)查相关往期和已授权的反馈，找 3–5 条观展、辨认或使用经历，分清俗称、个人判断与实物证据。材料不足报实数。

### Step 1.5 建模前选向（读[创作策划](references/step1-5-creative.md)）

- 结合原件、特色素材与往期，筛选 10 个知识点，证据不足按实数。给三条有不同看点的路线、前三秒声画与收尾，比较精华版、完整版、深度版的覆盖、成本和工期。每案说明哪一处能让观众自己发现、可以补充什么。随推荐组合保留 1–2 处自然互动，不适合可省略。
- 一次确认路线与深度，允许混搭。已指定或明确授权代选的部分不重复问。未定时先交策划，暂停建模。续作按原决定处理，技术样件与单项咨询不走新片审批。

### Step 2：混合 3D 建模与真实质感资产（读 `step2-hybrid-3d-modeling.md`）
- 按选定范围和证据等级建模，关键部位逐一制作实物与渲染同角度对照。单体、铸连件保持完整，剖示与展示分区单独标明。
- **双轨建模选择**：纯规则几何器物直接 Blender 参数化建模；含复杂雕塑或有机曲面者，先在本机前景抠图去展柜反光，调用 [scripts/tripo_multiview.py](./scripts/tripo_multiview.py)（或同类多视图 3D 服务，付费用量前须先核实余额并获授权）生成带真实 UV 的雕塑底模；
- 仅对有分件和壁厚依据的区域在 Blender 中按需执行焊接去重 + `bisect_plane` 质心分区 + `SOLIDIFY` 薄壁掏空（严禁对高面数重建网格直接硬做 `EXACT` 布尔），再参数化精建活动机构、滑槽、啮合榫头与铭文/丝印带，冻结可复现的引擎、构件与 `render/assembly-<摘要>.blend`，定制项目另存建模脚本。

### Step 3 观看路径、预演与盲审（读[舞台预检](references/step3-continuous-stage-and-qc.md)及[审核规则](references/orchestration-and-audit.md)）
- 按所选路线编排 `timeline.json`。可拆件采用真实拆装和对角完整参照，单体用环绕与同步细节，多对象保持身份对应，游览保持空间连续。需要定制时仅用本次获批的程序。依照[观察与揭示](references/audience-memory.md)让所指细节保持可见。无旁白靠动作表达，已选无字时不加互动字幕。
- 单进程出 8–12 张关键帧，另附同角度对照、代表性动作和低成本连续全片预演。检查静音可懂性、特写停留与转场。用户批准派发后进行跨 Provider 独立视觉盲审，`research/审核记录-视觉资产阶段.md` 获得 `PASS` 后，将同版材料一次交用户确认，方可批渲。

### Step 4：远端双进程分段批渲与断点续跑（读 `step4-5-render-bgm-and-master.md` + `opt-remote-compute.md`）
- 按叙事节拍锁定总帧数 `N` 与左闭右开整数帧区间 `Chunk 01..0N`（对透明/流体/体积渲染重负载段做前后耗时加权切分），远端严格 `≤ 2` 并发 Blender 进程；每段产出无音无水印 `render/chunks/chunk_0k_video.mp4`（段首 IDR）。
- 中断恢复严禁盲目 `rm -rf` 重渲：先检查已有有效 PNG 帧区间与远端残留进程，仅补渲缺失帧后封装；每段完成后跑 [scripts/qc_video_master.py](./scripts/qc_video_master.py) `--chunk-only --expected-frames <len>` 并抽 `6` 帧甜区绿框图复核，按用户授权模式逐段确认或连续推进。

### Step 5：无损流拷贝总装、Pixabay 实页无 Content ID 配乐与接缝终检（读 `step4-5-render-bgm-and-master.md`）
- 全部 `chunk_0k_video.mp4` 以 `ffmpeg -f concat -safe 0 -c:v copy` 无损拼接；无声成片跳过选曲、混音、响度检测，核验母版及水印版无音轨。
- **BGM 实页核验**（仅选配音乐时）：在 `https://pixabay.com/music/` 使用浏览器逐页实查（剔除任何 `Content ID Registered` 与不匹配人声曲，触发人机验证须交用户手动处理严禁绕过），向用户呈报纯器乐候选清单；确认后按 SHA-256 去重存入共享库，登记总台账，本片 `bgm/` 建同名链接并写入 `bgm/AUDIO_CREDITS.md`；
- 有声版在整条连续音轨上一次性执行**两遍线性 `loudnorm`** 校准至 `EBU R128 -14.0 ± 0.5 LUFS`、`TP ≤ -1.0 dBTP`、`LRA 3.5–7.0 LU`（`AAC 48000 Hz stereo`），与无损视频流合流递增输出 `*-成片-vN.mp4`。
- 逐段对照策划和实际出镜表，核验首屏、关键动作、互动所指的可见细节、答案及收尾。未出现的内容不得计入交付或标题。
- 两种交付方式均传 `--chunks-dir`，无声版加 `--silent-master`。跑通 [scripts/qc_video_master.py](./scripts/qc_video_master.py) 全项音视频机检并抽查全部跨段紧邻帧（零黑帧零跳闪），仅在已授权范围内清理本次临时帧与预检图，保留审核证据、定稿分段 MP4 和 3D 脚本。

### Step 6：三层标题、`3:4` 封面与发布文案包（读 `step6-cover-and-publish.md`）
- 完整制作默认进入，单项交付按约定范围执行。先拍板三层互补标题并跑 [scripts/check_subtitles_and_copy.py](./scripts/check_subtitles_and_copy.py) 验字数与禁词 → 确认 `A–H` 封面风格出 `3:4` 封面（主标统一使用本机优设标题黑 `YouSheBiaoTiHei`，保留 `*-raw.png`）→ 交付完整发布包。
- 需要发布文案时分平台附置顶评论草稿，不自动发送。有真实反馈或单独复盘时，按[互动指南第 5 节](references/audience-memory.md)筛选下期线索，回到 Step 1 核实。

完整制作在本机按[多端接口](references/video-production/matrix.md)准备 `matrix.json`，执行 `python3 -B <skill-dir>/scripts/teardown.py matrix`。默认同时交公众号长文（有旁白 `voiceover`，无旁白 `stages`，穿插核准高清拆解静帧）、小红书 6–12 张 1200×1600 全貌、爆炸分件、核心机关剖视与观展看点图卡，以及 YouTube Studio `main-16x9` 双语包。横版封面留出右下时长标。正式片另有明确授权才加 `--draft` 存公众号 news 草稿。

### 可选 Step 6.5：小红书 3D 互动小工具（默认关闭，支持旧片单补）

仅当 Step 1.5 立项标记 `minitool: true` 或用户明确要求制作/补做小红书互动小工具时启用，按 [小红书互动小工具](references/video-production/minitool.md) 执行。默认沿用 `3d-teardown` 路线，在 `$XHS_MINITOOLS_ROOT/artifact-collection/exhibits/<project-slug>/` 复用远端 Blender 分件脚本与 Step 6 1:1 渲染图 / 3:4 封面，完成减面烘焙、离线审计、`$ego-browser` 竖屏实帧抽检，并经全局 `redapp-cli` 完成手机扫码预览确认与按需送审，结果回写 `DECISIONS.md`。

新片在终审和封面文案定稿后，向《器物拆解博物架》增量注册展品。馆根为 `$XHS_MINITOOLS_ROOT/artifact-collection`。只使用本馆获准的应用身份。先备好唯一编号的展品目录，再执行 `node $XHS_MINITOOLS_ROOT/shared/register-exhibit.mjs artifact <展品目录>`。整馆回测新旧展品、离线加载与切换释放，按整馆 ZIP 审计。另获预览确认与送审授权后才能送审。

### Step 7 三平台草稿箱

本版成片通过 `review` 和 `approve`，达到 `approved` 且 Step 6 成品封面与发布稿核准后，按[三平台草稿流程](references/video-production/platform-drafts.md)在本机使用 `$ego-browser`。核对授权范围、账号和定稿摘要，逐条查重。视频号存 9:16 水印版，小红书分别存 9:16 水印视频和 3:4 主题图文，YouTube Studio 只存已机检 16:9 水印正片与横版封面，按 `youtube-drafts.json` 填中英双语标题、简介、章节、署名和合成声明。逐条从草稿箱重开回读，单记版权 Checks 状态。禁止公开、定时、私密或不公开发布，禁止送发布审核。技术样片、待审件和无水印母版不得上传。仅用获批交付版与配套文案，保留出处和推定说明。`deliver` 仍只登记真实交付回执。

---

## 停止与授权红线

- 付费云端 3D/图像生成前，必须先核实余额并明确说明预估成本、获得用户授权后调用；失败不静默切换付费供应商。
- 跨 Provider 盲审派发前、样张与动态预演送审通过后启动全量渲染前、Pixabay 选曲定稿前必须停下等待用户明确确认。
- 遇到验证码或登录弹窗时交由用户在浏览器手动操作，绝不绕过；同一失败原因连续两轮无新进展时停止重复尝试并报告已验证事实与卡点。
