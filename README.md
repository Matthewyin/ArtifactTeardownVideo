# artifact-teardown-video

当前版本 **2.2.0**。制作命令、示例及运行条件见[使用指南](skills/artifact-teardown-video/README.md)。

从实物考据出发，为历史文物、古建筑和工业产品制作三维科普视频。可按对象选择结构拆解、工作原理、微观鉴赏、对比研究、沉浸游览或情境复原。

[实物辨认与评论互动](skills/artifact-teardown-video/references/audience-memory.md)从观展经历和器物细节安排观察与揭示，区分使用经验与实物证据。支持无旁白、无字表达，按需提供置顶评论草稿和反馈复盘。

[可选离线动效 1.0](skills/artifact-teardown-video/references/video-production/motion.md) 支持多轨定时、路径运动、轮廓渐绘、局部聚焦、跟随标注、遮罩与逐帧缓存。制备端需自备 GSAP 3.15.0 和两项插件，设置 `GSAP_DIST` 并指定或自动查找 Chrome。无动效项目与冻结后的合成端无需浏览器和 GSAP。

[新片制作补充流程](skills/artifact-teardown-video/references/video-production/reel.md)包含案例对照、代表镜定调、分镜板与动态预演、检索复盘、同版双审核对、节拍建议、资产复用、混音与无声预演、首尾帧输入规划及多画幅封面。仅供新立项完整制作。首尾帧、真实服务和双审派发均未联调。

## 双画幅与多平台交付

新片默认分别制作 9:16 和 16:9，旧单幅项目可继续使用。横版会检查黑边、填充和非等比拉伸。用两套机位投影拆解同一动作。横版机检绑定竖版同帧，打包前复查母版及水印版摘要。在项目目录运行 `python3 "$S/scripts/teardown.py" matrix`，生成公众号长文、小红书图文与 YouTube 双语草稿包。

安装后将 `S` 设为含 `SKILL.md` 的目录。包内含[公共脚本、模板与规范](skills/artifact-teardown-video/references/video-production/README.md)，可单独安装。请按[分发清单](skills/artifact-teardown-video/references/video-production/matrix.md)准备 `matrix.json`、同版素材和机检报告。命令默认只写本地，平台存稿与发布另需授权。[三馆小工具](skills/artifact-teardown-video/references/video-production/minitool.md)为可选分支，需另备工具工程。

## 安装

```bash
npx -y skills add Matthewyin/ArtifactTeardownVideo -g --all
```

## 使用

安装后，可以这样开始：

> 使用 $artifact-teardown-video 制作一期良渚玉琮视频。考据后先给我三种观看路线，比较精华版、完整版和深度版的内容、时长与成本。

每部新片开工先问「本片用人声旁白、AI声旁白，还是沿用无旁白？」选择无旁白时以画面和短签讲清结构。确定配音类别后，技能从工作区音色库对应类别中随机选取一份单声道参考，全片沿用。有声成片输出 48 kHz AAC 立体声。

新片在[创作策划](skills/artifact-teardown-video/references/step1-5-creative.md)阶段确定主问题、实物证据、观看路线和制作深度，再开始建模。批渲前对照实物检查关键帧，并审看代表动作和连续全片预演。内置 `preview` 提供关键帧和风险片段，完整预演的制作与核验见[预演流程](skills/artifact-teardown-video/references/step3-continuous-stage-and-qc.md)。

## 运行依赖

完整引擎按阶段使用 Pillow、NumPy、FFmpeg、ffprobe 和 Blender，具体要求见随包使用指南。

- 支持 Agent Skills 的客户端
- Python 3（用于运行 Skill 内脚本）

## 内容

本仓库包含引擎、公共制作规范、示例和离线回归测试。
