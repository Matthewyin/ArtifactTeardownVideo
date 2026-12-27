# 2.1 工程字段和返修

字段用 UTF-8 JSON。可在空目录运行 [四个示例生成器](../examples/prepare.py) 查看完整最小数据。原工作区初始化会保留已存在的文件，不用新样件替换旧项目。

## 立项与冻结

`teardown.json` 的 `slug` 对应目录，`subject` 取 `artifact/product`。`stage` 选 `diagonal` 对角参照、`orbit` 环绕特写、`section` 分层剖切或 `groups` 多总成。`brand.font` 为本片中文字体，默认 NotoSansSC-Bold。新双幅必填 `brand.watermark`，旧单幅保留选填，`brush`、`watermark_size` 控制字形和字号，`hide` 用若干 `[起帧,止帧)` 避开冲突。若需逐段审批设 `review_chunks=true`。配色一律取自公共设计参数，先改获批计划再同步设计文件。

`assets/manifest.json` 的 `assets` 数组逐项填写 `path、sha256、credit.source、license_checked、privacy_checked`。原件保留在本机，节点只收授权副本。图片去元数据，使用 PNG/JPEG/WebP。导入文件不得含脚本、绝对路径或外链。仅允许独立静态 OBJ、自含无扩展 GLB、二进制 FBX 7100–7700、未压缩的 Blender 5.2 独立网格库。导入前解析引用，外链、脚本或未支持的块须先在可信环境移除，重新登记。只从 Blend 加载指定网格。纹饰图同时绑到具体位置的摘要。脚本从工程读取数据，只有 `custom` 填入完整 SHA-256 且命令显式传 `--trust 同一摘要` 时才调用 `custom.py` 的 `frame(scene,objects,f)`。此函数是受信任程序，需能逐帧独立求值；禁止直接运行陌生工程或其内嵌代码。

### 双机位冻结与交接

`teardown.json` 的 `aspect` 缺省沿用在制 9:16，新建默认 dual。主设计文件保持竖版，`plan` 从公共模板派生同配色横版，将两套值固化到 `render-manifest.json.views`。镜头可用 `wide_azimuth` 指定横机位角度，用 `wide_frame` 指定本镜有内容的代表帧，构件用 `wide_silhouette` 登记横机位对照轮廓。双幅动效每轨在 `wide` 内另给同类型的原生坐标，如 `"at":[540,800],"wide":{"at":[1300,520]}`。路径、轮廓和逐帧 anchors 也须分机位，按同一全局时间采样。

`brand.hide_9x16`、`brand.hide_16x9` 分别覆盖通用 hide，例 `[[0,10],[95,107]]`。全程隐藏即阻断。预演清单为 `render/preview.json` 和 `render/preview-16x9.json`，范围分别为 `visual-stage` 和 `visual-stage-16x9`。单段审批横版同加 `-16x9`。同一轮盲审和用户确认覆盖两路材料，整版送审快照只在两路均通过后写入。旧片引擎摘要变更照常核对后 `plan --revise`，不改画幅，不复用过期审批。

## 构件与贴图

`components.json` 用 `unit` 指定 m、cm 或 mm，`parts` 依次列出父件和子件。Blender 内部用米。局部坐标为 X 向右、Z 向上、正面朝 −Y。`position` 是相对父件的中心坐标，底面落地时中心 Z 取实高一半。每件至少提供下列信息。

| 字段 | 约定 |
|---|---|
| `id / object / parent` | 稳定编号、对象名、父件 ID，根件用 null |
| `role / confidence / source` | physical 或 display，证实、推定、示意，具体图版或测量依据。关联争议件时加“复原推测” |
| `position / size / contact / order` | 三轴中心与尺寸、接触面说明、装配顺序。先装的父件先登记 |
| `axis / joint / limits` | 单位轴、局部真实关节、行程或角度上下限。可分别指定 travel_limits 与 angle_limits，角度用度 |
| `gap / tolerance / contact_with` | 允许间隙、复位容差、可选的已登记接触对象 ID。接触时按求值网格顶点到对方表面的最近距离核对首尾 |
| `display_pivot / group_offset / layer_offset` | 展示中心与多总成横向、分层纵向偏移，均用工程单位 |
| `shots / monolith` | 可出证镜号数组。单体设 true，禁止拆出、爆炸和虚构物理子件 |

参数形状 `shape` 支持 box、sphere、cone、cylinder、ring、cong、gear。齿轮使用 `teeth` 和相位 `phase`（弧度），孔径比例 `bore`。也可用 `file` 指定 GLB、OBJ、FBX 或 Blend，`mesh` 选择网格或对象名，`yaw` 为绕 Z 度数。文件按给定 XYZ 尺寸归一，尺寸比例错误会造成形变。`weld` 为焊接距离（米），`cut` 写成 `[切面上一点,法向量]`，`wall` 为薄壁厚度。沿同一切面提供反向法线可得到另一半。`silhouette` 是与画布匹配的黑底白色投影参考，`reference_frame` 指定帧，`min_iou` 默认 0.9。剖切、封口和拓扑均需目检。

`material` 可用 jade、bronze、ceramic、gold、silver、iron、lacquer、wood、fabric、metal、plastic、rubber、glass、pcb、brass。`age` 为新旧混合量，`wear` 为磨损凹凸强度，均在 0–1。`texture` 覆盖基色，需要已核 UV。方体 `motifs` 每项写 `id、image、sha256、face、uv、size`。面号从正面按绕 Z 正向排 1–4，UV 从左下量，尺寸为宽高。曲面应使用授权 UV 展开或经审阅的定制网格。

## 物理主轴与检查点

`timeline.json` 的 `mode` 为 continuous 或用户核准的 multi。`shots` 按左闭右开排列，每镜 `id、start、end、actions`，可配 `elevation、azimuth、age、label` 或多个 `labels`。结构短签按主视图编号像素投影避让。`captions` 只放主字幕，每条 `start、end、text`，至少 27 帧，最多 16 字。`keyframes` 可指定含首尾的 8–12 个预检帧。默认等距，须人工核对全要素覆盖。每镜端点和动作曲线节点各取前后两帧，另用 risk 数组追加风险帧。窗口之间在风险片画面标记跳接，清单给出原帧号与对应区间。

动作至少给 `type、target`。`basis` 取示意、实证、烘焙。`amount` 乘以 `curve` 插值系数，控制点是 `[归一时间,系数]`，缺省从零展开、停留、复位。跨镜延续时两侧明确给出相接端点。连续模式检查相机、灯光、关节位置与旋转接缝。运动轴及展开先后由考据人员确认，用求值后三角面和内外射线核对物理及展示姿态，默认再查半帧。substeps 为 2–64，按最窄间隙与速度加密，有限采样不保证连续碰撞检测。共面和精密公差需用实测资料复核。

- explode、extract、slide 沿局部轴平移，assemble 默认由偏移平滑回零。rotate、hinge 绕关节旋转。restore 用系数收回前面叠加的变换，末端系数设 1。
- focus 用展示枢轴弧线切换，side 可选 auto、−1、1。orbit 转动相机。section 切去前部并封面，xray 调透射可见度，highlight 提示细部。剖视舞台结合 layer_offset，多总成用 group_offset。
- gear 指定 driver 和 driver_teeth，与驱动轮同步曲线，按齿数比反向。两轮登记相同模数 module、压力角 pressure，各自登记齿数和侧隙 backlash，从动轮 contact_with 指向主动轮，传动镜设 mesh_contact=true。中心距为模数乘齿数和的一半。mini_curve 以时间和左右系数控制微缩圆滑换边。ignite 同步火焰和灯芯照明。screw 指定 pitch，wheel 指定 radius。linkage 按 crank 和 rod 求滑块行程，gait 按 lift 提示周期抬落。beam、smoke、fluid 使用 path 点列移动展示件。这些解析示意不能代替实验数据、闭环求解或流体模拟。
- baked 用 settings 指定 solver 为 particle-v1、三轴初始位移 position、速度 velocity、加速度 acceleration 与每秒阻力 drag。按工程单位和秒，以 1/30 秒半隐式欧拉积分，子帧线性插值。每帧保存位置、速度、前态摘要和源摘要。重跑 plan 校验链并定向恢复，缺实际设置的自报坐标不能使用。真实流体边界与复杂机构另行定制。

## 声音与字幕

`audio` 可选 silent、music、voice、mix。`subtitles` 可选 none、external、switch、burn。干净版保留结构短签。烧录仅在派生版，切换版回读 mov_text 对照 SRT。纯旁白额外测量停顿底噪，完全静音不加空音轨。低于响度检查所需时长的技术演示应单独测试声音链，不得放松 LRA。

`tts/tts_script.json` 的 `source_script` 推荐 `research/口播.md`，`source_sha256` 绑定原件。正文放在“## 口播正文”和“## 编导自检附录”之间。`voice_ref` 用已授权的服务音色名 `voice`，或本片 `reference` 相对路径、`sha256`、`transcript_sha256` 绑定同名逐字稿。可用 `remote_rel_path` 复用已核音色库单一文件。每条 `segments` 含 `id`（如 seg_01）、`paragraph、tone、display_text`，可配 `subtitle_lines、tts_text、atempo、pause_after`。`readings` 登记读音。全片检查 ASR 差异、强制对齐和动作长度，失败保留原母带。命令使用现有节点 TTS/ASR 服务，异常重试一次。提交前保留旧指针、分句与整套母带。进程中断后再运行入口会先按 tts/transaction.json 恢复。目标被第三方改写时停止，人工核对。无效缓存索引只重合成对应句。

`music` 写 `file、sha256、content_id=false、license_checked=true、url、gain`，可配起止帧 start/end、偏移帧 offset、淡变秒数 fade。先查共享库与总台账、Pixabay 原页并取得选曲批准。当前工程 `bgm/` 下建同名单曲链接，分账同一行登记相对路径和 SHA-256。节点只收该授权曲目实体与片内分账。
