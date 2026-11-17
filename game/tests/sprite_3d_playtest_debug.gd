extends CanvasLayer
## Interactive controls for the isolated 3D-to-2D lab playtest.
## Speeds and timings are experimental; the normal lab defaults are untouched.

var lab: Node2D
var panel: PanelContainer
var controls := {}
var values := {"walk_speed": 100.0, "run_speed": 200.0, "walk_cycle": 0.6, "run_cycle": 0.4,
               "walk_step": 30.0, "run_step": 40.0}
var status: Label
var log_path := "res://../output/sprite-3d-playtest-values.json"

func setup(target: Node2D) -> void:
    lab = target
    var surface := Control.new()
    surface.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    surface.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(surface)
    panel = PanelContainer.new()
    panel.anchor_left = 1.0
    panel.anchor_right = 1.0
    panel.offset_left = -540.0
    panel.offset_right = -20.0
    panel.offset_top = 24.0
    var skin := StyleBoxFlat.new()
    skin.bg_color = Color(0.075, 0.09, 0.13, 0.94)
    skin.set_corner_radius_all(10)
    skin.content_margin_left = 20
    skin.content_margin_right = 20
    skin.content_margin_top = 16
    skin.content_margin_bottom = 16
    panel.add_theme_stylebox_override("panel", skin)
    surface.add_child(panel)
    var box := VBoxContainer.new()
    box.add_theme_constant_override("separation", 8)
    box.add_theme_font_override("font", load("res://assets/fonts/SourceHanSansSC-Regular.otf"))
    box.add_theme_font_size_override("font_size", 23)
    panel.add_child(box)
    var title := Label.new()
    title.text = "人物行走调试"
    title.add_theme_font_size_override("font_size", 30)
    box.add_child(title)
    var instructions := Label.new()
    instructions.text = "方向键移动 · 按住 Shift 跑步\nF2 画面放大/还原 · F3 隐藏/显示面板\n左向跑步为重心试验，其余方向为旧候选"
    instructions.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    box.add_child(instructions)
    _add_control(box, "walk_speed", "走路速度（场景单位/秒）", 40, 600, 1)
    _add_control(box, "run_speed", "跑步速度（场景单位/秒）", 40, 800, 1)
    _add_control(box, "walk_cycle", "走路一循环时间（秒）", 0.2, 2.0, 0.01)
    _add_control(box, "run_cycle", "跑步一循环时间（秒）", 0.2, 2.0, 0.01)
    _add_control(box, "walk_step", "走路每半周期距离", 4, 800, 0.1)
    _add_control(box, "run_step", "跑步每半周期距离", 4, 800, 0.1)
    status = Label.new()
    status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    box.add_child(status)
    var release := Button.new()
    release.text = "返回移动（释放输入框焦点）"
    release.focus_mode = Control.FOCUS_NONE
    release.pressed.connect(func(): get_viewport().gui_release_focus())
    box.add_child(release)
    _apply_values()

func _add_control(box: VBoxContainer, key: String, caption: String, low: float, high: float, step: float) -> void:
    var caption_label := Label.new()
    caption_label.text = caption
    box.add_child(caption_label)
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
    input.custom_minimum_size.x = 115
    row.add_child(input)
    controls[key] = {"slider": slider, "input": input}
    slider.value_changed.connect(func(value): _set_value(key, value))
    input.value_changed.connect(func(value): _set_value(key, value))

func _set_value(key: String, value: float) -> void:
    values[key] = value
    for action: String in ["walk", "run"]:
        if key == action + "_step":
            values[action + "_cycle"] = clampf(2.0 * value / float(values[action + "_speed"]), 0.2, 2.0)
        values[action + "_step"] = float(values[action + "_speed"]) * float(values[action + "_cycle"]) / 2.0
    for control_key: String in controls:
        controls[control_key].slider.set_value_no_signal(values[control_key])
        controls[control_key].input.set_value_no_signal(values[control_key])
    _apply_values()

func _apply_values() -> void:
    lab.walk_speed = values.walk_speed
    lab.run_speed = values.run_speed
    for action: String in ["walk", "run"]:
        for direction: String in ["down", "right", "up", "left"]:
            var name := action + "_" + direction
            var duration := 0.0
            for i in range(lab.player.sprite_frames.get_frame_count(name)):
                duration += lab.player.sprite_frames.get_frame_duration(name, i)
            lab.player.sprite_frames.set_animation_speed(name, duration / float(values[action + "_cycle"]))
    if lab.moving and not lab.release_slowed:
        lab._retime_current_step(lab.movement_running)
    var file := FileAccess.open(log_path, FileAccess.WRITE)
    if file:
        file.store_string(JSON.stringify({"values": values, "note": "isolated 3D-to-2D playtest only"}, "  "))

func _process(_delta: float) -> void:
    if not status or not is_instance_valid(lab):
        return
    status.text = "当前：%s  第 %d 帧\n每半周期距离由速度与周期计算，不改变画面中的腿部动作。" % [
        lab.player.animation, lab.player.frame + 1]

func _unhandled_input(event: InputEvent) -> void:
    if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_F3:
        panel.visible = not panel.visible
        get_viewport().gui_release_focus()
        get_viewport().set_input_as_handled()
