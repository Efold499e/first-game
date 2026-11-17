# 实验楼一层 · 功能交互小样

独立于旧剧情 demo。入口：[project.godot](project.godot)；Windows 双击仓库根目录 `launch-workbench.cmd` 进入普通全景，或 `launch-interaction-samples.cmd` 进入近景小样检查。

WASD／方向键移动，Shift跑，E坐下／起身／上车／停车后下车／开门／电梯按钮。骑车W前进、S刹车、A/D转向。F6/F7/F8为座椅／自行车／电梯测试定位与近景，F5回普通起点及全景并重置车辆，Esc菜单冻结移动。初始人物在左侧公交站附近。左门入内、右转后电梯在右手靠道路一侧；右门进楼梯，内部不连通。

当前是简单几何与固定骨长分节诊断人物，已有坐下／起身、上车／踩踏／下车和伸手按钮动作。正式厚涂角色和环境贴图尚未制作；电梯仅同层开合／进出，楼梯只到首个平台。测试定位不是普通玩法传送，不能用它冒充自然路线通过。

最新功能与验收：`../docs/workbench/功能小样验收-v4.md`；布局见 v2，素材生产约束见 v3。复用来源与 MIT 许可：`THIRD_PARTY.md`。

运行检查（PowerShell）：

```powershell
& D:\Tools\Godot\godot_console.exe --headless --path .\workbench --import
& D:\Tools\Godot\godot_console.exe --headless --path .\workbench --fixed-fps 120 --script res://tests/test_lab.gd
& D:\Tools\Godot\godot_console.exe --headless --path .\workbench --fixed-fps 120 --script res://tests/test_interactions.gd
```

`-- --physics-hz=60` 测另一物理频率；`-- --prove-failure` 故意失败验证非零退出；图形模式的 `-- --capture-route --inspection-camera` 保存交互近景截图。最终内录 `../output/workbench/interactions-diagnostic.mp4`，报告与矩阵JSON在同目录。原生窗口截图曾超时，不将其记作通过；引擎内录、自动按键与真人试玩分别记录。

P0 中文暂用 Windows 微软雅黑／系统 CJK 字体；可移植交付阶段再统一打包项目字体。
