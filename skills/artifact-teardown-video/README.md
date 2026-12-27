# 实体拆解视频 2.2.0

[SKILL.md](SKILL.md) 管考据、制作顺序、预算、审核与停止条件。引擎只在单片目录内运行。主轴取自动作帧，旁白须装得下已确认的动作。工程素材与审批留在项目，定制代码只有获得本次显式信任后才能执行。

## 运行条件

Python 3.11 以上、Pillow、NumPy、FFmpeg 和 ffprobe，节点使用 Blender 5.2 的 Cycles 与未压缩多层 EXR。公共规范仍在 [video-production](references/video-production/README.md)。语音、授权、传输和混音代码从景点版 2.0.3 提取到本包，按阶段导入，两个包可以独立更新。使用已有工具，缺项先报告。

在工作区设定变量，初始化后进入单片目录。原 `init_teardown_project.py`、`pick_voice.py`、`check_subtitles_and_copy.py`、`qc_video_master.py`、`tripo_multiview.py` 仍可用。

```sh
S="$HOME/.agents/skills/artifact-teardown-video"
T="$S/scripts/teardown.py"
python3 "$T" init --slug bronze-lamp --type artifact
cd projects/bronze-lamp
```

新片默认双幅。在制单幅缺少 `aspect` 时仍走旧竖版。单项初始化加 `--aspect 9:16` 或 `--aspect 16:9`。先在 teardown.json 填核准的 brand.watermark。按[工程字段](references/engine.md)分别设计两路投影。完整制作需在本机准备[多端清单](references/video-production/matrix.md)，运行 `python3 -B "$T" matrix` 同出公众号长文、3:4 主题图文与 YouTube Studio 双语包。公众号 news 仅获准后另加 `--draft`。

## 从空目录跑技术小样

在独立空目录使用 [prepare.py](examples/prepare.py)，可选 `lamp` 古灯、`gear` 工业齿轮、`jade` 单体玉琮四面八个几何定位记号、`groups` 外壳与电路板。程序自行构造全部输入。示意件没有历史考据效力，禁止作为生产素材或批准记录。样例使用 `td-demo-` 保留短名、`fixture=true`、画面常驻技术标识，三维层与编号层均为原生 1080×1920 和 1920×1080，普通测试帧 4 采样，第一镜中帧 48 采样。生产为原生 1080×1920 和 1920×1080、48 采样。样例只写 `output/test/vN`，禁止进入审核、批准与交付。更改短名不得挪用测试结果。

```sh
python3 "$S/examples/prepare.py" lamp
cd projects/td-demo-lamp
python3 "$T" plan
python3 "$T" check
# 以下三步由受控调度器在隔离的离线三维节点内运行。跨机后先重建计划。
python3 "$T" plan --revise
python3 "$T" preview
python3 "$T" render
python3 "$T" master
```

样件不得运行 remote、voice、Tripo 或 custom.py。先查节点负载，外部调度器仅放入单独临时工作目录，保持包与公共规范相对目录。本机与节点均须隔离网络。只传自建示意输入清单，不传 .env。查看 render/preview.json、output/test/v1 下的清单、出镜证据和解码片。玉琮另需示例生成的八张纹饰图与台账。

## 正式制作

正式新片先做[考据](references/step1-subject-and-facts.md)和[创作策划](references/step1-5-creative.md)。只给器名也要主动提案。选定路线和档位后再建模，按实际决定填写舞台、声音和镜头模式。初始化示例及技术样件不代表用户选择。

1. 先按[回查规则](references/orchestration-and-audit.md)由独立管理员分别在本机和节点置备系统信任配置、只读核验镜像与记录摘要。TEARDOWN_REGISTRY 和 REMOTE_TEARDOWN_REGISTRY 只能选择已登记镜像。计费另需[账户和台账](references/step2-hybrid-3d-modeling.md)的独立置备，安装本包不会创建授权或改变系统权限。按[组件与动作格式](references/engine.md)录入三份 JSON 和证据，完成计划、实拍隐私检查、许可核验。项目目录须与 `slug` 相同。执行 `plan` 与 `check`。改版须 `plan --revise`，旧清单写入 `render/history`。公共检查器可直接用 `python3 "$S/references/video-production/scripts/project.py" check .`。公共检查器对原始时间轴报变化，新引擎比较逐镜规格决定哪些三维缓存可用。
2. 选旁白时先审稿，再本机 `voice`，重做一条用 `voice --redo seg_02`。核对逐句 ASR、试听和 SRT，用户确认后再 `plan --revise`。其他声音模式不调用语音服务。
3. [远端分册](references/opt-remote-compute.md)说明节点与同步要求。首次推送清单后，返修只推具体输入，远端 `plan --revise` 冻结节点版本。若旧清单不同，不重复推送覆盖。`preview` 一次一个 Blender，项目占写锁。另按[预演流程](references/step3-continuous-stage-and-qc.md)制作连续全片预演，与同角度实物对照、样张及风险片一起通过独审和用户确认后再 `render`，同一实现按顺序补缺帧，最多只用一个 Blender。定制项目在两个命令后都加 `--trust` 和已人工核对的程序摘要。
4. `master` 仅生成待审件。双机位的 `output/vN/{9x16,16x9}/` 各有 clean.mp4、带画幅后缀的水印版、分段、QC、出镜证据与所选字幕，整版共用审批快照。旧单幅保留原路径。每次占用新版本目录，失败不更新有效清单。状态依次经 `review`、`approve`、`deliver`，须分别有独审、用户审批、实际交付回执。最后一条只登记已完成的交付，不发送、不发布。审批格式和范围见[审核分册](references/orchestration-and-audit.md)。
5. 完整制作执行 `cover`，先按[封面分册](references/step6-cover-and-publish.md)确认三层标题和风格。成片获批、封面和文案定稿后，按 [Step 7](SKILL.md#step-7-三平台草稿箱) 在本机存三平台视频及小红书图文草稿并回读。交接时更新 `DECISIONS.md` 和 `HANDOFF.md`，记录授权、争议、未完成项、下一条命令和当前节点。

## 回归与边界

`python3 -B -m unittest discover -s "$S/tests" -v` 在临时目录运行，不连接外部服务。真实三维须另跑上述四例并打开解码图。所有演示均须遵守视觉盲审分工。脚本无法验证发言者真实身份、依据内容或美术品质。复杂装配、公差、流体、闭环机构须依据实测资料定制或烘焙，不得仅凭自动检查认定物理正确。详见[版本记录](CHANGELOG.md)。
