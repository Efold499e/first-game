# First Game — 功能试验与新框架

2026-11-17：当前转为先验证功能、再决定玩法的试验阶段。第一项是人物基础移动，参考《最终幻想：共鸣》的空间表现，保留自己的柔和厚涂、低饱和日系画风。原先剧情游戏设定和旧 demo 不再约束新工程。

新样板：[workbench/](workbench/README.md)，双击 [launch-workbench.cmd](launch-workbench.cmd) 正常进入，或 [launch-interaction-samples.cmd](launch-interaction-samples.cmd) 检查座椅、自行车、电梯交互。当前为几何体与固定骨长诊断人物，已有交互动作，正式厚涂美术未制作。当前功能与证据见 [功能小样验收-v4](docs/workbench/功能小样验收-v4.md)，布局见 v2，素材约束见 v3。

实机参考见 [方向与实机参考](docs/workbench/方向与实机参考.md)。`game/` 是旧 demo。新对话先读 [当前交接](HANDOFF.md) 和 [项目意图与验收](docs/workbench/项目意图与验收.md)。

以下是旧剧情项目的历史说明。

> **新对话入口：先读 [HANDOFF.md](HANDOFF.md)**（项目交接文档，含现状快照、工作方式约定、开工清单）。

试水作。视觉小说风立绘 + 像素地图探索（C 模式）。
暂无战斗玩法，剧情与玩法完全解耦：剧情数据存纯文本，Godot 只负责读取和演出。

## 目录分工

| 路径 | 用途 |
|---|---|
| `docs/` | 一切文字设定，**唯一事实来源** |
| `docs/world/` | 世界观设定 |
| `docs/characters/` | 人物设定（一人一个文件） |
| `docs/story/` | 剧情大纲、章节、分支结构 |
| `docs/dialogue/` | 对话文本 |
| `docs/decisions.md` | **决策记录**：每次讨论定下的事，带日期，项目的"长期记忆" |
| `assets/prompts/` | AI 生成提示词，含全局风格锚点（STYLE.md） |
| `assets/characters/` | 立绘、表情差分 |
| `assets/backgrounds/` | 剧情背景图 |
| `assets/ui/` | Logo、图标 |
| `assets/audio/` | BGM / 音效 |
| `game/` | Godot 项目（剧情定稿后创建） |

## 工作流程

1. 对话讨论 → 结论写入 `docs/` 对应文件 + `docs/decisions.md`
2. 依据设定编写生成提示词 → 存入 `assets/prompts/`
3. 用提示词生成资产 → 作者浏览器下载目录（D:\Users\Administrator\Downloads）→ Codex 直接入库、审查、规范重命名（提示词务必同时记录，保证可复现和一致性）
4. 剧情定稿后再搭 Godot 工程接入


