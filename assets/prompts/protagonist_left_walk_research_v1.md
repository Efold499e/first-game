# 左向行走研究 v1

2026-11-16；使用内置 imagegen，一次生成。输入图依次为 `assets/drafts/lab/protagonist-side-walk-v4-edited.png`（Q 版和侧向风格参考）与 `assets/characters/protagonist/sheet/protagonist_sheet_v1.png`（身份和服装参考）。原始输出：`assets/drafts/lab/protagonist-left-walk-research-v1.png`。

实际提示词：

> Create a single animation pose sheet for the same chibi game protagonist shown in reference 1, with reference 2 as identity and clothing guide. Soft painterly Japanese anime, muted everyday palette, 2–3 heads tall, white tilted beret, dark brown short half ponytail, hair clip on her left, white short sleeved shirt, white knee length skirt, white socks and simple sneakers. Full body, strict left facing side view. Six separate evenly spaced full-body poses in a single horizontal row on solid pure bright green background, no text or borders. These are six consecutive distinct phases of one natural WALK-IN-PLACE cycle: 1 left foot forward contact right foot back; 2 left foot bears weight, right foot lifts behind; 3 right foot passes left leg moving forward; 4 right foot forward contact left foot back; 5 right foot bears weight, left foot lifts behind; 6 left foot passes right leg moving forward. Make each support/swing leg readable and alternate arms opposite legs, relaxed natural short step; subtle changes in head height and hair/skirt, no high knees or large exaggerated gestures. Same character size, face, clothes, clean boundaries, camera angle and head direction in each panel. Keep feet and arms anatomically distinct, no duplicated limbs, no change of outfit. The first and fourth poses must be recognizably opposite steps, not duplicate drawings. The last pose leads naturally back to first.

## 结果

生成了六格，但第 1、4 格接触姿势相似，第 2、5 格也相似，手臂缺少清楚的交替；第 6 格与首格衔接也需进一步验证。没有可靠完成指定的左右腿交换，不作为合格循环或游戏素材。

独立预览 `output/video/left-walk-research-comparison.gif` 将旧四帧与新六帧各按每帧 125 毫秒循环显示。脚底按每帧包围盒对齐、画面缩放以便比较；这会掩盖真实身体上下运动，不能评估游戏中脚滑、实际走速或每只脚的着地情况，也不是游戏引擎录制。生成脚本 `tools/preview_walk_research.py` 仅用于候选预览，未修改原图或游戏资源。

下一步应改变制作方法：先以动作参考视频或可信的骨架/真人步态确定两只腿的前后与遮挡，再逐关键姿修正；不能继续仅靠增加格数和更长的整张图提示词碰运气。尚未获得可用的图生视频结果或主角 3D 模型。
