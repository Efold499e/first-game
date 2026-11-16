extends Node2D

const CELL := 80
const WIDTH := 40
const HEIGHT := 30
# Calibrated from the same shoe contact moving from front to rear during a
# two-frame support interval; see tools/audit_support_feet.py.
const STEP_TIME := 0.52
const RUN_STEP_TIME := 80.0 / 350.0
const ART := "res://assets/lab_candidates/"
const FACE := {"down": Vector2i.DOWN, "up": Vector2i.UP, "left": Vector2i.LEFT, "right": Vector2i.RIGHT}
# x, width, head-center x, foot-bottom y in the source sheet. Each frame is
# cropped independently because the generated figures are not on a uniform grid.
const WALK_V4 := {
    "down": [[157, 186, 249.5, 351], [396, 181, 486.0, 349], [621, 180, 710.5, 351], [832, 180, 921.5, 349]],
    "up": [[158, 182, 248.5, 340], [388, 180, 477.5, 339], [610, 182, 700.5, 340], [829, 181, 918.5, 339]]
}

const WALK_LEFT_V4 := [[128, 362, 319.0], [693, 337, 861.0], [1206, 365, 1402.5], [1781, 334, 1947.5]]
const WALK_RIGHT_V1 := [[135, 348, 302.5], [675, 336, 842.5], [1217, 348, 1385.0], [1761, 336, 1928.5]]
const BACK_GESTURE := [[211, 303, 364.5], [931, 304, 1086.5], [1654, 301, 1810.0]]
const SIDE_GESTURE := {
    "left": [[159, 180, 237.5, 343], [410, 184, 529.0, 343], [722, 204, 829.5, 343]],
    "right": [[149, 182, 256.5, 337], [446, 182, 519.0, 337], [742, 203, 849.5, 337]]
}

var blocked := {}
var interactions := {}
var player_grid := Vector2i(30, 5)
var facing := "left"
var moving := false
var movement_tween: Tween
var movement_direction := ""
var movement_target := Vector2i.ZERO
var step_run := 0
var current_step_time := STEP_TIME
var release_slowed := false
var animation_previous_position := Vector2.ZERO
var animation_reference_speed := 0.0
var movement_running := false
var dialogue_open := false
var player: AnimatedSprite2D
var character_motion: Node
var world: Node2D
var dialogue_panel: PanelContainer
var dialogue_label: Label
var camera: Camera2D
var overview_camera: Camera2D
var overview := false
var overview_pending := false
var closeup := false
var top_label: Label
var floor_texture: Texture2D
var alpha_material: ShaderMaterial
var main_door_open := false
var rear_door_open := false
var recording_time := 0.0
var recording_enabled := false
var recording_direction := ""
var recording_opened := false
var recording_closed := false
var recording_overview := false
var locomotion_data: Dictionary = {}
var audit_blank := false
var audit_grid := false

func _ready() -> void:
    if not InputMap.has_action("run"):
        InputMap.add_action("run")
        var shift := InputEventKey.new()
        shift.physical_keycode = KEY_SHIFT
        InputMap.action_add_event("run", shift)
    floor_texture = load(ART + "floor-study-v1.png")
    var shader := Shader.new()
    shader.code = "shader_type canvas_item; void fragment(){ vec4 c = texture(TEXTURE, UV); c.a = smoothstep(0.12, 0.38, c.a); COLOR = c; }"
    alpha_material = ShaderMaterial.new()
    alpha_material.shader = shader
    world = Node2D.new()
    world.y_sort_enabled = true
    add_child(world)
    _setup_boundaries()
    _setup_furniture()
    _spawn_player()
    _setup_overview()
    _setup_ui()
    queue_redraw()
    if OS.get_cmdline_user_args().has("lab-motion-audit") or OS.get_cmdline_user_args().has("lab-motion-audit-normal"):
        _audit_motion_frames.call_deferred()
    if OS.get_cmdline_user_args().has("lab-action-record"):
        _record_action.call_deferred()
    if OS.get_cmdline_user_args().has("lab-action-capture"):
        _capture_action.call_deferred()
    if OS.get_cmdline_user_args().has("lab-record"):
        recording_enabled = true
        player_grid = Vector2i(32, 3)
        facing = "right"
        character_motion.idle("right")
        player.position = _cell_pos(player_grid)
        camera.reset_smoothing()
        _set_closeup(true)
    if OS.get_cmdline_user_args().has("lab-capture") or OS.get_cmdline_user_args().has("lab-capture-workstations") or OS.get_cmdline_user_args().has("lab-capture-dialogue") or OS.get_cmdline_user_args().has("lab-capture-overview") or OS.get_cmdline_user_args().has("lab-capture-left") or OS.get_cmdline_user_args().has("lab-capture-door"):
        _capture_preview.call_deferred()

func _audit_motion_frames() -> void:
    var normal := OS.get_cmdline_user_args().has("lab-motion-audit-normal")
    var directory := ProjectSettings.globalize_path("res://") + ("../tmp/motion-audit-normal/" if normal else "../tmp/motion-audit/")
    DirAccess.make_dir_recursive_absolute(directory)
    player_grid = Vector2i(20, 14)
    player.position = _cell_pos(player_grid)
    camera.position_smoothing_enabled = false
    camera.reset_smoothing()
    _set_closeup(not normal)
    top_label.hide()
    character_motion.idle("down")
    character_motion._clear_motion()
    player.visible = false
    await RenderingServer.frame_post_draw
    await RenderingServer.frame_post_draw
    get_viewport().get_texture().get_image().save_png(directory + "background.png")
    player.visible = true
    for spec in [["idle_down", 0], ["idle_down", 1], ["investigate_down", 0], ["investigate_down", 1], ["investigate_down", 2], ["investigate_down", 3], ["investigate_down", 4], ["walk_down", 0], ["walk_down", 1], ["walk_down", 2], ["walk_down", 3], ["walk_up", 0], ["walk_up", 1], ["walk_up", 2], ["walk_up", 3], ["walk_left", 0], ["walk_left", 1], ["walk_left", 2], ["walk_left", 3], ["walk_right", 0], ["walk_right", 1], ["walk_right", 2], ["walk_right", 3], ["idle_left", 0], ["investigate_left", 0], ["investigate_left", 1], ["investigate_left", 2], ["investigate_left", 3], ["investigate_left", 4], ["idle_up", 0], ["investigate_up", 0], ["investigate_up", 1], ["investigate_up", 2], ["investigate_up", 3], ["investigate_up", 4], ["idle_right", 0], ["investigate_right", 0], ["investigate_right", 1], ["investigate_right", 2], ["investigate_right", 3], ["investigate_right", 4]]:
        player.play(spec[0])
        player.pause()
        player.scale = Vector2(0.27, 0.27) if String(spec[0]) == "investigate_up" else (Vector2(0.245, 0.245) if String(spec[0]) == "walk_left" else (Vector2(0.25, 0.25) if String(spec[0]) == "walk_right" else (Vector2(0.33, 0.33) if String(spec[0]) in ["idle_down", "investigate_down"] else Vector2(0.48, 0.48))))
        player.frame = spec[1]
        _align_player_frame()
        await RenderingServer.frame_post_draw
        await RenderingServer.frame_post_draw
        get_viewport().get_texture().get_image().save_png(directory + "%s-%d.png" % [spec[0], spec[1]])
    print("MOTION_AUDIT_COMPLETE ", directory)
    get_tree().quit()

func _record_action() -> void:
    player_grid = Vector2i(20, 14)
    interactions[Vector2i(20, 15)] = "动作样板：检查物件。"
    player.position = _cell_pos(player_grid)
    facing = "down"
    character_motion.idle(facing)
    camera.reset_smoothing()
    _set_closeup(true)
    await get_tree().create_timer(0.7).timeout
    var input := InputEventKey.new()
    input.physical_keycode = KEY_Z
    input.pressed = true
    _unhandled_input(input)
    await get_tree().create_timer(2.0).timeout
    if dialogue_open:
        _close_dialogue()

func _capture_action() -> void:
    player_grid = Vector2i(20, 14)
    interactions[Vector2i(20, 15)] = "动作样板：检查物件。"
    player.position = _cell_pos(player_grid)
    facing = "down"
    character_motion.idle(facing)
    camera.reset_smoothing()
    _set_closeup(true)
    var input := InputEventKey.new()
    input.physical_keycode = KEY_Z
    input.pressed = true
    _unhandled_input(input)
    await get_tree().create_timer(0.30).timeout
    await RenderingServer.frame_post_draw
    var path := ProjectSettings.globalize_path("res://") + "../tmp/lab-action-capture.png"
    print("LAB_ACTION_CAPTURE=", get_viewport().get_texture().get_image().save_png(path))
    get_tree().quit()

func _capture_preview() -> void:
    var args := OS.get_cmdline_user_args()
    var suffix := "assembly"
    if args.has("lab-capture-overview"):
        suffix = "overview"
        _toggle_overview()
    elif args.has("lab-capture-left"):
        suffix = "left"
        player_grid = Vector2i(8, 21)
        player.position = _cell_pos(player_grid)
        camera.reset_smoothing()
    elif args.has("lab-capture-door"):
        suffix = "door"
        player_grid = Vector2i(38, 4)
        player.position = _cell_pos(player_grid)
        camera.reset_smoothing()
    elif args.has("lab-capture-workstations"):
        suffix = "workstations"
        player_grid = Vector2i(28, 21)
        player.position = _cell_pos(player_grid)
        camera.reset_smoothing()
    elif args.has("lab-capture-dialogue"):
        suffix = "dialogue"
        player_grid = Vector2i(32, 2)
        player.position = _cell_pos(player_grid)
        camera.reset_smoothing()
        facing = "right"
        var input := InputEventKey.new()
        input.physical_keycode = KEY_Z
        input.pressed = true
        _unhandled_input(input)
    print("LAB_WINDOW_SCREEN=", DisplayServer.window_get_current_screen())
    print("LAB_WINDOW_POSITION=", DisplayServer.window_get_position())
    for screen in DisplayServer.get_screen_count():
        print("LAB_SCREEN ", screen, " POS=", DisplayServer.screen_get_position(screen), " SIZE=", DisplayServer.screen_get_size(screen))
    await RenderingServer.frame_post_draw
    await RenderingServer.frame_post_draw
    var path := ProjectSettings.globalize_path("res://") + "../tmp/lab-prototype-" + suffix + ".png"
    var result := get_viewport().get_texture().get_image().save_png(path)
    print("LAB_CAPTURE_RESULT=", result, " PATH=", path)
    get_tree().quit()

func _draw() -> void:
    if audit_blank:
        if audit_grid:
            draw_rect(Rect2(0, 0, WIDTH * CELL, HEIGHT * CELL), Color(0.31, 0.31, 0.31))
            for x in range(WIDTH + 1):
                draw_line(Vector2(x * CELL, 0), Vector2(x * CELL, HEIGHT * CELL), Color(0.38, 0.38, 0.38), 2.0)
            for y in range(HEIGHT + 1):
                draw_line(Vector2(0, y * CELL), Vector2(WIDTH * CELL, y * CELL), Color(0.38, 0.38, 0.38), 2.0)
        return
    if not floor_texture:
        return
    var size := floor_texture.get_size()
    var half := size.x / 2.0
    draw_texture_rect_region(floor_texture, Rect2(0, 0, WIDTH * CELL, 14 * CELL), Rect2(half, 0, half, size.y))
    draw_texture_rect_region(floor_texture, Rect2(0, 14 * CELL, WIDTH * CELL, 16 * CELL), Rect2(0, 0, half, size.y))
    # 周边围护：右侧玻璃墙按两处门洞分段，门洞仍是样板边界。
    draw_rect(Rect2(0, 0, WIDTH * CELL, 90), Color("bcb5af"))
    draw_rect(Rect2(0, 74, WIDTH * CELL, 16), Color("756e70"))
    for x in range(2, WIDTH - 1, 5):
        draw_rect(Rect2(x * CELL, 0, 5, 75), Color("aaa39f"))
    draw_rect(Rect2(0, 90, CELL, 15 * CELL - 90), Color("b8b1ab"))
    draw_rect(Rect2(CELL - 12, 90, 12, 15 * CELL - 90), Color("756e70"))
    draw_rect(Rect2(0, 16 * CELL, CELL, 11 * CELL), Color("a4c3c4"))
    draw_rect(Rect2(CELL - 12, 16 * CELL, 12, 11 * CELL), Color("727d81"))
    for y in range(16, 28, 3):
        draw_rect(Rect2(0, y * CELL, CELL, 8), Color("727d81"))
    draw_rect(Rect2(0, 27 * CELL, CELL, 3 * CELL), Color("b8b1ab"))
    draw_rect(Rect2(0, (HEIGHT - 1) * CELL, WIDTH * CELL, CELL), Color("aaa4a1"))
    draw_rect(Rect2(0, (HEIGHT - 1) * CELL, WIDTH * CELL, 12), Color("716b6c"))
    var wall_x := float((WIDTH - 1) * CELL)
    for segment in [Vector2(90, 4 * CELL), Vector2(6 * CELL, 25 * CELL), Vector2(27 * CELL, (HEIGHT - 1) * CELL)]:
        draw_rect(Rect2(wall_x, segment.x, CELL, segment.y - segment.x), Color(0.65, 0.79, 0.81, 0.72))
        draw_rect(Rect2(wall_x + 6, segment.x, 5, segment.y - segment.x), Color("798d91"))
        var y := int(ceil(segment.x / (3 * CELL))) * 3 * CELL
        while y < segment.y:
            draw_rect(Rect2(wall_x, y, CELL, 8), Color("7b858a"))
            y += 3 * CELL
    for row in [4, 25]:
        # 门框和门槛保留空洞；关闭时门扇按视角不可见。
        draw_rect(Rect2(wall_x, row * CELL, CELL, 9), Color("626e70"))
        draw_rect(Rect2(wall_x, (row + 2) * CELL - 9, CELL, 9), Color("626e70"))
        draw_line(Vector2(wall_x, (row + 2) * CELL - 5), Vector2(WIDTH * CELL, (row + 2) * CELL - 5), Color("c1b5a5"), 5)
    if main_door_open:
        _draw_door_fragment(4, Color("9d704c"))
    if rear_door_open:
        _draw_door_fragment(25, Color(0.60, 0.78, 0.81, 0.72))
    draw_line(Vector2(0, 14 * CELL), Vector2(WIDTH * CELL, 14 * CELL), Color("b99d75"), 4)
    if overview:
        for cell in blocked:
            draw_rect(Rect2(Vector2(cell * CELL), Vector2(CELL, CELL)), Color(0.85, 0.25, 0.20, 0.22))
        for x in WIDTH + 1:
            draw_line(Vector2(x * CELL, 0), Vector2(x * CELL, HEIGHT * CELL), Color(0.1, 0.1, 0.1, 0.18), 1)
        for y in HEIGHT + 1:
            draw_line(Vector2(0, y * CELL), Vector2(WIDTH * CELL, y * CELL), Color(0.1, 0.1, 0.1, 0.18), 1)


func _draw_door_fragment(row: int, color: Color) -> void:
    var x := float((WIDTH - 1) * CELL)
    var y := float(row * CELL)
    var points := PackedVector2Array([Vector2(x, y), Vector2(x - 34, y + 18), Vector2(x - 34, y + 118), Vector2(x, y + 100)])
    draw_colored_polygon(points, color)
    draw_polyline(PackedVector2Array([points[0], points[1], points[2], points[3], points[0]]), Color("526166"), 3.0)

func _setup_boundaries() -> void:
    for x in WIDTH:
        blocked[Vector2i(x, 0)] = true
        blocked[Vector2i(x, HEIGHT - 1)] = true
    for y in HEIGHT:
        blocked[Vector2i(0, y)] = true
        blocked[Vector2i(WIDTH - 1, y)] = true

func _occupy(rect: Rect2i, text := "", important := false) -> void:
    for y in range(rect.position.y, rect.end.y):
        for x in range(rect.position.x, rect.end.x):
            var c := Vector2i(x, y)
            blocked[c] = true
            if not text.is_empty():
                interactions[c] = text
    if important:
        var mark := Label.new()
        mark.text = "✦"
        mark.add_theme_font_size_override("font_size", 32)
        mark.add_theme_color_override("font_color", Color("f4d985"))
        mark.position = Vector2((rect.position.x + rect.size.x * 0.5) * CELL - 12, rect.position.y * CELL - 32)
        add_child(mark)
        var t := create_tween().set_loops()
        t.tween_property(mark, "modulate:a", 0.4, 0.8)
        t.tween_property(mark, "modulate:a", 1.0, 0.8)

func _object(filename: String, rect: Rect2i, display: Vector2, text := "", important := false, x_shift := 0.0) -> void:
    _occupy(rect, text, important)
    var texture: Texture2D = load(ART + filename + ".png")
    if not texture:
        push_warning("Missing lab asset: " + filename)
        return
    var object := Node2D.new()
    object.position = Vector2((rect.position.x + rect.size.x / 2.0) * CELL + x_shift, rect.end.y * CELL)
    world.add_child(object)
    var sprite := Sprite2D.new()
    sprite.texture = texture
    sprite.material = alpha_material
    sprite.scale = display / texture.get_size()
    sprite.position = Vector2(0, -display.y / 2.0)
    object.add_child(sprite)

func _setup_furniture() -> void:
    _object("shelf-v1", Rect2i(2, 2, 3, 2), Vector2(280, 300), "分类盒上贴满了标签……嗯，这个至少我看得懂。")
    _object("server-v1", Rect2i(33, 2, 3, 2), Vector2(230, 320), "前辈的服务器在这里。她现在在忙吗？", true)
    _object("soldering-bench-v1", Rect2i(3, 11, 6, 2), Vector2(470, 170), "焊台收拾得挺整齐。烙铁用完要记得放回架子上。")
    _object("soldering-bench-v1", Rect2i(27, 11, 6, 2), Vector2(470, 170), "看起来是硬件组的工位……我先不动这些工具。")
    _object("column-v1", Rect2i(11, 13, 2, 2), Vector2(170, 260), "柱子和工位把两边隔开了，中间还能走。")
    _object("column-v1", Rect2i(25, 13, 2, 2), Vector2(170, 260))
    _object("desk-side-v1", Rect2i(3, 17, 3, 9), Vector2(260, 680), "靠窗的工位，坐下来时背后就是窗户。")
    _object("desk-v1", Rect2i(15, 17, 11, 2), Vector2(920, 190), "显示器和键盘都在，今天好像有人来得比我早。")
    _object("desk-v1", Rect2i(15, 24, 11, 2), Vector2(920, 190), "这边也是工位。杯子旁边的笔记本……还是不要随便翻了。")
    _object("desk-v1", Rect2i(5, 25, 3, 2), Vector2(240, 130), "3D 打印机。等它打印完再取件比较好。")
    _decor("printer-v1", Vector2(6.5 * CELL, 25.8 * CELL), Vector2(125, 130), 27 * CELL + 1)
    _object("shelf-v1", Rect2i(32, 22, 3, 2), Vector2(260, 310), "一排零件盒。那个形状……是备用装甲板吗？")
    _object("shelf-v1", Rect2i(7, 2, 3, 2), Vector2(230, 270), "常用零件都放在这里。")
    _object("shelf-v1", Rect2i(12, 2, 3, 2), Vector2(230, 270), "这些盒子贴了好多标签。")
    _object("shelf-v1", Rect2i(2, 6, 3, 2), Vector2(230, 270), "工具和备件都在架子上。")
    _object("shelf-v1", Rect2i(35, 16, 3, 2), Vector2(230, 270), "这里收着工位常用的工具和备件。")
    _object("parts-box-v1", Rect2i(8, 4, 2, 1), Vector2(180, 130), "这些零件我不太认识，可能是机械组的东西。还是别乱动。")
    for x in [17, 21, 24]:
        _decor("monitor-v1", Vector2((x + 0.5) * CELL, 17.3 * CELL), Vector2(135, 100), 19 * CELL + 1)
        _decor("keyboard-mouse-v1", Vector2((x + 0.5) * CELL, 17.6 * CELL), Vector2(100, 32), 19 * CELL + 1)
        _decor("chair-back-v1", Vector2((x + 0.5) * CELL, 20.0 * CELL), Vector2(92, 120))
        blocked[Vector2i(x, 19)] = true
    for x in [17, 21, 24]:
        _decor("monitor-v1", Vector2((x + 0.5) * CELL, 24.3 * CELL), Vector2(135, 100), 26 * CELL + 1)
        _decor("keyboard-mouse-v1", Vector2((x + 0.5) * CELL, 24.6 * CELL), Vector2(100, 32), 26 * CELL + 1)
        _decor("chair-back-v1", Vector2((x + 0.5) * CELL, 27.0 * CELL), Vector2(92, 120))
        blocked[Vector2i(x, 26)] = true
    # 窗边纵向工位的椅子和设备，让工作区形成连续的使用痕迹。
    for y in [18, 20, 22]:
        _decor("chair-right-v1", Vector2(2.5 * CELL, (y + 0.8) * CELL), Vector2(95, 110))
        blocked[Vector2i(2, y)] = true
        _decor("monitor-side-v1", Vector2(4.4 * CELL, (y + 0.7) * CELL), Vector2(105, 95), 26 * CELL + 1)
    _decor("plant-v1", Vector2(11 * CELL, 4 * CELL), Vector2(95, 140))
    _decor("poster-v1", Vector2(22 * CELL, 1.4 * CELL), Vector2(170, 100))
    # 门的交互位置在右侧玻璃墙；当前没有其他房间，先给出文本反馈。
    for row in [4, 5]:
        interactions[Vector2i(WIDTH - 1, row)] = "正门。要出去的话，之后再走吧。"
    for row in [25, 26]:
        interactions[Vector2i(WIDTH - 1, row)] = "这边是玻璃小门，平时很少用。"

func _decor(filename: String, pos: Vector2, display: Vector2, sort_y := -1.0) -> void:
    var tex: Texture2D = load(ART + filename + ".png")
    var item := Node2D.new()
    item.position = Vector2(pos.x, sort_y if sort_y >= 0.0 else pos.y)
    world.add_child(item)
    var sprite := Sprite2D.new()
    sprite.texture = tex
    sprite.material = alpha_material
    sprite.scale = display / tex.get_size()
    sprite.position.y = pos.y - item.position.y - display.y / 2
    item.add_child(sprite)

func _spawn_player() -> void:
    player = AnimatedSprite2D.new()
    var sheet: Texture2D = load(ART + "protagonist-walk-sheet-v2.png")
    var frames := SpriteFrames.new()
    var rows := {"down": 0, "left": 1, "right": 2, "up": 3}
    for direction in rows:
        for action in ["idle", "walk"]:
            var anim: String = action + "_" + direction
            frames.add_animation(anim)
            frames.set_animation_speed(anim, 9.0)
            var cols := [1] if action == "idle" else [0, 1, 2, 1]
            for col in cols:
                var atlas := AtlasTexture.new()
                atlas.atlas = sheet
                atlas.region = Rect2(col * 362, rows[direction] * 362, 362, 362)
                frames.add_frame(anim, atlas)
    # Use the new sheet only where opposite-foot poses are visibly distinct.
    var walk_sheet: Texture2D = load(ART + "protagonist-walk-sheet-v4.png")
    for dir in ["down", "up"]:
        var name: String = "walk_" + str(dir)
        frames.remove_animation(name)
        frames.add_animation(name)
        frames.set_animation_speed(name, 9.0)
        var row := 0 if dir == "down" else 3
        for item in WALK_V4[dir]:
            var walk_frame := AtlasTexture.new()
            walk_frame.atlas = walk_sheet
            walk_frame.region = Rect2(item[0], row * 362, item[1], 362)
            frames.add_frame(name, walk_frame)
    var left_walk: Texture2D = load(ART + "protagonist-side-walk-v4-edited.png")
    frames.remove_animation("walk_left")
    frames.add_animation("walk_left")
    frames.set_animation_speed("walk_left", 9.0)
    for item in WALK_LEFT_V4:
        var walk_frame := AtlasTexture.new()
        walk_frame.atlas = left_walk
        walk_frame.region = Rect2(item[0], 0, item[1], 724)
        frames.add_frame("walk_left", walk_frame)
    var right_walk: Texture2D = load(ART + "protagonist-right-walk-v1-edited.png")
    frames.remove_animation("walk_right")
    frames.add_animation("walk_right")
    frames.set_animation_speed("walk_right", 9.0)
    for item in WALK_RIGHT_V1:
        var walk_frame := AtlasTexture.new()
        walk_frame.atlas = right_walk
        walk_frame.region = Rect2(item[0], 0, item[1], 724)
        frames.add_frame("walk_right", walk_frame)
    # Locomotion candidates share an explicit per-frame head anchor, so the
    # sprite stays stable while the legs retain their drawn movement.
    var parsed = JSON.parse_string(FileAccess.get_file_as_string(ART + "protagonist_locomotion_metadata.json"))
    if parsed is Dictionary:
        locomotion_data = parsed
        for action in ["walk", "run"]:
            var action_data: Dictionary = locomotion_data[action]
            for dir in ["down", "left", "right", "up"]:
                var filenames: Dictionary = action_data.get("filenames", {})
                var motion_sheet: Texture2D = load(ART + str(filenames.get(dir, action_data["filename"])))
                var motion_name: String = str(action) + "_" + str(dir)
                if frames.has_animation(motion_name):
                    frames.remove_animation(motion_name)
                frames.add_animation(motion_name)
                frames.set_animation_speed(motion_name, 8.0 if action == "walk" else 20.0)
                for spec in action_data["directions"][dir]:
                    var region: Array = spec["region"]
                    var atlas := AtlasTexture.new()
                    atlas.atlas = motion_sheet
                    atlas.region = Rect2(region[0], region[1], region[2], region[3])
                    frames.add_frame(motion_name, atlas, float(spec.get("duration", 1.0)))
    var gestures: Texture2D = load(ART + "protagonist-interaction-four-directions-v1.png")
    for dir in ["left", "right"]:
        var gesture_name: String = "investigate_" + str(dir)
        frames.add_animation(gesture_name)
        frames.set_animation_speed(gesture_name, 8.0)
        frames.set_animation_loop(gesture_name, false)
        var row := 1 if dir == "left" else 2
        for index in [0, 1, 2, 1, 0]:
            var item: Array = SIDE_GESTURE[dir][index]
            var gesture_frame := AtlasTexture.new()
            gesture_frame.atlas = gestures
            gesture_frame.region = Rect2(item[0], row * 362, item[1], 362)
            frames.add_frame(gesture_name, gesture_frame)
    var back_gesture: Texture2D = load(ART + "protagonist-interaction-back-v3.png")
    frames.add_animation("investigate_up")
    frames.set_animation_speed("investigate_up", 8.0)
    frames.set_animation_loop("investigate_up", false)
    for index in [0, 1, 2, 1, 0]:
        var item: Array = BACK_GESTURE[index]
        var back_frame := AtlasTexture.new()
        back_frame.atlas = back_gesture
        back_frame.region = Rect2(item[0], 0, item[1], 724)
        frames.add_frame("investigate_up", back_frame)
    # Candidate front-facing inspection/hand gesture, keyed from its green background.
    var action_sheet: Texture2D = load(ART + "protagonist-actions-front-v1.png")
    frames.remove_animation("idle_down")
    frames.add_animation("idle_down")
    frames.set_animation_speed("idle_down", 1.0)
    for item in [[0, 3.2], [1, 0.12], [0, 0.12]]:
        var idle_frame := AtlasTexture.new()
        idle_frame.atlas = action_sheet
        idle_frame.region = Rect2(int(item[0]) * 362, 0, 362, 724)
        frames.add_frame("idle_down", idle_frame, float(item[1]))
    frames.add_animation("investigate_down")
    frames.set_animation_speed("investigate_down", 8.0)
    frames.set_animation_loop("investigate_down", false)
    for col in [0, 2, 3, 4, 5]:
        var action_frame := AtlasTexture.new()
        action_frame.atlas = action_sheet
        action_frame.region = Rect2(col * 362, 0, 362, 724)
        frames.add_frame("investigate_down", action_frame)
    player.sprite_frames = frames
    var character_shader := Shader.new()
    character_shader.code = "shader_type canvas_item; uniform vec3 color_gain = vec3(1.0); uniform vec3 color_bias = vec3(0.0); uniform vec3 shadow_bias = vec3(0.0); void fragment(){ vec4 c = texture(TEXTURE, UV); float green = c.g - max(c.r,c.b); c.a *= 1.0 - smoothstep(0.10,0.32,green); c.g = min(c.g, max(c.r,c.b) * 1.04); c.rgb = clamp(c.rgb * color_gain + color_bias, 0.0, 1.0); float hair_mask = (1.0 - smoothstep(0.43, 0.62, c.r)) * smoothstep(0.01, 0.08, c.r - c.g); c.rgb = clamp(c.rgb + shadow_bias * hair_mask, 0.0, 1.0); c.a = smoothstep(0.12,0.38,c.a); COLOR = c; }"
    var character_material := ShaderMaterial.new()
    character_material.shader = character_shader
    player.material = character_material
    player.scale = Vector2(0.48, 0.48)
    player.frame_changed.connect(_align_player_frame)
    player.animation_changed.connect(_align_player_frame)
    player.position = _cell_pos(player_grid)
    world.add_child(player)
    character_motion = preload("res://scripts/explore/character_motion.gd").new()
    add_child(character_motion)
    character_motion.setup(player)
    if locomotion_data.has("run"):
        character_motion.run_scales = locomotion_data["run"].get("scales", {})
    character_motion.idle("left")
    _align_player_frame()
    camera = Camera2D.new()
    camera.position_smoothing_enabled = true
    camera.position_smoothing_speed = 6.0
    camera.limit_left = 0
    camera.limit_top = 0
    camera.limit_right = WIDTH * CELL
    camera.limit_bottom = HEIGHT * CELL
    player.add_child(camera)
    camera.make_current()

func _align_player_frame() -> void:
    _apply_character_color()
    # 生成图的每格人物并不居中，逐帧补偿重心和脚底，避免走路左右跳动。
    var centres := {"down": [250.0, 184.5, 125.0], "left": [246.5, 183.0, 124.0], "right": [244.0, 173.0, 122.0], "up": [249.5, 184.0, 120.0]}
    var bottoms := {"down": [353.0, 352.0, 353.0], "left": [346.0, 346.0, 346.0], "right": [339.0, 339.0, 339.0], "up": [342.0, 342.0, 341.0]}
    var parts := String(player.animation).split("_")
    if parts.size() == 2 and parts[0] in ["walk", "run"] and locomotion_data.has(parts[0]):
        var data: Dictionary = locomotion_data[parts[0]]["directions"][parts[1]][player.frame]
        var region: Array = data["region"]
        var action_data: Dictionary = locomotion_data[parts[0]]
        var scales: Dictionary = action_data.get("scales", {})
        var sprite_scale: float = float(scales.get(parts[1], action_data["scale"]))
        # Target the head top at -133 world units. Do not align every lowest
        # foot pixel: running poses may legitimately leave the ground.
        player.offset = Vector2(region[2] / 2.0 - float(data["head_x"]), region[3] / 2.0 - float(data["top"]) - 133.0 / sprite_scale)
        return
    if String(player.animation) == "investigate_up":
        var index: int = [0, 1, 2, 1, 0][player.frame % 5]
        var data: Array = BACK_GESTURE[index]
        player.offset = Vector2(data[1] / 2.0 - (data[2] - data[0]) - 2.5, -199.3)
        return
    if String(player.animation) == "walk_right":
        var data: Array = WALK_RIGHT_V1[player.frame % 4]
        player.offset = Vector2(data[1] / 2.0 - (data[2] - data[0]), [-204.5, -207.5, -204.5, -207.5][player.frame % 4])
        return
    if String(player.animation) == "walk_left":
        var data: Array = WALK_LEFT_V4[player.frame % 4]
        player.offset = Vector2(data[1] / 2.0 - (data[2] - data[0]), -214.0)
        return
    if String(player.animation) in ["investigate_left", "investigate_right"]:
        var dir := String(player.animation).trim_prefix("investigate_")
        var index: int = [0, 1, 2, 1, 0][player.frame % 5]
        var data: Array = SIDE_GESTURE[dir][index]
        # Match the existing side idle's foot anchor; the two idle views are asymmetric.
        var foot_x_adjust := -15.5 if dir == "left" else 15.0
        var foot_y_adjust := 0.0 if dir == "left" else 1.5
        player.offset = Vector2(data[1] / 2.0 - (data[2] - data[0]) + foot_x_adjust, 52.0 - (data[3] - 181.0) + foot_y_adjust)
        return
    if String(player.animation) in ["walk_down", "walk_up"]:
        var dir := String(player.animation).trim_prefix("walk_")
        var data: Array = WALK_V4[dir][player.frame % 4]
        player.offset = Vector2(data[1] / 2.0 - (data[2] - data[0]), 52.0 - (data[3] - 181.0))
        return
    if String(player.animation) in ["investigate_down", "idle_down"]:
        player.offset = Vector2(0, -172)
        return
    if parts.size() != 2 or not centres.has(parts[1]):
        return
    var col: int = 1 if parts[0] == "idle" else [0, 1, 2, 1][player.frame % 4]
    player.offset = Vector2(181.0 - centres[parts[1]][col], -120.0 + 353.0 - bottoms[parts[1]][col])

func _apply_character_color() -> void:
    # Per-source calibration against each direction's existing idle art.
    var calibrations := {
        "idle_down": [Vector3(0.985, 0.956, 0.977), Vector3(-3.4, 4.5, 2.8)],
        "investigate_down": [Vector3(0.985, 0.956, 0.977), Vector3(-3.4, 4.5, 2.8)],
        "walk_down": [Vector3.ONE, Vector3(-8, -4, -5)],
        "walk_left": [Vector3.ONE, Vector3(-9, -4, -7)],
        "walk_right": [Vector3.ONE, Vector3(-10, -5, -7)],
        "walk_up": [Vector3.ONE, Vector3(-10, -5, -5)],
        "run_down": [Vector3.ONE, Vector3(-9, -4, -5)],
        "run_left": [Vector3.ONE, Vector3(-11, -5, -8)],
        "run_right": [Vector3.ONE, Vector3(-13, -7, -8)],
        "run_up": [Vector3.ONE, Vector3(-13, -7, -7)],
        "investigate_left": [Vector3(1.04, 0.96, 0.93), Vector3(-20.0, 2.2, 6.4)],
        "investigate_right": [Vector3(1.06, 0.98, 0.95), Vector3(-24.8, -1.1, 3.3)],
        "investigate_up": [Vector3(0.92, 0.82, 0.80), Vector3(-0.3, 25.1, 25.3)]
    }
    var correction: Array = calibrations.get(String(player.animation), [Vector3.ONE, Vector3.ZERO])
    var material := player.material as ShaderMaterial
    material.set_shader_parameter("color_gain", correction[0])
    material.set_shader_parameter("color_bias", correction[1] / 255.0)
    var shadows := {
        "walk_down": Vector3(2, 3, 9), "walk_left": Vector3(3, 6, 12),
        "walk_right": Vector3(4, 7, 12), "walk_up": Vector3(3, 7, 10),
        "run_down": Vector3(-1, 5, 12), "run_left": Vector3(0, 8, 15),
        "run_right": Vector3(2, 9, 15), "run_up": Vector3(4, 11, 16),
        "investigate_left": Vector3(-4, -3, -3), "investigate_right": Vector3(-4, -3, -3),
        "investigate_up": Vector3(-17, -12, -12)
    }
    material.set_shader_parameter("shadow_bias", shadows.get(String(player.animation), Vector3.ZERO) / 255.0)

func _setup_overview() -> void:
    overview_camera = Camera2D.new()
    overview_camera.position = Vector2(WIDTH * CELL / 2.0, HEIGHT * CELL / 2.0)
    overview_camera.zoom = Vector2(0.42, 0.42)
    overview_camera.enabled = false
    add_child(overview_camera)

func _toggle_overview() -> void:
    if dialogue_open:
        return
    if moving:
        overview_pending = true
        return
    overview = not overview
    if overview:
        overview_camera.enabled = true
        overview_camera.make_current()
        top_label.text = "全图调试 · 点击可达空格前往  /  红色为碰撞  /  F1 返回行走"
    else:
        camera.reset_smoothing()
        camera.make_current()
        overview_camera.enabled = false
        top_label.text = "实验室 · 白天    方向键移动  /  Z 或 Enter 调查  /  F1 全图  /  F2 动画放大  /  Esc 返回标题"
    queue_redraw()

func _setup_ui() -> void:
    var ui := CanvasLayer.new()
    add_child(ui)
    top_label = Label.new()
    top_label.text = "实验室 · 白天    方向键移动  /  Z 或 Enter 调查  /  F1 全图  /  F2 动画放大  /  Esc 返回标题"
    top_label.position = Vector2(32, 24)
    top_label.add_theme_font_size_override("font_size", 23)
    top_label.add_theme_color_override("font_color", Color.WHITE)
    top_label.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
    top_label.add_theme_constant_override("outline_size", 5)
    ui.add_child(top_label)
    dialogue_panel = PanelContainer.new()
    dialogue_panel.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
    dialogue_panel.offset_left = 90
    dialogue_panel.offset_right = -90
    dialogue_panel.offset_top = -210
    dialogue_panel.offset_bottom = -45
    var style := StyleBoxFlat.new()
    style.bg_color = Color(0.11, 0.105, 0.14, 0.93)
    style.set_corner_radius_all(12)
    style.content_margin_left = 32
    style.content_margin_right = 32
    style.content_margin_top = 22
    style.content_margin_bottom = 22
    dialogue_panel.add_theme_stylebox_override("panel", style)
    dialogue_label = Label.new()
    dialogue_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    dialogue_label.add_theme_font_size_override("font_size", 29)
    dialogue_panel.add_child(dialogue_label)
    ui.add_child(dialogue_panel)
    dialogue_panel.hide()

func _cell_pos(cell: Vector2i) -> Vector2:
    return Vector2((cell.x + 0.5) * CELL, (cell.y + 1.0) * CELL)

func _process(_delta: float) -> void:
    if recording_enabled:
        _recording_tick(_delta)
    if dialogue_open or overview:
        return
    if moving:
        # Match animation cadence to the actual tween velocity, including the
        # curved start and the separate deceleration tween after key release.
        if _delta > 0.0 and animation_reference_speed > 0.0:
            var actual_speed := player.position.distance_to(animation_previous_position) / _delta
            player.speed_scale = clampf(actual_speed / animation_reference_speed, 0.0, 1.5)
            animation_previous_position = player.position
        if not release_slowed and Input.is_action_pressed("ui_" + movement_direction) and Input.is_action_pressed("run") != movement_running:
            _retime_current_step(Input.is_action_pressed("run"))
        if not release_slowed and movement_direction in ["left", "right"] and not Input.is_action_pressed("ui_" + movement_direction):
            _decelerate_to_grid()
        return
    var dir := Vector2i.ZERO
    if Input.is_action_pressed("ui_up"):
        dir = Vector2i.UP
        facing = "up"
    elif Input.is_action_pressed("ui_down"):
        dir = Vector2i.DOWN
        facing = "down"
    elif Input.is_action_pressed("ui_left"):
        dir = Vector2i.LEFT
        facing = "left"
    elif Input.is_action_pressed("ui_right"):
        dir = Vector2i.RIGHT
        facing = "right"
    if dir != Vector2i.ZERO:
        var target := player_grid + dir
        if not blocked.has(target):
            _move_to(target)
        else:
            step_run = 0
            player.speed_scale = 1.0
            character_motion.idle(facing)

func _unhandled_input(event: InputEvent) -> void:
    if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_F1:
        _toggle_overview()
        get_viewport().set_input_as_handled()
        return
    if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_F2 and not overview:
        _set_closeup(not closeup)
        get_viewport().set_input_as_handled()
        return
    if overview and event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
        _teleport_from_overview(get_global_mouse_position())
        get_viewport().set_input_as_handled()
        return
    if overview:
        return
    if event.is_action_pressed("ui_cancel"):
        if dialogue_open:
            _close_dialogue()
        else:
            get_viewport().set_input_as_handled()
            get_tree().change_scene_to_file("res://scenes/title/title.tscn")
            return
        get_viewport().set_input_as_handled()
        return
    if event.is_action_pressed("ui_accept") or (event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_Z):
        if dialogue_open:
            _close_dialogue()
        elif not moving:
            var target: Vector2i = player_grid + FACE[facing]
            if interactions.has(target):
                if target.x == WIDTH - 1 and target.y in [4, 5]:
                    main_door_open = true
                    queue_redraw()
                elif target.x == WIDTH - 1 and target.y in [25, 26]:
                    rear_door_open = true
                    queue_redraw()
                character_motion.investigate(facing)
                dialogue_label.text = "主角  ·  " + str(interactions[target]) + "\n\n                  Z / Enter 继续"
                dialogue_panel.show()
                dialogue_open = true
        get_viewport().set_input_as_handled()

func _close_dialogue() -> void:
    dialogue_open = false
    dialogue_panel.hide()

func _set_closeup(enabled: bool) -> void:
    closeup = enabled
    camera.zoom = Vector2(2.0, 2.0) if enabled else Vector2.ONE

func _teleport_from_overview(mouse: Vector2) -> void:
    var target := Vector2i(floori(mouse.x / CELL), floori(mouse.y / CELL))
    if target.x > 0 and target.x < WIDTH - 1 and target.y > 0 and target.y < HEIGHT - 1 and not blocked.has(target):
        player_grid = target
        player.position = _cell_pos(target)

func _move_to(target: Vector2i) -> void:
    moving = true
    movement_target = target
    release_slowed = false
    if facing != movement_direction:
        step_run = 0
    movement_direction = facing
    var horizontal := facing in ["left", "right"]
    var running := Input.is_action_pressed("run")
    movement_running = running
    var steady_time := RUN_STEP_TIME if running else STEP_TIME
    animation_reference_speed = CELL / steady_time
    animation_previous_position = player.position
    current_step_time = steady_time * 1.5 if horizontal and step_run == 0 else steady_time
    step_run += 1
    if running:
        character_motion.run(facing)
    else:
        character_motion.walk(facing)
    player.speed_scale = steady_time / current_step_time if horizontal else 1.0
    movement_tween = create_tween()
    var property := movement_tween.tween_property(player, "position", _cell_pos(target), current_step_time)
    if horizontal and step_run == 1:
        property.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
    movement_tween.tween_callback(_finish_step)

func _retime_current_step(running: bool) -> void:
    # Keep the same collision destination; only the remaining part of the
    # current tile is retimed, so Shift reacts without waiting for the next tile.
    var remaining := player.position.distance_to(_cell_pos(movement_target))
    if movement_tween and movement_tween.is_valid():
        movement_tween.kill()
    movement_running = running
    var steady_time := RUN_STEP_TIME if running else STEP_TIME
    current_step_time = steady_time
    animation_reference_speed = CELL / steady_time
    animation_previous_position = player.position
    if running:
        character_motion.run(facing)
    else:
        character_motion.walk(facing)
    movement_tween = create_tween()
    movement_tween.tween_property(player, "position", _cell_pos(movement_target), maxf(remaining / animation_reference_speed, 0.001))
    movement_tween.tween_callback(_finish_step)

func _decelerate_to_grid() -> void:
    # Stop at the current grid destination; never drift into a new collision cell.
    release_slowed = true
    var remaining := player.position.distance_to(_cell_pos(movement_target))
    if remaining < 2.0:
        return
    var speed := CELL / current_step_time
    if step_run == 1 and movement_tween and movement_tween.is_valid():
        var progress: float = clampf(movement_tween.get_total_elapsed_time() / current_step_time, 0.0, 1.0)
        speed = maxf(1.0, 2.0 * CELL / current_step_time * progress)
    if movement_tween and movement_tween.is_valid():
        movement_tween.kill()
    # A brief tap must still settle on this tile without taking several seconds.
    var duration: float = clampf(2.0 * remaining / speed, 0.04, 0.32)
    movement_tween = create_tween()
    movement_tween.tween_property(player, "position", _cell_pos(movement_target), duration).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    movement_tween.tween_callback(_finish_step)

func _finish_step() -> void:
    player_grid = movement_target
    moving = false
    if overview_pending:
        overview_pending = false
        step_run = 0
        player.speed_scale = 1.0
        _toggle_overview()
        character_motion.idle(facing)
        return
    if not Input.is_action_pressed("ui_" + movement_direction):
        step_run = 0
        player.speed_scale = 1.0
        character_motion.idle(facing)

func _recording_tick(delta: float) -> void:
    recording_time += delta
    var desired := ""
    if recording_time >= 0.5 and not recording_opened:
        recording_opened = true
        var input := InputEventKey.new()
        input.physical_keycode = KEY_Z
        input.pressed = true
        _unhandled_input(input)
    if recording_time >= 2.0 and not recording_closed:
        recording_closed = true
        if dialogue_open:
            _close_dialogue()
        _set_closeup(true)
    if recording_time >= 2.0 and recording_time < 3.5:
        desired = "ui_left"
    elif recording_time >= 3.5 and recording_time < 5.0:
        desired = "ui_down"
    elif recording_time >= 5.0 and recording_time < 6.5:
        desired = "ui_right"
    elif recording_time >= 6.5 and recording_time < 8.0:
        desired = "ui_up"
    if recording_time >= 8.0 and closeup:
        _set_closeup(false)
    if recording_time >= 9.0 and not recording_overview and not moving:
        recording_overview = true
        _toggle_overview()
    if desired != recording_direction:
        if not recording_direction.is_empty():
            Input.action_release(recording_direction)
        recording_direction = desired
        if not recording_direction.is_empty():
            Input.action_press(recording_direction)


