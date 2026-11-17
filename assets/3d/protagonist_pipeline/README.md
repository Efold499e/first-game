# 主角三渲二模型试验记录（2026-11-17）

## 输入与来源

- 身份和服装以 `assets/characters/protagonist/sheet/protagonist_sheet_v1.png`、`assets/prompts/protagonist_anchor.md` 为准；风格以 `assets/prompts/STYLE.md` 为准。
- 备选基础模型 `Sendagaya_Shibu_source.vrm` 下载于 https://github.com/madjin/vrm-samples/blob/master/vroid/beta/Sendagaya_Shibu.vrm ；官方样本许可说明 https://vroid.pixiv.help/hc/en-us/articles/360012381793 。读取模型内 VRM 元数据：title `Sendagaya Shibu`，licenseName `CC0`，commercialUssageName `Allow`；其外部许可与来源仍应保留记录。原始 VRM 与导入 `.blend` 独立保存。
- Blender 5.1.2，本地后台 Python 生成。未使用收费服务。

## 制作与版本

- `build_model.py` / `protagonist_model_draft.blend` / `draft_[S,E,N,W].png`：程序几何早期试验，拼接感明显，未通过美术检查。
- `vroid_source_import.blend` 和 `vroid_raw_*.png`：原始基础模型，仅作来源留档；不代表主角。
- `adapt_vroid.py`：从来源导入副本制作当前候选，修改骨架 rest 位置与网格以缩短身体、放大头部，保留原有蒙皮，增加帽子、半马尾、发夹，修改材质颜色并延长裙摆。正面朝 +Y，地面为 Z=0，人物含帽高约 1.18 Blender 单位。
- `protagonist_vroid_candidate_v1...v6.blend` 与 `vroid_candidate_v1...v6_[S,E,N,W].png` 保存阶段结果（v1 以前的试错有部分被覆盖）；`adapt_vroid_v3.py`、`adapt_vroid_v4.py`、`adapt_vroid_v5.py` 保留部分版本脚本，当前脚本对应 v6。生成并非作者验收。
- v6：修正发夹缺少骨架修改器；裙褶线由髋部刚性绑定改为取邻近裙面顶点权重。来源模型发夹和颈部蝴蝶结已在副本移除；原文件未改。

## 检查与限制

- `audit_v6_binding.py` 重开 v6，对各网格检查骨架修改器及顶点权重，并渲染抬臂/屈腿/转头组合测试四向图 `v6_binding_pose_[S,E,N,W].png`；数据在 `v6_bind_audit.json`。所有检查网格具有目标骨架修改器，没有完全未加权顶点。此检查不能证明复杂动画不会穿模、脚滑或部件漂移。
- v3 的动作抽样曾看到裙褶线脱离裙面；v6 改权重后须用完整走跑循环复核。半马尾形状仍偏块状；帽子是简单白帽而非精修布料，白衬衫领口和袖口、白运动鞋的可辨细节不足；整体仍带显著 3D/VRoid 风格，未经二维精修及作者美术验收。
- 源模型纹理和色彩通过 Blender 材质节点修改；部分 VRM 专用材质由标准 glTF 导入替代，不能假定与原 VRM 引擎一致。各版本可能含 Blender 的 `.blend1` 自动备份，保留作实验记录。
- 渲染图是内部模型测试，尚未证明最终输出可达到柔和厚涂风格。关联动作、渲染、Godot 与视觉精修检查应在各自报告中记录。

- 原始 VRM SHA-256: B7BCAD5E5890ABC4D7C65F9AFC31DA2445DB03197D44F1EC10447F9DB5ABEAFF。

- v7 增加裙摆权重修正：每个裙面顶点取 70% 髋骨权重、30% 原本骨骼权重，裙褶线重新继承邻近裙面权重，用于减轻行跑时裙摆抬高。v7_bind_audit.json 和 v7_binding_pose_[S,E,N,W].png 为绑定与单姿势检查，动态穿模仍待复核。

- v8 保留 v7 的髋部混合权重，并在裙摆中下部逐渐增加前后余量，试图在少掀裙时容纳腿部；其静态四向图为 vroid_candidate_v8_[S,E,N,W].png。v7 走跑抽样中前侧大腿穿出裙缘，v8 必须用实际动作完整复核。

- v8 重新打开检查：31 个网格均有目标骨架修改器及非零权重（v8_bind_audit.json），17 张导入纹理均为 packed 内嵌（audit_v8_textures.py）。侧向两版 12 帧对照见 output/protagonist-3d/v8_big_vs_gentle_cycle.png：相较 v7 的明显穿出改善，但其他方向与完整游戏内显示、持续画风检查仍未完成。

## v9–v10：裙面动作驱动修形

- v8 的新版跑姿中，正面 004/005 和 010/011 帧出现肤色大腿穿出裙面。v9 从 `protagonist_vroid_v8_run_revision.blend` 生成，在裙面及裙褶线添加左右膝前移量驱动的 Shape Key；关键对应帧的明显穿出得到改善，模型碰撞面片统计下降，但侧向跑步中段前裙局部鼓起明显。
- v10 收敛左右修形区域的重叠并提高触发阈值。正面原问题帧仍无明显大块肤色穿出，侧向鼓出较 v9 小，但仍可见裙形变化；具体过程保留 `corrective_skirt_v9.py` 和 `corrective_skirt_v10.py`、源文件及输出。此修形依赖 Blender 驱动，应导出实际变形后的渲染帧；若更换骨架或动作需重新验证。
- v9 帽檐、帽冠、发夹、三束半马尾和发圈在走跑全源帧的头骨局部坐标最大误差约 3.3e-7 Blender 单位（`audit_v9_head_accessories.py` / `v9_head_accessory_binding_audit.json`）；这些附件是刚性绑定，发梢摆动未模拟。
- v10 裙面驱动每半源帧采样记录 `v10_skirt_driver_audit.json`：走/跑循环闭合误差均为 0，数值曲线不能替代动态视觉检查。v9 四向走跑各 12 帧底稿在 `output/protagonist-3d/v9-corrective-audit`；v10 后续复查结果以其输出为准。
- 动作代理发现侧跑前摆手呈细长尖刺，正在独立副本修正手腕/手指。v10 本身仍未通过最终动画或风格验收。
