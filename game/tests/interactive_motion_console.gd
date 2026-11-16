extends SceneTree

var lab
var controls := {}
var values := {"walk_speed": 80.0 / 0.52, "run_speed": 350.0, "walk_fps": 8.0, "run_fps": 20.0}
var summary: Label
var log_path := ""

func _initialize() -> void:
    call_deferred("setup")

func setup() -> void:
    lab = load("res://scenes/explore/lab_prototype.tscn").instantiate()
    root.add_child(lab)
    await process_frame
    lab.audit_blank = true
    lab.audit_grid = true
    lab.blocked.clear()
    lab.queue_redraw()
    for child in lab.world.get_children():
        if child != lab.player and child is CanvasItem:
            child.hide()
    for child in lab.get_children():
        if child is CanvasLayer:
            child.hide()
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.camera.position_smoothing_enabled = false
    lab.camera.zoom = Vector2(2, 2)
    lab.camera.reset_smoothing()
    var layer := CanvasLayer.new()
    root.add_child(layer)
    var panel := PanelContainer.new()
    panel.position = Vector2(1340, 26)
    panel.size = Vector2(550, 800)
    var skin := StyleBoxFlat.new()
    skin.bg_color = Color(0.075, 0.09, 0.13, 0.94)
    skin.set_corner_radius_all(12)
    skin.content_margin_left = 24
    skin.content_margin_right = 24
    skin.content_margin_top = 20
    skin.content_margin_bottom = 20
    panel.add_theme_stylebox_override("panel", skin)
    layer.add_child(panel)
    var box := VBoxContainer.new()
    box.add_theme_constant_override("separation", 14)
    panel.add_child(box)
    var font: Font = load("res://assets/fonts/SourceHanSansSC-Regular.otf")
    box.add_theme_font_override("font", font)
    box.add_theme_font_size_override("font_size", 24)
    var title := Label.new()
    title.text = "人物动作调试台"
    title.add_theme_font_size_override("font_size", 34)
    box.add_child(title)
    var instructions := Label.new()
    instructions.text = "方向键移动  ·  按住 Shift 跑步\n滑块即时生效；输入数字后按 Enter\n改完数字请点“返回移动”再按方向键"
    instructions.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    box.add_child(instructions)
    add_control(box, "walk_speed", "走路速度（场景单位/秒）", 40, 600, 1)
    add_control(box, "run_speed", "跑步速度（场景单位/秒）", 40, 800, 1)
    add_control(box, "walk_fps", "走路动画（帧/秒）", 1, 30, 0.5)
    add_control(box, "run_fps", "跑步动画基准（帧/秒）", 1, 45, 0.5)
    values["walk_stride"] = values["walk_speed"] * 2.0 / values["walk_fps"]
    values["run_stride"] = values["run_speed"] * run_half_duration() / values["run_fps"]
    add_control(box, "walk_stride", "走路每步距离（调整动画节拍）", 10, 200, 1)
    add_control(box, "run_stride", "跑步每步距离（左右平均，调整动画节拍）", 10, 250, 1)
    summary = Label.new()
    summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    box.add_child(summary)
    var release := Button.new()
    release.text = "返回移动（释放输入框焦点）"
    release.pressed.connect(func(): get_root().gui_release_focus())
    box.add_child(release)
    var status := Label.new()
    status.text = "数值自动保存。关闭窗口即可结束。"
    box.add_child(status)
    log_path = ProjectSettings.globalize_path("res://../output/motion-console-values.json")
    DirAccess.make_dir_recursive_absolute(log_path.get_base_dir())
    apply_values()
    if OS.get_cmdline_user_args().has("motion-console-self-test"):
        update_value("walk_speed", 200.0)
        update_value("walk_stride", 50.0)
        assert(is_equal_approx(lab.walk_speed, 200.0))
        assert(is_equal_approx(lab.player.sprite_frames.get_animation_speed("walk_left"), 8.0))
        var saved = JSON.parse_string(FileAccess.get_file_as_string(log_path))
        assert(saved is Dictionary and is_equal_approx(float(saved["values"]["walk_stride"]), 50.0))
        print("MOTION_CONSOLE_SELF_TEST_OK")
        quit()

func run_half_duration() -> float:
    var total := 0.0
    for direction in ["left", "right"]:
        var anim: String = "run_" + str(direction)
        for frame in range(lab.player.sprite_frames.get_frame_count(anim)):
            total += lab.player.sprite_frames.get_frame_duration(anim, frame)
    return total / 4.0

func add_control(box: VBoxContainer, key: String, caption: String, low: float, high: float, step: float) -> void:
    var label := Label.new()
    label.text = caption
    box.add_child(label)
    var row := HBoxContainer.new()
    box.add_child(row)
    var slider := HSlider.new()
    slider.min_value = low
    slider.max_value = high
    slider.step = step
    slider.value = values[key]
    slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    slider.focus_mode = Control.FOCUS_NONE
    row.add_child(slider)
    var input := SpinBox.new()
    input.min_value = low
    input.max_value = high
    input.step = step
    input.value = values[key]
    input.custom_minimum_size.x = 130
    row.add_child(input)
    controls[key] = {"slider": slider, "input": input}
    slider.value_changed.connect(func(v): update_value(key, v))
    input.value_changed.connect(func(v): update_value(key, v))

func update_value(key: String, value: float) -> void:
    values[key] = value
    if key == "walk_stride":
        values["walk_fps"] = clampf(2.0 * values["walk_speed"] / value, 1.0, 30.0)
    elif key == "run_stride":
        values["run_fps"] = clampf(run_half_duration() * values["run_speed"] / value, 1.0, 45.0)
    if key in ["walk_speed", "walk_fps", "walk_stride"]:
        values["walk_stride"] = values["walk_speed"] * 2.0 / values["walk_fps"]
    if key in ["run_speed", "run_fps", "run_stride"]:
        values["run_stride"] = values["run_speed"] * run_half_duration() / values["run_fps"]
    for control_key in controls:
        controls[control_key]["slider"].set_value_no_signal(values[control_key])
        controls[control_key]["input"].set_value_no_signal(values[control_key])
    apply_values()

func apply_values() -> void:
    lab.walk_speed = values["walk_speed"]
    lab.run_speed = values["run_speed"]
    for direction in ["down", "left", "right", "up"]:
        lab.player.sprite_frames.set_animation_speed("walk_" + direction, values["walk_fps"])
        lab.player.sprite_frames.set_animation_speed("run_" + direction, values["run_fps"])
    if lab.moving and not lab.release_slowed:
        lab._retime_current_step(lab.movement_running)
    if summary:
        summary.text = "步幅随速度和动画节拍一起变化。\n这里调整的是移动距离/节拍，不会拉伸人物腿部画作。"
    var file := FileAccess.open(log_path, FileAccess.WRITE)
    if file:
        file.store_string(JSON.stringify({"values": values, "saved_at": Time.get_datetime_string_from_system(), "note": "debug console only"}, "  "))
