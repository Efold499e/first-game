# 九帧左向行走：Godot 独立样片测试

这是**尚未通过美术验收的局部样片**，仅有左向行走。没有用复制帧伪造待机、跑步或其他方向；松开左方向后先完成当前格，随后冻结最后一张行走帧，这不代表待机动作。

本次是自动输入和图形采集，**不等于人工试玩或作者验收**。生成的视频尚需在正常速和慢速连续观看；仅有静帧与编码成功不能证明循环、脚滑或人物外观合格。当前 computer-use 窗口捕获曾超时，因此没有把程序采集冒充为代理完成的连续视觉观看。

## 采集假设

- 原始九帧：`../walk9-board-test-v2-frames/`，直接运行时读取透明 PNG，无需 Godot 导入。每帧 1/9 秒，一个循环 1 秒。
- 九帧可见轮廓高度的中位数为 377 像素，统一缩放 `133 / 377 ≈ 0.352785`，得到人物可见高度约 132.65–134.41 场景单位。画布统一；没有逐帧归一化尺寸。
- 统一锚点为原画布像素 `(209, 399)`：水平中心和九帧最低可见像素的中位数。**这只是暂定公共原点，并非逐帧真实支撑脚。**
- 独立测试场景以 80 场景单位为一格，每格 0.52 秒，即约 153.846 场景单位/秒，参考现有实验室样板；这里使用独立实现的格步测试控制器，未声称验证了生产场景的控制器、碰撞或实际默认速度。
- 窗口采用游戏设计视口缩到 `640×360` 的方式显示；角色约 133 场景单位对应截图约 44 像素高。测试窗口定位屏幕 1 左上角。
- 尚未标注每帧哪只鞋实际支撑及其接触坐标。CSV 的 `visible_alpha_bottom_world_y` 仅是透明轮廓最低位置，不是脚接触位置；不能据此断言无脚滑。

## 本次自动录制

固定 60 FPS 采集 420 帧：第 20 帧按左，第 320 帧松开，其后完成当前格并冻结。日志中行走状态持续 310 个采样，包含 5 次循环接缝，九帧均出现；最终完成第 10 个格步并停稳。

- `left-normal.mp4`：60 FPS，7 秒。
- `left-slow.mp4`：原采样以 15 FPS 播放，1/4 速度，28 秒；没有生成插帧。
- `telemetry.csv`：每个采样的播放帧、相位、格坐标、目标格和位置。`support_contact` 明确标为 `unannotated`。
- `capture_source.json`、`capture_report.json`：清单及源帧哈希、采样参数、编码版本、编码结果帧数和哈希。
- `example-game-size.png`：游戏大小的单个采样，仅供静态尺寸参考。

## 复现

在项目根目录运行，输出位置必须是新目录，避免覆盖证据：

```powershell
& 'D:\Tools\Godot\godot_console.exe' --path game --windowed --resolution 640x360 --position 0,0 --fixed-fps 60 res://tests/partial_walk_3d.tscn -- output=res://../tmp/partial-walk-new capture
python tools/encode_godot_locomotion.py --capture tmp/partial-walk-new --manifest output/protagonist-3d/walk9-board-test-v2-frames/split_report.json --directions left --output output/protagonist-3d/partial-walk-new-video
```

去掉 `capture` 与 `output=...` 可交互预览：按住左方向键行走，松开后完成当前格并冻结。其他方向、Shift 跑步与待机没有素材，均未实现。截图序列在 Git 忽略的 `tmp/walk9-partial-godot-v2/left/` 中保留。

## 局部鞋点与速度试验

可在命令末尾增加 `speed=100 cycle=0.6`，分别设置场景单位/秒和单个循环秒数；省略时沿用原始测试设置。以上是局部测试工具的参数，不更改正式游戏。

对原始九帧的 0–4 帧，在第 390 行手动选取可见支撑鞋前端的 alpha 轮廓作为**近似鞋点**；截图 `../walk9-foot-detail.png` 可供复核。脚的对应关系由画面推测，不能当成全周期真实接触的自动检测。以 60 FPS 采集坐标与同一像素点计算近似世界位置，结果见 `../walk9-partial-support-comparison.json`：原始 153.85 单位/秒、1 秒一圈时该区间约漂移 53.19 单位；速度 100、1 秒一圈约 26.52；速度 100、0.6 秒一圈约 8.28；速度 100、0.4 秒一圈约 13.28。这里的范围包含逐帧停留和切图跳动；区间并非精确的完整接触段，且画面还未做连续视觉或人体试玩验收。0.6 秒是实验值，不是新的游戏默认。

复算命令：

```powershell
python tools/audit_walk9_partial_support.py --frames output/protagonist-3d/walk9-board-test-v2-frames --capture tmp/walk9-partial-godot-v2 tmp/walk9-speed100-cycle1 tmp/walk9-speed100-cycle06 tmp/walk9-speed100-cycle04 --output output/protagonist-3d/walk9-partial-support-comparison.json
```
