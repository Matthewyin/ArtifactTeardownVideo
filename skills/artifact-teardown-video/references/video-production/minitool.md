# 可选 Step 6.5　小红书一类一合集工具（三馆制）

此分支需要另备小工具工程及依赖。先将 `XHS_MINITOOLS_ROOT` 设为该工程根目录，确认其中有 `shared/register-exhibit.mjs` 与 `shared/audit-zip.mjs`。未配置时停止该分支，视频与本地分发仍可独立运行。

仅供 `scenic-history-video`、`artifact-teardown-video`、`cooking-process-video` 三个 Skill 按需引用。默认关闭，不拖慢视频主流程，也不改动既有跨 Provider 盲审、预算台账与视频发布门禁。

## 触发与边界

- **新片立项**：Step 1.5 选向时仅记 1 项可选标记（`minitool: true/false`），不新增审看节点；正式制作在 **Step 5 成片终审 `PASS` 且 Step 6 封面文案定稿后** 进入 Step 6.5。
- **旧片单补**：已完成或已冻结的视频项目可直接单补小工具，复用既有考据、素材与封面，不重跑视频主流程。
- **协同 Skill 边界**：离线容器规则与 ZIP 验收协同读取 使用者自备的 `minitool-h5-builder` 指南，上传、手机预览与送审协同读取 使用者自备的 `redapp-cli` 指南；本分册不复制上述 Skill 的细则，也不改变其强提醒与扫码门禁。
- **工程解耦**：所有小工具源码、共享依赖与打包产物统一归口至 `$XHS_MINITOOLS_ROOT/<collection>/`（复用该目录下的 `shared/xhs-bridge.js`、`shared/audit-zip.mjs` 与 `node_modules`），**不改动原视频项目目录内的模型、脚本或成片**，仅在视频项目 `DECISIONS.md` 与 `发布稿.md` 回写关联信息。

## 三馆登记

馆名由各馆根目录的 `collection.json` 配置，沿用稳定馆目录和展品编号。每片只在对应馆新增展品。历史独立工程留作迁移依据。

| 馆别 | 正式馆名 | 目录（相对 $XHS_MINITOOLS_ROOT/） |
| --- | --- | --- |
| 文物馆 | 《器物拆解博物架》 | artifact-collection |
| 景点馆 | 《古今城迹时空图集》 | scenic-collection |
| 烹饪馆 | 《风味食材与炊具图鉴》 | cooking-collection |

各馆独立登记自己的 appId，保留历史工程，构建和上传均以整馆为单位。

1. 为本片分配唯一 slug，在 `exhibits/<slug>/` 登记配置、脚本和来源，更新 `collection.json` 展品索引及顺序，贴图、静帧、海报外移至 `assets/exhibits/<slug>/`。重复编号须核定修订对象，禁止覆盖其他展品。
2. 首屏默认展示最新展品，往期博物架切换栏仅显示轻量索引与缩略图。选中后按需懒加载该展品的本地经典 JS 分片。切换时停掉旧动画、移除事件与引用，释放几何体、材质、纹理和渲染目标的显存，忽略旧展品迟到的异步加载结果。
3. 同时回测最新和往期展品，连切检查显存释放、弱机回退与离线运行。整馆 ZIP 达到 **8.5 MiB** 发分馆预警，先评估素材压缩与分馆方案，另行核定新馆身份。**ZIP 超 10 MiB 或解压超 30 MiB 硬阻断**，禁止以单件大小代替整馆计量。

## 三类视频的资产复用与模板映射

| 来源 Skill | 复用视频资产 | 推荐互动形态与模板 | 领域专属红线与预留要点 |
| --- | --- | --- | --- |
| `artifact-teardown-video` | 远端 Blender 分件/枢轴/轨迹脚本、Step 1 考据与争议红线、Step 6 1:1 渲染图与 3:4 封面 | **`3d-teardown`（3D 互动拆解展柜 + 可选 `artifact-puzzle` 鉴真拼装）**<br>默认可选首屏虚影鉴真拼装（上方半透明青铜虚影 + 下方单行横向滑轨散落真构件与跨代干扰件，点选/拖拽归位、Web Audio 纯代码音效、跳过/重玩闭环、集齐点火解锁 3D 把玩并产出 1080×1440 的 3:4 修复鉴真证书海报），通关或跳过后无缝切换 360° 旋转缩放、分层拆解与逐件总装、机关演示、材质切换 | Step 2 建模勾选 `minitool: true` 时保留原生连续 UV 外壳、先烘焙 PBR 再施加 `SOLIDIFY` 并将内壁独立分槽；学界存疑结构一律不补画。新增展品若启用鉴真拼装，只需提供可选 `puzzle-config.json` 与纯几何 `.svg` 真件/干扰件图标（文件名 `[a-zA-Z0-9_-]+\.svg`，严禁内联 `data:image` 或音频文件），并通过 `artifact-puzzle` 别名引入底座；无 `puzzle-config.json` 时直接进入 3D 浏览态。 |
| `scenic-history-video` | Step 3 去缝古地图 + OSM 现代实测底图 + WGS84 坐标、已核验真老照片台账、可选 `--with-3d` 古建沙盘、3:4 封面 | **`scenic-timemap`（2D 古今卷帘地图 + 老照片时空漫步）**<br>古今叠图卷帘对比、地标点选老照片与建筑细节、打卡展签存相册；含 `--with-3d` 时可选古建 3D 剖视 | 仅用 Step 1 核验通过的真实老照片与授权底图；现代实景图保持人脸车牌打码；增量注册到景点馆。 |
| `cooking-process-video` | Step 1 解剖/食材事实表与食安中心温度标准、Step 2–3 原生透明拆层食材图谱/蘸料/炊具剖视 PNG 与锚点、3:4 封面 | **`cooking-atlas`（2D 互动食材图谱 + 配比/炊具剖视）**<br>点击部位看真实解剖与烹煮提示、按人数/口味配比蘸料食材、存备忘卡；炊具篇做热流/结构剖视滑杆 | 严守食安标准（中心温度/客观依据）与视觉变色/参考时长分离红线，不将地方流派或家庭偏好写成统一标准；增量注册到烹饪馆。 |

## 标准化制作与验收流水线

1. **设计规范与资产转译**
   - 首个界面实现前按项目规则在小工具目录生成 `DESIGN.md` 并过 `design.md lint` 零错误；零打包外部字体以节省包体。
   - **3D 资产（`3d-teardown`）**：在远端算力节点 Blender 执行减面（目标 ≤ 45k 三角面、单网格顶点 < 65,535 启用 uint16）、烘焙 1024×1024 外置 PBR 贴图（ORM/Normal 可压至 512×512），按逻辑分件导出无 Draco / 无 KTX2 纯几何 Y-up GLB，再分别编码为经典 JS 分片（每片解码 < 1 MiB）并产出 Y-up 坐标 `parts-config.json` 与 9:15 静帧兜底图。
   - **2D 资产（`scenic-timemap` / `cooking-atlas`）**：在本机按移动端实际显示尺寸裁切压缩进 `assets/exhibits/<slug>/`，独立图片文件不走 Base64 内联，配合 `index.html` 静态首屏。
2. **离线构建与静态审计**
   - 锁定 Three.js r152–r162（仅 3D 模板需要，保留 WebGL1 回退），构建输出 ES2017 / Chrome 61 兼容经典 IIFE 脚本 `app.js`，零 `fetch`/XHR、零内联 `<script>`、零行内 `onclick=`、零 WASM。
   - 3D 作品强制实现：按需重绘（静止/切后台停 `rAF`，回前台重置 `delta`）、`DPR ≤ 1.5` 且像素 ≤ 200 万、`webglcontextlost` 有限次恢复与静态图鉴兜底。
   - 通过 `shared/xhs-bridge.js` 接入安全区避让（`getWindowInfo`，右上角完整避让小红书宿主胶囊）、轻触振动（`vibrateShort`）、防熄屏（`setKeepScreenOn`）、保存相册（`writeTempFile` + `saveImageToPhotosAlbum`）、拉起图文发布页预填证书海报（`postNote`，无需额外隐私权限勾选）及原生分享（`share`，按官方 `9.53+` 门禁降级）；可选接入官方赞赏/关闭挽留（`rewardAuthor` / `setCloseRetentionEnabled`，`9.53.3+` 门禁）与通关排行榜（`submitScore` / `getRankList` / `getMyRank`，`9.51+` 门禁，遇 `1005/1006` 自动隐藏、`2002` 退避重试），低版本自动隐藏入口，沙盒/浏览器环境下优雅降级。
   - 若在受控 iframe 沙盒中预览含 WebGL 贴图的构建产物，宿主须仅对只读 `GET /sandbox/` 路由放行 `Origin: null` 匿名 CORS（返回 `Access-Control-Allow-Origin: *`、`Cache-Control: no-cache`、`Vary: Origin`），其余 `/api/*` 等路由维持拒绝（`403`）。
   - 打包全新 ZIP（`index.html` 在根、排除 `.DS_Store` 和 `.map`），运行 `node $XHS_MINITOOLS_ROOT/shared/audit-zip.mjs <distDir> <zipPath>` 核验 **0 错误**（硬门禁 ZIP ≤ 10 MiB / 解压 ≤ 30 MiB / 条目 ≤ 2000，性能目标优先压进 **≤ 2 MiB**）。
3. **本机竖屏实帧冒烟**
   - 使用 `$ego-browser` 在 `390×844` 手机竖屏视口下对全部核心模式截图并目视核验：主体构图完整、顶部右上胶囊区无按钮遮挡、科普浮卡不压主体、海报生成与离线降级可用；验证完毕关闭浏览器工作区。
4. **`redapp-cli` 手机预览与送审（强门禁）**
   - 严格按 使用者自备的 `redapp-cli` 指南 执行：先查 `redapp config --source thirdAgent --agent` → 代码静态追踪权限与能力（只申请实际用到的权限，如仅存海报只勾 `photos`，绝不多勾）→ 发出**付费强提醒**与能力提醒 → 上传 ZIP（及送审所需 1:1 图标、3:4 封面）→ 生成手机预览二维码供用户用小红书 App 扫码实测。
   - **仅在用户明确回复预览通过并授权送审后**，才执行 `redapp submit --confirm`，并立即运行 `redapp status` 回读真实审核状态（绝不把 `submitted` 报为已发布）。

## 回写与 Step 7 联动

- 预览或送审完成后，在对应视频项目的 `DECISIONS.md` 记下馆目录和展品 slug、ZIP 摘要、`appId`、版本号、权限清单、计费方式与当前状态（不存 token、二维码链接或凭据）。
- 如需随小红书视频笔记挂件引流，在 `发布稿.md` 的小红书正文区（位于公众号贴图标记外）按需加 1 句自然引导语；待小工具审核通过后，在小红书笔记草稿或发布页直接挂载关联。
