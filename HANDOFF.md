# 项目交接 · 实验楼样板资产迁移

更新于 2026-11-18。工作区 `D:/Users/Administrator/Desktop/first-game`，当前分支 `codex/feature-workbench`。功能基线 `2601927`，G01 游戏试装基线 `520fa02`。接手先看 `git status --short`。生成窗口留下的调用记录、候选原图和调试文件仍在本地，保留其当前状态。

## 接手从这里开始

作者认可 **G01 第 5 版**，同意先做实验楼可玩美术样板，并确认本轮沿用普通镜头的显示大小。共用结构源、E 向走路和 G02 骑姿底稿已完成。[结构底稿与实机验证](docs/workbench/production/角色结构底稿-v1.md)收录复现命令和可编辑源。

1. 看 [普通镜头与近景对照](output/asset-production/character-structure/review/size-comparison.png)。双击 [角色结构试装](launch-character-structure.cmd)，按 D 向右走，F7 再 E 看骑姿，F10 切镜头，Tab 看同骨架站姿。角色源站高 1.599 世界单位，约 3.81 头身。
2. 作者另开的 ImageGen 窗口从 [G02 生成窗口交接](docs/workbench/production/G02生成窗口交接.md)开始。用 G01 第 5 版、E 向相位 0 的人物和合成控制图做一次二维骑姿，照表保留接触及遮挡。该任务已有角色和车单层、遮挡层及两种曲柄极值。
3. 主控收到 G02 后，查实际 alpha、形体和独立量测的接触坐标，合成到原车并在普通镜头和近景复核。走路已试作 E 向 08–10 两版，厚涂身份可读，支撑脚和鞋底前后投影需要继续校正。下一次先验证能固定小腿、鞋和接地点的分层制作，再扩逐帧。见[三帧试作复核](output/asset-production/round-01/walk-E-frame-trial/review.md)。
4. 样片过后再按同一源扩四向站走跑、骑乘、坐下起身、按钮动作和环境美术。跑步单独做，沿用双脚不同时离地的要求。骑车先确认人物与车共同绑定或共渲染，再扩连续朝向和曲柄相位。每组留下源文件、透明帧、时序、锚点、哈希与实机复查。查看 [完整生产方案](docs/workbench/production/资产生产方案-v1.md) 和 [首轮任务卡](docs/workbench/production/首轮任务卡.md)。

## 已完成的工作和证据

- [结构清单](output/asset-production/character-structure/structure-manifest.json)记录 E 向 24 帧、固定相机、采样时间和骑姿两个相位。步态在 241 个时点量测，支撑脚最大世界漂移 0.0055 单位。骑姿接触到独立网格表面的最大点距 0.00523 单位。Godot 图形测试用实际按键达到 24 项通过，播过三圈及所有帧。当前试装使用直接切换的站走动作和静态骑姿，ImageGen 成片与作者试玩待验。

- 独立 Godot 项目 `workbench/` 是现行样板。实验楼下方横向公交道及人行道，公交站偏左，实验楼入口偏右。左门进去右转，电梯在靠道路侧的右手边。右门进楼梯。两区内部暂不连通。
- 功能基线已实现自由八方向步行和独立跑步状态、坐下起身、骑车上下车与刹车转向、按键开同层电梯及人员和车辆防夹。当前用固定骨长分节诊断人物。原验收有 77 项交互检查跨四组频率、24 项场景检查。G01 接入后重跑了 120 Hz 矩阵中的 77 项与 24 项，以及 9 项专项试装检查，全部通过，已查看自动驱动的实机截图。作者真人手感、美术动态与成品边缘仍待验收。详见 [功能小样验收](docs/workbench/功能小样验收-v4.md)。
- 好用的启动入口有 `launch-workbench.cmd`（正常场景）、`launch-interaction-samples.cmd`（交互检查）、`launch-g01-preview.cmd`（母版试装）。试装轻按 A/D 再松开看左右，F9 切诊断人物，F10 切近景，F5 回全景。走跑、前后向和交互继续显示诊断人物。启动图形测试时放屏幕 1 左上角，给右下角留空间。
- 第 5 版为 1536×1024 RGB 设计板，估算 E/W 分别约 3.79／3.85 头身。原图在 `output/asset-production/round-01/G01/raw/attempt-05.png`，工作树中的[同哈希入库副本](workbench/assets/character-preview/g01-attempt-05.png)可单独用于试装，SHA-256 为 `d3e51ee56316b7372f7b838e1bbb45973a642acd83f0435506e038a408e9b4cf`。
- 当前试装左右分别取原图区域，按各自鞋底锚点定位。浅灰底用运行时着色器临时剔除。普通相机以 1.6 世界单位无帽站高为基准，960×600 下约 32 像素。站姿截图见 [普通镜头](output/asset-production/game-preview/g01-normal-east.png) 和 [近景](output/asset-production/game-preview/g01-close-east.png)。若比例合适但画面不够清楚，先比较镜头和显示大小，再决定是否有必要修改相对尺度。
- [场景几何与相机清单](output/asset-production/reference/scene_geometry.json) 和同目录四张图是 Godot 导出的诊断参考。包含普通镜头、座椅、车、按钮的相机和世界／像素锚点。四张图片和六个源文件的哈希已核对，17 项导出检查通过。三个近景镜头有自己的投影，像素不能直接与普通镜头比较。

## 资产使用约定

- 生产目标为三维空间配二维厚涂人物，八向输入先做四向外观，沿用原人物外观而重建比例和动作。旧剧情项目在 `game/`，历史资料供需要时查询。本轮交付以新样板为准。
- 可编辑候选 `assets/3d/protagonist_pipeline/protagonist_vroid_v14_bob035.blend` 曾实查含 129 骨及 idle／walk／run，缺本轮交互动作。旧模型约 1.18 Blender 单位的记录和新场景 1.6 世界单位要通过单一等比变换标定。旧二维候选是未验收实验包。路径、风险和工具见 [本轮资产检查](docs/workbench/本轮资产检查.md)。
- G01 五次调用都已返回。作者后来取消原三次硬上限，后续按实际输出允许定向试作和返修，逐次写入 [调用记录](docs/workbench/production/首轮调用记录.md)。保留原图、实际提示词、失败原因和候选版本。同一问题反复无改善，先查结构、控制图或分层再继续。G01 的历史启动提示供查配方，本轮已完成 G01，新的生成窗口应收到专门的 G02 提示。
- 检查器返回 `needs_review` 时保留该状态。结构检查、图像测量和人工动态验收分别记录。以对应源姿势做头身、接触和帧间比较。源锚点是期望位置，生成图要独立量测实际位置。透明边缘在黑、白和场景背景分别看，循环正常播放至少三轮并复查启停、变向和接缝。
- 本机 Godot 控制台 `D:/Tools/Godot/godot_console.exe` 为 4.7.2，Blender 曾验证 `E:/Blender/blender.exe` 为 5.1.2。新版脚本运行前先导入 `workbench/`，按迁移记录中的测试命令核查预览、场景和交互。

更早的交接正文保留在 Git 历史，可用 `git show 520fa02:HANDOFF.md` 查看。长期决定见 [docs/decisions.md](docs/decisions.md)。
