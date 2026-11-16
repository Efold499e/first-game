# 技术架构（Godot 4.x）——剧情与引擎解耦

## 核心原则（对应已定决策：剧情可解耦）

> **数据层：剧情 = 纯文本文件（存储格式，为了解耦与可写性）。**
> **表现层：完整立绘对话演出——背景 + 立绘站立对话 + 表情差分 + 对话框 + 选项 + QTE（视觉小说式呈现）。**
> "纯文本"只指存储，绝不指呈现。换引擎、加玩法、改演出，剧情文件一个字不用动。

## 一、剧情数据格式（自定义纯文本剧本格式 .story / .txt）

### 设计目标
- 人可读可写（写剧本像写分镜脚本）
- AI 可批量生成与修改（Codex 直接产出对白文件）
- 引擎无关（纯 UTF-8 文本，无编辑器依赖）

### 语法草案（v0，待实现时定稿）

```
# 注释行
@bg lab_day                    # 切背景（assets/backgrounds/ 下的键名）
@bgm campus                    # 切音乐
@sfx door_open                 # 音效
@enter senpai normal left      # 立绘入场（角色:表情:位置）
@exit senpai                   # 立绘退场
@expr senpai happy             # 切表情

前辈: 这句话是台词文本。        # 角色名: 台词
旁白: 没有名字的叙述行。        # 旁白用"旁白"角色

@choice                        # 选项块
* 帮她一起修 -> label_help
* 安静看着   -> label_watch

@flag trust_senpai += 1        # 变量/信任值操作
@if trust_senpai >= 3 -> label_good
@label label_help              # 跳转标签
@jump ch03_02                  # 跳章节文件
@qte type=warn time=2.0        # QTE 事件（演出层弹出）
```

## 二、Godot 工程结构

```
game/                          # Godot 项目根（project.godot 所在）
├── project.godot
├── scenes/
│   ├── boot.tscn              # 启动 → 标题
│   ├── title/                 # 标题画面、设置、存读档
│   ├── dialogue/              # 视觉小说主场景
│   ├── qte/                   # QTE 覆盖层（叠加在 dialogue 上）
│   ├── explore/               # C 模式像素探索（后期阶段）
│   └── ui/                    # 通用 UI 组件
├── scripts/
│   ├── core/                  # Autoload 单例（见下）
│   ├── dialogue/              # 剧本解析器、打字机、立绘管理
│   ├── qte/
│   └── explore/
├── assets/                    # 引擎内资产（从工作区 assets/ 拷入）
│   ├── characters/  backgrounds/  audio/  fonts/  ui/
└── story/                     # ★ 剧情纯文本数据（解耦核心）
    ├── chapters/              # ch01.txt, ch02.txt ...
    ├── cast.txt               # 角色注册表（名字/颜色/立绘映射）
    └── defaults.txt           # 初始变量
```

## 三、Autoload 单例

| 单例 | 职责 |
|---|---|
| `GameState` | 全局变量、信任值、旗标、章节进度 |
| `StoryRunner` | 逐行解析剧本 → 发事件（say/choice/bg/qte…）→ 演出层订阅 |
| `SaveSystem` | JSON 存档槽（GameState + 剧本位置标签） |
| `AudioManager` | BGM 交叉淡入淡出、SFX 池 |
| `Settings` | 音量、文本速度、自动播放 |

## 四、演出层节点树（dialogue.tscn）

```
DialogueScene
├── BGLayer            # 背景切换（淡入淡出）
├── PortraitLayer      # 立绘管理（进出场、表情切换、位置）
├── TextBox            # RichTextLabel + 打字机效果 + 名字标签
├── ChoicePanel        # 选项按钮组
├── QTEOverlay         # QTE 层（计时输入 → 结果写回 GameState）
└── HistoryPanel       # 对话回顾（已读缓存）
```

- 打字机：`visible_characters` + Timer/Tween
- 表情约定：`{角色}_{表情}.png`（如 `protagonist_happy.png`）——与资产命名规范一致
- 快进/自动/历史/跳过已读：VN 标配

## 五、技术选型

- **Godot 4.x 最新稳定版，GDScript**（不折腾 C#，试水作求稳）
- 分辨率：1920×1080 基准，`canvas_items` 拉伸、`expand` 适配
- 输入：鼠标 + 键盘（Space/Ctrl/Enter）+ 手柄可选
- 不引第三方 VN 插件（自研解析器 ~300 行以内，保解耦纯度）

## 六、里程碑（M0 起步，做到哪写到哪）

| 里程碑 | 内容 | 验收 |
|---|---|---|
| **M0 垂直切片** | 工程骨架 + 标题画面 + 一段样例剧本跑通"背景/立绘/台词/选项/跳转" | 能玩通 5 分钟样例 |
| M1 对话完整版 | 打字机、历史、自动、快进、存读档、变量/旗标 | 全 VN 功能齐 |
| M2 QTE 层 | QTE 覆盖层 + 结果写回变量 | 比赛样例段可演 |
| M3 探索模式 | 像素地图 + 触发点进对话（C 模式） | 实验室一张图走通 |
| M4 内容接入 | CH1 真实剧本 + 全部资产管线跑通 | 第一章可玩 |

## 待定

- [ ] Godot 安装（作者机器当前未装；官网 godotengine.org 下载 4.x 稳定版即可）
- [x] 剧本语法 v0 已实现（StoryRunner 解析器）
- [x] 存档槽=6（SaveSystem），当前 UI 用槽位 1（标题继续 + 对话内 SAVE/LOAD）



