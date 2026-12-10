# 多子 Agent 协作、跨 Provider 盲审调度与阶段核对表

本文件是全流程**子 Agent 审批、跨底层模型厂商（Provider 家族）盲审派发、原稿防篡改校验、产物状态分级与独立审核清单**的唯一规范源。技能内不预设任何固定宿主、具体模型名称或推理强度。

---

## 一、跨 Provider 异构选型与人工确认硬门禁

1. **实时拉取可用目录并按底层 Provider 家族去重**：
   - 解析 Orca 可执行命令（优先环境变量 `$ORCA_CLI_COMMAND`，未注入时用 `orca`，下称 `ORCA`），严禁用主会话内置同模型 `subagent` 自审；
   - 每次发起子 Agent 或盲审前，实时执行 `ORCA agent installed --json` 与 `ORCA agent models --environment local --agent <id> --json`；
   - **必须按底层大模型厂商（Provider 家族）判定异构**，不能只看 `--agent` 宿主名（同一宿主如 `antigravity` 或 `codex` 下可能同时路由 Google Gemini、Anthropic Claude、OpenAI GPT、DeepSeek、Kimi、xAI、Z.ai 等不同厂商）：
     - **Step 1 结构考据一审（可选高风险考据启用）**：剔除执笔方所属 Provider 家族；
     - **Step 3 视觉资产与全要素关键帧盲审（强制）**：主会话、三维建模执行方与独立视觉盲审方**均须支持高清图像读取与像素级视觉细节核验**（禁用纯文本通道）；**盲审方的底层 Provider 须同时异于主会话与建模执行方**；
     - **Step 5 成片独立终审（按需启用）**：同上要求异构视觉模型核验跨段接缝与甜区总表。
2. **派发前强制人工确认（严禁自动默认选型或静默派发）**：
   - 每次派发独立审核或三维子 Agent 前，主会话**必须停下**向用户提交本次运行的「子 Agent 规划」（列明已用模型标识、任务分工、过滤后候选 `--agent`、`--model`、底层 Provider 与建议 `--effort`）；
   - **收到用户明确回复确认后方可派发**（非 Orca 环境同样须先由用户确认跨 Provider CLI 与模型，再以只读沙箱调用）。

---

## 二、原稿 `SHA-256` 防篡改、状态分级与同审核员闭环

1. **产物五级状态分离**：
   - 严禁把进程退出码 `0` 或文件生成当成审核通过；全流程按以下五级明确记录状态：
     - `generated`（脚本/渲染退出成功且产物落盘）
     - `technical_pass`（确定性机检通过：分辨率、CFR、帧数、黑帧、EBU R128）
     - `visual_pass`（跨 Provider 盲审或主会话逐帧目检通过）
     - `approved`（用户明确拍板确认）
     - `delivered`（最终递增版本归档交付）
2. **记录被审文件哈希与只读任务书**：
   - 派发前对被审脚本、参考照片与样张图计算 `shasum -a 256`；
   - 用写文件工具写入 `projects/<slug>/research/_orca_spec_stepX_audit.md`（**严禁使用 `<<` heredoc 或 `<<<` here-string**）；
   - 任务书硬边界：**盲审 Worker 仅允许创建/覆盖对应的 `research/审核记录-*.md`（或 `审核记录-成片-vN.md`），严禁修改任何被审脚本、模型、参考图或成片**，不采信实施方自评；末行写明 `Placement: this machine (local), the user named it.`；
   - 非 Git 文件夹工作区固定传 `--environment local --worktree current`：
     ```bash
     ORCA orchestration worker-start \
       --environment local --worktree current \
       --agent <user-confirmed-agent> --model <user-confirmed-model> \
       [--effort <user-confirmed-effort>] \
       --task-title "<阶段审核标题>" \
       --spec-file projects/<slug>/research/_orca_spec_stepX_audit.md
     ```
   - **派发后立即结束当前回合**（严禁轮询 `check` 或直接读终端），等待 Worker 调用 `worker_done` 自动唤醒主会话。
3. **唤醒核验与 `BLOCK` 同审核员闭环**：
   - 唤醒后复算被审文件 `shasum -a 256` 确认零越权改动，核查审核报告头部是否完整记录各方 `--agent / --model / Provider`、原稿哈希及总结论（`PASS | BLOCK`）；
   - 若为 `BLOCK` / `FAIL`：主会话按像素坐标与条目精准返修并重算哈希，将返修说明写入临时文件后执行：
     `ORCA orchestration send --to dispatch:<dispatch_id> --subject "复核返修项" --body-file <path>`
     唤醒**同一个审核 Worker** 闭环复核（无需更换模型）；同一分歧连续 **`2` 轮**未过即停止循环，汇总交用户裁决；
   - 拿到 `PASS` 后删除临时 `_orca_spec_*.md` 与消息文件。

---

## 三、阶段独立盲审核对表（Auditor Checklists）

### 表 A｜Step 1 结构考据与争议红线复核（按需输出 `research/审核记录-结构考据.md`）
- [ ] **一手依据核实**：文物已核对考古发掘报告/馆藏官网的精确尺寸、组件数量、接合方式与逐字铭文；工业品已核对官方规格书/专利结构图，无虚构性能指标或营销夸张表述。
- [ ] **争议红线隔离**：凡学界或业界尚存争议的构造/功能（如未经实证的盛水假设或内部猜想结构），均已列入红线清单并避免以既定事实呈现。
- [ ] **参考实拍齐备**：多角度参考图（正/侧/背/细节）清晰对应目标本体，版本/型号核对无误（警惕同名称不同藏品或不同代际产品混淆）。

### 表 B｜Step 3 视觉资产与全要素关键帧盲审（强制输出 `research/审核记录-视觉资产阶段.md`）
- [ ] **3D 分件与几何完整性**：放大核查全部独立组件与爆炸图——无布尔残留碎块、无切伤相邻部位（如误切下颌、误切肩臂断口、漏合并托手）、薄壁掏空厚度合理、内部可见面无穿模或破洞。
- [ ] **铭文/丝印与机构运动真实性**：逐字核对铭文或丝印内容与所处部件位置（严禁张冠李戴）；核查活动机构极限帧（如双屏调光宽→窄→宽开口角度、齿轮啮合、滑槽限位），确认旋转/滑动方向与光学/物理反馈方向完全一致而非反转。
- [ ] **一镜到底对角完整微缩舞台**：核查左侧组件与右侧组件展示帧——左下/右下角的微缩参照器物始终**100% 完整且组合在一起**（不缺件、不散架），按左右侧准确换边；主角开启 X 光/剖视时，微缩参照体保持实体不透明且材质质感不串染。
- [ ] **材质、光效与真实感**：出土文物旧貌（铜锈/氧化包浆）或工业 PBR 材质贴合实拍参考，不过曝不发白；明火/发光体保持真实物理色温与柔和低频波动，无电灯泡式硬频闪或惨白死球。
- [ ] **黄金甜区、字号与标注零压边**：全部关键帧主体（含突出短柄、悬空顶件与微缩参照）`100%` 稳落 `x: 36..1044, y: 280..1410`；通高标尺上下端严格对齐器顶与底足；`32px` 指示短签落于净空底、锚点精准落于真实可见物面、短引线不穿文字、彼此 `IoU = 0`；底部 `41px` 白晕墨字字幕单行 `≤ 16` 字稳落 `y: 1420..1490`；零工程代号泄露上屏。

### 表 C｜Step 4 分段复核 & Step 5 成片终检（终审输出 `审核记录-成片-vN.md`）
- [ ] **客观机检全绿**：[qc_video_master.py](../scripts/qc_video_master.py) 全项通过（`1080×1920`、`30/1` 严格 CFR、`h264 yuv420p bt709`、精确总帧数 `N = sum(f_end - f_start)`、`0` 黑帧；有音轨时 `AAC 48000 Hz stereo`、整轨 `-14.0 ± 0.5 LUFS` / `TP ≤ -1.0 dBTP` / `LRA 3.5–7.0 LU` 禁砖墙；历史版本 `v1/v2/...` 完好未覆写）。
- [ ] **跨段接缝零跳闪**：逐一核对全部跨段前后紧邻帧（`f_end - 1` vs `f_end`），同机位连续段在相机位置、焦距、灯光能量、材质状态与烟雾/粒子上像素级连续，无瞬间跳光、无黑帧、无对象瞬移。
- [ ] **配乐版权与可选封面文案**：`bgm/AUDIO_CREDITS.md` 已登记 Pixabay 原页直链及“无 Content ID”实查记录；若启用 Step 6，三层标题已过 [check_subtitles_and_copy.py](../scripts/check_subtitles_and_copy.py) 核验且 `3:4` 封面通过双列缩略可读性检查。
