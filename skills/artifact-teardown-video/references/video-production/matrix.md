# 多端发布接口

供景点、文物和烹饪三个制作入口调用。只读取本片已审数据，沿用原有机检、终审与授权。所有操作在本机完成。除公众号显式 `--draft` 外，命令只做离线工作。小红书与 YouTube 另走 [本机草稿流程](platform-drafts.md)。

## 命令与返回值

以下在公共规范目录执行。P 指向本片分发目录，里面存放定稿、素材与机检报告。使用已装 Pillow 与 NumPy 的解释器、ffmpeg、ffprobe，图卡还需 `~/Library/Fonts/NotoSansSC-{Bold,Regular}.otf`。命令成功输出 JSON 或产物路径，校验失败非零退出。

```sh
PY=python3
S="$PWD/scripts"
P="/本片目录"
"$PY" -B "$S/project.py" init "$P/横版" --profile scenic-16x9
"$PY" -B "$S/aspect_guard.py" wide "$P/横版.mp4" --portrait "$P/竖版.mp4" --frame 120
"$PY" -B "$S/aspect_guard.py" mount "$P/装裱.png" "$P/原照.jpg" --box 60 660 1020 1260 --background '#eeddbc' --attribution-on-image
"$PY" -B "$S/matrix_content.py" xhs-cards "$P"
"$PY" -B "$S/matrix_content.py" xhs-archival-cards "$P"
"$PY" -B "$S/matrix_content.py" youtube-pack "$P"
"$PY" -B "$S/wechat_article.py" "$P"
```

后四条命令默认读本片 `matrix.json`，可用 `--input <片内相对路径>` 改名。顶层共用 `{"branch":"scenic","version":"v1"}`，branch 可选 scenic、artifact、cooking，版本为 v 加正整数。按所需命令在顶层增加对应区块，无需提供其余区块。路径相对 P，禁止隐藏路径、绝对路径和逃逸项目的链接。下例中的摘要用实际文件的 64 位小写 SHA-256 替换。所有 approved、verified、署名和审查结论由上游核验后提供，脚本不代签。

Python 入口在 sys.path 加入 scripts 后使用。project 为 `Path(...).resolve()`，job 用 `matrix_io.load_job(project, "matrix.json")` 读取。构图函数返回字典，其余生成函数返回 Path，烹饪默认跳过长文返回 None。异常须阻断该交付，禁止带病上传。

| 模块 | 函数 |
| --- | --- |
| aspect_guard | `check_wide(wide, portrait=None, frame=0)`、`check_mount(mounted, source, box, background, attribution_on_image=False)` |
| reel_media | `check_cover_16x9(layout, image=None, raw=None)`，成功返回 None，两个图像参数均为 Pillow 图像 |
| matrix_content | `xhs_cards(project, job, archival=False)`、`youtube_pack(project, job)`、`chapters(timeline, fps, total)` |
| wechat_article | `build_article(project, job, include_cooking=False, draft=False)` |

## 原生构图与无裁切装裱

wide 接受图像、MP4/MOV/MKV/WebM 或 Python 的 Pillow 图像。视频按解码顺序从零抽指定帧，默认第 0 帧。逐镜传入有内容的代表帧；淡入淡出和过渡帧不用于判断构图。检测 1920×1080 的 y 108–924 两翼色差、细节与中间区域的锐度比、居中 608 px 竖条的镜像复制。提供同镜 1080×1920 竖帧后再比对归一化画面，拒绝非等比拉伸。横竖剪辑有偏移时先各自取匹配的静帧。无同镜参考时返回 stretch 未比对提示，不能据此签发拉伸合格结论。单帧统计无法证明制作来源，纯色舞台和浅景深可能误触，须回看原生横版构图与工程证据，严禁用竖片扩边替代。

mount 核验编码与水印前的 1080×1920 无损 RGB 装裱图。先按 EXIF 转正原图，等比缩放时用 Pillow LANCZOS，将整张图贴入半开框 [x,y,r,b]，四边均保留已批主题色。程序逐像素比对整图及四角，图内署名必须随原图保留。`--attribution-on-image` 标记原照已有署名，不能代替原件考证。示例框适用于 8:5 原照。

## 小红书图文

`xhs-cards` 使用 xhs 区块，cards 按分镜排序，提供 6–12 行。下例只展开一行。每行必须引用 approved 事实表内的唯一编号，detail 直接取自表内。静帧、拆解图、食材图谱均绑定摘要。

```json
{"xhs":{"title":"城门留下了什么","topics":["古建筑","城市记忆"],
  "facts":{"approved":true,"rows":[{"fact_id":"F01","detail":"门洞两侧仍能看见石槽。"}]},
  "cards":[{"fact_id":"F01","heading":"门洞旁的石槽","path":"assets/门洞.png","sha256":"原图摘要"}]}}
```

`xhs-archival-cards` 仅景点，使用 archival 区块，按策划顺序提供 6–18 张不同照片。ledger 沿用 `assets/manifest.json` 的 assets 数组。每张图须有唯一 photo_id、category 为 historical_photo、path、sha256 与 credit。credit 必须含 redistribution_ok 为 true、time、署名 attribution 或 author 与 source，沿用图内署名。detail 与 now 取自本片核准的细节和今昔观察。

```json
{"archival":{"title":"老照片里的城门","topics":["城市记忆"],"ledger":"assets/manifest.json",
  "cards":[{"photo_id":"P01","place":"城门东侧","detail":"门洞外停着一排车。","now":"这里已是步行道。"}]}}
```

图片等比完整置入 1200×1600 画布，按 `小红书主题图文/vN-<hash>/` 或 `小红书老照片图文/vN-<hash>/` 输出序号 PNG 和 post.json。发布字段为 title、body、topics、cards。卡片含 file、png_sha256、image_box 与来源，文案过长须改稿再排。

## 微信公众号长文

景点和文物默认必出。烹饪仅加 `--include-cooking` 时生成。article.kind 使用 voiceover，只有无口播文物片可改为 stages，source 指向过审阶段解说纯文本。原稿为 UTF-8，空行分自然段，单换行保留，编导和 TTS 标记只用【】。images 至少一张，after 是从 1 开始的段后位置，省略时均匀穿插。图像和封面须为已核验 JPEG/PNG，历史照片另带 category 为 historical_photo 及 credit，需核准转载和图内或图注署名。

```json
{"article":{"approved":true,"kind":"voiceover","title":"城门的旧路",
  "source":{"path":"口播稿.md","sha256":"定稿摘要"},
  "images":[{"category":"map","path":"assets/地图.png","verified":true,"sha256":"地图摘要","caption":"城门与河道","after":1}],
  "cover":{"category":"render","path":"assets/封面.png","verified":true,"sha256":"封面摘要"}}}
```

输出 `公众号长文/vN-<hash>/article.html`、manifest.json、插图及封面副本，原子更新发布稿的 `<!-- WECHAT_ARTICLE_START -->` 至 `<!-- WECHAT_ARTICLE_END -->`。仅获准的正式片在顶层填 `"scope":"production"` 并显式加 `--draft`，禁止 fixture。凭据从同一进程环境或工作区 .env 获取 WECHAT_APP_ID 与 WECHAT_APP_SECRET，依次查片目录、父目录、上两级目录，不跨来源拼接。

仅使用 stable_token、media/uploadimg、material/add_material、draft/add 和 draft/get。文章类型 news。回读核对标题、HTML、封面素材和类型。微信回执.json 仅记录账号摘要、素材定位、草稿标识和核验状态，禁止提交或外传。相同版本再次运行复用媒体与草稿编号再回读。若 pending 存在、内容不符或服务端改写 HTML，暂停并对照后台核查，禁止盲重传。没有群发和公开发布接口。

## YouTube Studio 双语草稿包

顶层 youtube 为数组。文物和烹饪只交 main-16x9。景点要同时交 main-16x9、archival-16x9、archival-9x16，三条各自绑定已机检水印文件。横版提供同版无字原底和封面，包络见 [封面规范](reel.md)。竖版仅老照片 Short，省略 cover 并指定 `"related_video_target":"archival-16x9"`。长于 60 秒须有至少三章，按实际帧率换算整数秒，从 00:00 起，每章含末章不少于 10 秒。短片可省略 chapters。

```json
{"youtube":[{"id":"main-16x9","video":"output/城门-16x9-水印版.mp4","qc":"output/qc.json",
 "title":"旧城门 | The Old City Gate","description":"沿河找城门。Follow the river to the gate.",
 "chapters":[{"frame":0,"title":"城墙 City walls"},{"frame":600,"title":"门洞 Gate passage"},{"frame":1200,"title":"河道 River"}],
 "credits":{"collection":"馆名与藏品编号","cc_by":"作品、作者、来源、许可版本与链接、改动说明","bgm":"曲名、作者、授权与来源"},
 "contains_synthetic_media":true,"synthetic_media_reason":"城墙使用三维复原画面",
 "cover":{"path":"art/16x9.png","raw":"art/16x9-raw.png","subject":[884,50,1864,970],"titleBox":[85,150,866,930]}}]}
```

qc 是上游机检报告，最少含 `{"passed":true,"errors":[],"watermark_video":{"file":"output/城门-16x9-水印版.mp4","sha256":"机检时绑定的成片摘要"}}`。上游须在验收当时绑定实际文件摘要，旧报告缺摘要时回查同版冻结记录，禁止事后仅凭文件名补签。工具复核文件摘要、实际画幅、方向和帧率，不代替原机检的水印真实性检查。署名各项无使用时明确填写“未使用”，逐条按授权要求核对完整性。标题最多 100 字符，最终简介最多 5000 字符，中英文字种检查不代替翻译审校。

输出 `youtube-drafts.json` 的 drafts 数组和发布稿 `<!-- YOUTUBE_START -->` 至 `<!-- YOUTUBE_END -->`。description 已含时间戳与署名。两种写稿命令均与景点视频、公众号贴图共用长期存在的 `.scenic-publish.lock`，锁忙、标记重复、错位或嵌套均应停下，不删除锁文件。
