# 实验楼一层 · P0 空间与移动试验

独立于旧剧情 demo。入口：[project.godot](project.godot)；Windows 双击仓库根目录 `launch-workbench.cmd`。

WASD／方向键移动，Shift 跑，E 开关门，F5 回起点，Esc 菜单，F1 碰撞显示。初始人物在左侧公交站附近。左门入内、右转，电梯在右手靠道路一侧；右门进入楼梯间，内部不连通。

这是简单几何体和胶囊人物的诊断工程。正式厚涂角色、环境贴图和动作尚未制作；电梯首版只开门并进入同层轿厢，楼梯只到首个平台。

详细布局与分期素材清单：`../docs/workbench/实验楼一层样板-v2.md`。复用来源与 MIT 许可：`THIRD_PARTY.md`。

运行检查（PowerShell）：

```powershell
& D:\Tools\Godot\godot_console.exe --headless --path .\workbench --import
& D:\Tools\Godot\godot_console.exe --headless --path .\workbench --fixed-fps 120 --script res://tests/test_lab.gd
```

`-- --physics-hz=60` 可测试另一物理频率；`-- --prove-failure` 故意失败，用于确认运行器非零退出；`-- --capture-route` 必须在图形模式运行，保存左门右转、电梯轿厢、楼梯平台截图。测试结果在 `../output/workbench/`。截图、自动按键与真人试玩的证据分别记录。

P0 中文暂用 Windows 微软雅黑／系统 CJK 字体；可移植交付阶段再统一打包项目字体。
