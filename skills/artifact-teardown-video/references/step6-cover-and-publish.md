# 封面与发布稿

完整制作默认执行，单项任务按用户要求制作。先提交一组主推和两组备选三层标题。封面 6–12 字，推荐 8–12 字，四位年份最多 14 字，使用斜杠分隔两行。视频号标题最多 16 字，把动作和疑问说清楚。小红书标题最多 20 字，保留器名或型号及结构关键词。三个标题互补，承诺的动作应在正片出现。禁用夸大、无依据的绝对表述。

对每个候选标题写明首屏如何引出、成片哪一秒能看到答案、结尾如何回应。对照[范围评估](step1-5-creative.md)与最终出镜表核算数字。例如“75 项展示”含组合及示意时，不得写成“拆下 75 件”，也不能除以文献中的零件总数。用具体机构或观察动作替代无依据的比例。往期联动写出本期新发现与自然过渡，偏题时只留相关作品或省略。

用户选定标题后，按图源推荐一主两备风格，标明文件和理由。经确认才排版。每种风格使用已经核准的对应视图，合成器不生成未知结构。

| 代码 | 视图 | 适用内容 |
|---|---|---|
| A 暗场典藏 | whole | 完整器物、包浆与材质层次 |
| B 爆炸全景 | explode | 组件展开极值和连接关系 |
| C 新旧对照 | compare | 同视角旧貌与复原示意两张，旧貌在先 |
| D 内部剖视 | section | 可信截面、孔道及壁厚 |
| E 微观纹饰 | motif | 实拍纹饰或丝印局部，主体需经核对 |
| F 工业蓝图 | drawing | 工程几何线稿和尺寸线，尺寸来自实测 |
| G X 光路径 | xray | 已经渲染路径的透视图，青色调 |
| H 极简产品摄影 | product | 亮底单体产品照与留白 |

本片 `publish.json` 提供 `cover_title、channels_title、xhs_title、style、view、images、body_text、source、inference`。`images` 为已登记图片路径数组，除 C 外限一张。正文从器物细节或机构疑问开始，用动作说明结论。文物给出馆藏编号、图版或报告依据，推定复原注明争议。工业品标明具体型号、规格版本和适用范围。无推定时明确说明。禁止杜撰技术性能、铭文和权属。

按[互动指南第 5 节](audience-memory.md)为每个目标平台另附一条置顶追问草稿与对应片段，放在项目文案区或直接随交付消息提供。用 `check_subtitles_and_copy.py copy --body-file` 分别检查草稿禁词。不向 `publish.json` 添加字段，不改合成器已生成的发布稿和审批摘要。若问题进入正文，合成前写入 `body_text`，内容变更重新送审。

A–H 封面主标统一使用本机 `~/Library/Fonts/优设标题黑.ttf` 或 `~/Library/Fonts/YouSheBiaoTiHei.ttf`。渲染器校验内部 family `YouSheBiaoTiHei`，缺失、无法读取或指向其他字体时停止出图。 图注和新旧对照标签沿用 `brand.font`。

运行 `python3 "$T" cover`。核对 `cover-image/风格-vN` 的原图字节副本、1200×1600 封面、300×400 缩略图、发布稿与送审摘要。逐字看手机缩略图，复查真实部件数、开口方向、纹饰和品牌。原图中的文字可能在缩小后不可读，优先使用无签原图。脚本核对登记摘要、主题证据、画幅、文本框和标题反差，视图真伪由人工对照原件。确认通过后按用户选配清单交付。完整制作在成片获批后继续 [Step 7](../SKILL.md#step-7-视频号和小红书草稿箱)，只存草稿。

每张登记图的 view_evidence 含 view、image_sha256、source_frame、basis、caption（C 由模板标示，其余 1–18 字）。A 与 H 的 lighting 分别为 low-key、high-key。B 的 parts 至少三件。C 两张 object 和 camera 相同，age 依次 old、new。D 登记 object 与 cut 切面。E 指明 face、motif 和像素 box，按实际编号范围取局部。F 的 drawing 为 geometry，dimensions 列出实测尺寸。G 指明 carrier 和逐点投影 path，必须对照实际路径和出入口。title 仅核三层标题，cover 加风格字母的范围绑定完整发布稿、依据、推定、视图记录与图像字节。换稿、换图、变更依据均需重审。

## 多端清单

按[多端接口](video-production/matrix.md)执行 `teardown.py matrix`。有旁白以 tts/tts_script.json 登记的定稿路径和摘要作 voiceover，无旁白以核准阶段解说作 stages。将高清拆解图按段穿插，核对 `公众号长文/` 和发布稿 WECHAT_ARTICLE 区。xhs-cards 按全貌、拆件、机关剖视、观展看点排 6–12 张 1200×1600 图。youtube-pack 仅交 main-16x9，指向 `output/vN/16x9/<slug>-16x9-水印版.mp4` 与同目录 qc.json。章节按 30 fps 从 00:00 起，双语标题、简介及章节逐项审校，列馆藏、CC BY、配乐与 AI 合成声明。横封面与无字底图同尺寸，右下 [1740,980,1920,1080] 不叠字。三平台存稿按 [Step 7](../SKILL.md#step-7-三平台草稿箱) 执行。
