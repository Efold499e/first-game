# 动作原型与检查（未验收）

这组脚本是三渲二样机生产试验，不是最终游戏行走图。模型动作依据当前 Q 版几何体制作，不直接把 FBX 动作曲线套入骨架。

- `animate_vroid.py` 面向 VRoid 导入的 `J_Bip_*` 骨架，使用子骨骼 **头部位置**而非导入骨尾方向计算实际肢体长度；Z 向上、正面 +Y。手腕路径反解肘，脚踝路径反解膝，根骨原地，保留动作姿势。
- 调用：`blender -b 输入.blend -P tools/protagonist_3d/animate_vroid.py -- 输出.blend`。不要覆盖原模型，输出本身仍需在目标角色上重验。
- 动作时间为 24 fps。idle 周期帧 1–48、walk 1–24、run 1–18；第 49、25、19 帧分别是闭合姿势，只用于检查接缝，不重复输出到周期。walk 接触段 62%、run 接触段 58%，动作层面两腿支撑段有重叠；离散导出和游戏播放仍要重新检查。
- 本版走路步长 0.22、默认跑步步长 0.30 模型单位，理论原地支撑脚补偿速度分别为 `0.22/(24/24*0.62)` 和 `0.30/(18/24*0.58)` 模型单位/秒；换成游戏投影和像素后须实测，无法凭该计算声称无滑步。
- `audit_vroid_contact.py` 采样每半个 Blender 帧，检测名为 Body 的网格中足部权重超过 0.8 的顶点。用法：`blender -b 输出.blend -P tools/protagonist_3d/audit_vroid_contact.py -- 报告.json`。脚底诊断针对这些顶点，不包含运行时地面投影、鞋子其他网格遮挡、脚滑和视觉观感。
- `animate.py` 适用于此前的自建试验骨架；初稿几何体是拼接玩偶，已视为失败实验，仅保留验证记录。

原始 `assets/references/motion/walk_forwards_kinemiq_cc0.fbx` 在 Blender 5.1.2 中可导入，含 `Armature|Walk_forwards|BaseLayer`、1–40 帧；源骨架层级、坐标轴和主角不同，本次动作没有直接套用。以上脚本仍需逐帧画面、完整循环、动作切换及 Godot 实际移动测试，不能仅凭数值称为美术通过。

- 小跑幅试验可在输出路径之后加 `--run-stride 0.27 --run-lift 0.045`；默认值为步幅 0.30、抬脚 0.075。v8 的比较保存在 `output/protagonist-3d/v8_big_vs_gentle_cycle.png`；最终选择需游戏内动态检查。

- `finger_curl_run.py` 对现有 run Action 添加手指屈曲并可选腕部扭转。用法：`blender -b 输入.blend -P tools/protagonist_3d/finger_curl_run.py -- 输出.blend --twist 0.7 --phase-twist`。曾因腕骨中间帧已有键而导致只写首尾不生效，现已逐帧覆盖；侧向尖手改善但个别角度仍呈钩形，不能标为视觉通过。
- `audit_skirt_intersection.py` 在 Body 网格按裙面/皮肤材质及腿骨权重建 BVH，输出同拓扑相同采样下的交叠计数。由于腰部及衣内也会交叠，计数只能用于定位变化，需对照各方向画面。用法：`blender -b 动作.blend -P tools/protagonist_3d/audit_skirt_intersection.py -- 报告.json`。
