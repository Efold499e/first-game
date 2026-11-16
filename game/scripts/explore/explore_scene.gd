extends Node2D
## 像素探索场景（M3 v2）：RPG Maker 式网格行走

const TILE_SIZE := 32
const MOVE_DURATION := 0.15

# 图块 ID
const T_WALL = 0
const T_FLOOR = 1
const T_DESK = 2
const T_SERVER = 3
const T_PAD = 4
const T_DOOR = 5
const T_WHITEBOARD = 6
const T_FLOOR2 = 7
const T_FLOOR3 = 8
const T_CABLE = 9
const T_CRATE = 10
const T_PARTS = 11

# 地图字符 → (图块ID, 是否可走)
# 不可走: # 墙 / D 桌 / S 服务器 / W 白板 / C 纸箱 / B 零件台
# 可走:   . 地板 / , 地板变体 / ~ 线缆地板 / P 交互垫 / R 门
const LEGEND := {
    "#": [T_WALL, false], ".": [T_FLOOR, true], "D": [T_DESK, false],
    "S": [T_SERVER, false], "P": [T_PAD, true], "R": [T_DOOR, true],
    "W": [T_WHITEBOARD, false], ",": [T_FLOOR2, true], "~": [T_FLOOR3, true],
    "C": [T_CABLE, true], "c": [T_CRATE, false], "B": [T_PARTS, false],
}

## 实验室布局 20×14：
## 上方=墙+白板区；左侧=工作桌区；右上=服务器机柜区；
## 中间=通道；下方=门口+交互垫
const MAP := [
    "####################",
    "#WW......,,....c.c.#",
    "#WW................#",
    "#....BBBB..........#",
    "#....BBBB....SSSS..#",
    "#......~~....SSSS..#",
    "#......~~..........#",
    "#.DD...............#",
    "#.DD.......C~~C....#",
    "#..........~~~~....#",
    "#...c.c....C~~C.P..#",
    "#..................#",
    "#........R.........#",
    "####################",
]

# 交互点：格子坐标 → 剧本标签
var triggers := {
    Vector2i(16, 10): {"label": "trigger_lab_desc", "played": false},
    Vector2i(10, 12): {"label": "trigger_door", "played": false},
    Vector2i(5, 3): {"label": "trigger_parts_bench", "played": false},
    Vector2i(14, 4): {"label": "trigger_server_rack", "played": false},
}

var player: AnimatedSprite2D
var player_grid: Vector2i = Vector2i(10, 11)
var is_moving: bool = false
var facing: String = "down"

@onready var tilemap: TileMapLayer = $TileMapLayer
@onready var interact_hint: Label = $UI/InteractHint

func _ready() -> void:
    _build_map()
    _spawn_player()
    interact_hint.visible = false

func _build_map() -> void:
    for y in range(MAP.size()):
        var row: String = MAP[y]
        for x in range(row.length()):
            var ch := row[x]
            var info: Array = LEGEND.get(ch, [T_FLOOR, true])
            tilemap.set_cell(Vector2i(x, y), 0, Vector2i(info[0], 0))

func _spawn_player() -> void:
    player = AnimatedSprite2D.new()
    var tex: Texture2D = load("res://assets/backgrounds/player_sprite.png")
    var frames := SpriteFrames.new()
    # 图集帧布局: down0 down1 down2 | left0 left1 | right0 right1 | up0
    var frame_cols := {"down": [0, 1, 2], "left": [3, 4], "right": [5, 6], "up": [7]}
    for dir in frame_cols:
        var anim_idle: String = "idle_" + dir
        frames.add_animation(anim_idle)
        frames.set_animation_speed(anim_idle, 2.0)
        frames.add_frame(anim_idle, _frame(tex, frame_cols[dir][0]))
        var anim_walk: String = "walk_" + dir
        frames.add_animation(anim_walk)
        frames.set_animation_speed(anim_walk, 8.0)
        for col in frame_cols[dir]:
            frames.add_frame(anim_walk, _frame(tex, col))
        if frame_cols[dir].size() > 1:
            frames.add_frame(anim_walk, _frame(tex, frame_cols[dir][0]))
    player.sprite_frames = frames
    player.animation = "idle_down"
    player.play()
    player.position = _grid_to_world(player_grid)
    add_child(player)

    var cam := Camera2D.new()
    cam.zoom = Vector2(3, 3)
    player.add_child(cam)
    cam.make_current()

func _frame(tex: Texture2D, col: int) -> AtlasTexture:
    var at := AtlasTexture.new()
    at.atlas = tex
    at.region = Rect2(col * 24, 0, 24, 32)
    return at

func _grid_to_world(g: Vector2i) -> Vector2:
    return Vector2(g.x * TILE_SIZE + TILE_SIZE / 2.0, g.y * TILE_SIZE + TILE_SIZE / 2.0)

func _is_walkable(g: Vector2i) -> bool:
    if g.y < 0 or g.y >= MAP.size():
        return false
    var row: String = MAP[g.y]
    if g.x < 0 or g.x >= row.length():
        return false
    var info: Array = LEGEND.get(row[g.x], [T_FLOOR, true])
    return info[1]

func _unhandled_input(event: InputEvent) -> void:
    if is_moving:
        return
    if event.is_action_pressed("ui_accept") or (event is InputEventKey and event.pressed and event.physical_keycode == KEY_Z):
        _try_interact()
        return
    var dir := Vector2i.ZERO
    var face := ""
    if event.is_action_pressed("ui_down"):
        dir = Vector2i(0, 1); face = "down"
    elif event.is_action_pressed("ui_up"):
        dir = Vector2i(0, -1); face = "up"
    elif event.is_action_pressed("ui_left"):
        dir = Vector2i(-1, 0); face = "left"
    elif event.is_action_pressed("ui_right"):
        dir = Vector2i(1, 0); face = "right"
    if dir != Vector2i.ZERO:
        facing = face
        var target := player_grid + dir
        if _is_walkable(target):
            _move_to(target)
        else:
            player.animation = "idle_" + facing
            player.play()

func _move_to(target: Vector2i) -> void:
    is_moving = true
    player.animation = "walk_" + facing
    player.play()
    var tw := create_tween()
    tw.tween_property(player, "position", _grid_to_world(target), MOVE_DURATION)
    tw.tween_callback(func():
        player_grid = target
        is_moving = false
        player.animation = "idle_" + facing
        player.play()
        _update_hint())

func _update_hint() -> void:
    interact_hint.visible = triggers.has(player_grid)
    if interact_hint.visible:
        interact_hint.text = "Z：调查"

func _try_interact() -> void:
    if triggers.has(player_grid):
        var t: Dictionary = triggers[player_grid]
        _start_dialogue(t["label"])

func _start_dialogue(label: String) -> void:
    GameState.came_from_explore = true
    StoryRunner.load_story("res://story/chapters/explore_triggers.txt")
    if StoryRunner.labels.has(label):
        StoryRunner.line_index = StoryRunner.labels[label] + 1
    else:
        StoryRunner.line_index = 0
    get_tree().change_scene_to_file("res://scenes/dialogue/dialogue.tscn")
