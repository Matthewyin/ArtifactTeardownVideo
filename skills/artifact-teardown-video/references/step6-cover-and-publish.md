# 可选封面与发布稿

用户要求时再制作。先提交一组主推和两组备选三层标题。封面 6–12 字，推荐 8–12 字，四位年份最多 14 字，使用斜杠分隔两行。视频号标题最多 16 字，把动作和疑问说清楚。小红书标题最多 20 字，保留器名或型号及结构关键词。三个标题互补，承诺的动作应在正片出现。禁用夸大、无依据的绝对表述。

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

A–H 封面主标统一使用本机 `~/Library/Fonts/优设标题黑.ttf` 或 `~/Library/Fonts/YouSheBiaoTiHei.ttf`。渲染器校验内部 family `YouSheBiaoTiHei`，缺失、无法读取或指向其他字体时停止出图。 图注和新旧对照标签沿用 `brand.font`。

运行 `python3 "$T" cover`。核对 `cover-image/风格-vN` 的原图字节副本、1200×1600 封面、300×400 缩略图、发布稿与送审摘要。逐字看手机缩略图，复查真实部件数、开口方向、纹饰和品牌。原图中的文字可能在缩小后不可读，优先使用无签原图。脚本核对登记摘要、主题证据、画幅、文本框和标题反差，视图真伪由人工对照原件。确认通过后按用户选配清单交付，不自动发布。

每张登记图的 view_evidence 含 view、image_sha256、source_frame、basis、caption（C 由模板标示，其余 1–18 字）。A 与 H 的 lighting 分别为 low-key、high-key。B 的 parts 至少三件。C 两张 object 和 camera 相同，age 依次 old、new。D 登记 object 与 cut 切面。E 指明 face、motif 和像素 box，按实际编号范围取局部。F 的 drawing 为 geometry，dimensions 列出实测尺寸。G 指明 carrier 和逐点投影 path，必须对照实际路径和出入口。title 仅核三层标题，cover 加风格字母的范围绑定完整发布稿、依据、推定、视图记录与图像字节。换稿、换图、变更依据均需重审。
