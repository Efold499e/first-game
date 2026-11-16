# 实验室白天素材生成记录（2026-11-16）

参考：`STYLE.md`、`../references/lab/layout-concept-v3.png`、`../../docs/world/lab_layout_reference.md`。使用内置图像生成工具。素材原图保存在 `../drafts/lab/`，同名导入候选副本在 `../../game/assets/lab_candidates/`，不代表全部通过成品验收。

共同风格：日系动漫插画，柔和厚涂上色，有柔和的渐变阴影与体积感，完成度精细，颜色低饱和、柔和朴素，日常感，整体是朴素的视觉小说立绘风格，不要3D感、不要照片写实、不要华丽装饰。独立物件请求透明背景、完整轮廓，与 RPG Maker 式斜俯视地图相配。

## 分类与生成要求

- `printer-v1`：拓竹 X1 系列外形参考的封闭式 FDM 打印机，透明前门、打印头和打印平台、顶部耗材盒；无品牌字样。
- `server-v1`：多层横向服务器、散热孔、状态灯的深灰落地机柜。
- `desk-v1` / `desk-side-v1`：浅木纹桌面、深色金属腿的空工位桌，分别为横向和纵向版本。
- `chair-v1` / `chair-back-v1` / `chair-right-v1`：同一款深灰带轮办公椅的正、背、右侧方向；左侧可先测试水平镜像。
- `monitor-v1` / `monitor-back-v1` / `monitor-side-v1`：深色显示器及支架，正、背、侧视；`keyboard-mouse-v1` 为键鼠组合。
- `soldering-bench-v1`：带焊台、烙铁架、防静电垫及收纳的工作台；`shelf-v1`、`parts-box-v1`、`plant-v1`、`column-v1` 为收纳和场景细节。
- `wall-v1`：实验室后侧实墙参考；`glass-wall-v1`：参考实拍条纹的右侧玻璃墙段；`window-v1`：窗段；`door-wood-v1` 与 `door-glass-v1`：正门木门扇、后门玻璃门扇。两个门关闭时按地图视角不可见，开启/半掩才露出部分。
- `poster-v1`：机器人主题墙面海报。`floor-study-v1`：左木地板、右灰地坪的风格对照图，尚非已验证无缝图块。
- `dialogue-day-v1`：白天自然光视觉小说背景，尝试同时显示两个区域。生成结果中的散落机器人零件仅为画面草稿，不代表已确认设计；需根据右侧玻璃墙和门的真实关系调整。
- `protagonist-walk-sheet-v1` / `v2`：根据主角身份锚点和选中的 B 比例生成的 4 行 3 列四向行走动作稿；v2 为试图清除杂色的版本，结果仍有明显残留，不能视为可直接使用的最终动画。

## 已知制作问题

1. 多张透明图带有半透明背景光晕、边缘杂色，需进一步清理后再用于正式地图。已对角色稿进行一次生成式清理，仍未解决。
2. 地面样本和墙面未验证无缝拼接；键盘与鼠标仍在同一图中。角色表未完成可靠切帧、对齐和动画验证。
3. 不同物件的透视、比例和方向仍需放到地图里校验；侧桌、柱子和玻璃墙等不能仅凭名字认为透视准确。
4. 背景与地图尚未接入正式场景；门洞、碰撞、遮挡、交互区域、相机滚动和实际摆放仍待搭建。地面上的机器人部件暂不生成，待作者明确设计。

## 行走图新尝试（2026-11-16）

参考开源项目 sprite-sheet-creator 的分帧提示思路：每个方向明确区分左脚前、并脚、右脚前、并脚；固定位置、比例、脚底和角色设计。以 `protagonist-walk-sheet-v2.png` 为参考生成 `protagonist-walk-attempt-v3.png`（四行四列；正、左、右、背），但生成图的左右跨步依旧近似且透明背景杂色严重，不用于游戏。参考：https://github.com/blendi-remade/sprite-sheet-creator/blob/master/app/api/generate-sprite-sheet/route.ts 。后续需继续针对相反迈步姿势与透明边缘制作和逐帧验收。

再次尝试将侧面单独拆出、三帧、纯绿背景，结果 `assets/drafts/lab/protagonist-side-attempt-v2.png` 的前后脚造型依然近乎相同；尽管手臂有变化，不能当作已解决的交替迈步素材，未接入。

## 动作样板试作（2026-11-16）

`protagonist-actions-front-v1.png`：以 v2 Q 版行走图为参考，提示词要求同一人物正面六姿：站立、闭眼、低头、伸手、收手、站立，纯绿底。样板取其中五姿做朝下调查，Godot shader 去除绿色并消除绿边；不同方向暂不复用这张正面图。角色、过渡和抠边仍待验收。`protagonist-side-attempt-v3.png`：基于设定图尝试六格侧面行走，比例偏长且腿部交替不清，未使用。

`protagonist-walk-sheet-v4.png`：以既有 Q 版行走图为参考，四方向各四姿、绿底；要求正背反向脚交替。仅正背候选接入，左右侧步态仍重复。原图每个人物实际并非等宽间隔，游戏采用单帧坐标与锚点校正。

`protagonist-interaction-four-directions-v1.png`：参照 v4 行走图，要求四方向站立、俯身、伸手三姿，绿底；左右三姿接入，按脚底与既有站姿做逐帧偏移。背向伸手朝侧方，尚不合适；正面已有动作。`protagonist-walk-sheet-v4-side-edit.png` 是尝试修正 v4 侧向的生成式微调，脚步仍近似，未使用。

左向行走 `protagonist-side-walk-v4-highstep.png` 原稿抬膝过高；`protagonist-side-walk-v4-edited.png` 为对原图用 imagegen 直接调整抬腿得到的候选，已单独切帧、校准锚点并接入。背向互动 `protagonist-interaction-back-attempt-v2.png` 仍是侧伸手，未使用。

右向行走 `protagonist-right-walk-v1.png` 参考 v4 四向图与修正左向图独立生成，不镜像发夹；随后对第四帧的脚部做生成式微调得到 `protagonist-right-walk-v1-edited.png`，已独立裁帧、在游戏内校准。

`protagonist-interaction-back-v3.png`：对背向互动第二版进行生成式局部修正，将第三帧侧伸手改为向前且被身体部分遮挡，已接入；`protagonist-left-walk-six-frame-attempt.png` 多帧有重复、未接入。
