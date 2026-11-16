extends Control
## 视觉小说主场景（M1 完整版）

@onready var bg_layer: TextureRect = $BGLayer
@onready var portrait_left: TextureRect = $PortraitLayer/Left
@onready var portrait_center: TextureRect = $PortraitLayer/Center
@onready var portrait_right: TextureRect = $PortraitLayer/Right
@onready var name_label: Label = $TextBox/VBox/NameLabel
@onready var text_label: RichTextLabel = $TextBox/VBox/TextLabel
@onready var choice_panel: VBoxContainer = $ChoicePanel
@onready var qte_overlay: Control = $QTEOverlay
@onready var history_panel: Control = $HistoryPanel
@onready var history_list: VBoxContainer = $HistoryPanel/Scroll/VBox
@onready var settings_panel: Control = $SettingsPanel
@onready var auto_btn: Button = $HUD/HBox/AutoBtn
@onready var skip_btn: Button = $HUD/HBox/SkipBtn
@onready var log_btn: Button = $HUD/HBox/LogBtn
@onready var save_btn: Button = $HUD/HBox/SaveBtn
@onready var load_btn: Button = $HUD/HBox/LoadBtn
@onready var settings_btn: Button = $HUD/HBox/SettingsBtn
@onready var menu_btn: Button = $HUD/HBox/MenuBtn
@onready var speed_slider: HSlider = $SettingsPanel/VBox/SpeedSlider
@onready var bgm_slider: HSlider = $SettingsPanel/VBox/BGMSlider
@onready var sfx_slider: HSlider = $SettingsPanel/VBox/SFXSlider
@onready var close_btn: Button = $SettingsPanel/VBox/CloseBtn

var _type_timer: Timer
var _auto_timer: Timer
var _is_typing: bool = false
var _full_text: String = ""
var _auto_mode: bool = false
var _skip_mode: bool = false
var _history: Array[Dictionary] = []
var _current_speaker_color: Color = Color.WHITE

func _ready() -> void:
    _type_timer = Timer.new()
    _type_timer.wait_time = 1.0 / Settings.text_speed
    _type_timer.timeout.connect(_on_type_tick)
    add_child(_type_timer)

    _auto_timer = Timer.new()
    _auto_timer.one_shot = true
    _auto_timer.timeout.connect(_on_auto_advance)
    add_child(_auto_timer)

    StoryRunner.say.connect(_on_say)
    StoryRunner.bg_changed.connect(_on_bg)
    StoryRunner.bgm_changed.connect(func(k): AudioManager.play_bgm(k))
    StoryRunner.sfx_triggered.connect(func(k): AudioManager.play_sfx(k))
    StoryRunner.portrait_entered.connect(_on_portrait_enter)
    StoryRunner.portrait_exited.connect(_on_portrait_exit)
    StoryRunner.portrait_expression_changed.connect(_on_expr_change)
    StoryRunner.choice_presented.connect(_on_choice)
    StoryRunner.qte_requested.connect(_on_qte)
    StoryRunner.story_finished.connect(_on_story_finished)

    for btn in [auto_btn, skip_btn, log_btn, save_btn, load_btn, settings_btn, menu_btn]:
        btn.pressed.connect(_on_hud_btn.bind(btn.name))

    choice_panel.visible = false
    qte_overlay.visible = false
    history_panel.visible = false
    settings_panel.visible = false

    speed_slider.value = Settings.text_speed
    bgm_slider.value = Settings.bgm_volume
    sfx_slider.value = Settings.sfx_volume
    speed_slider.value_changed.connect(func(v): Settings.text_speed = v; _type_timer.wait_time = 1.0 / v)
    bgm_slider.value_changed.connect(func(v): Settings.bgm_volume = v; Settings.apply_volumes())
    sfx_slider.value_changed.connect(func(v): Settings.sfx_volume = v; Settings.apply_volumes())
    close_btn.pressed.connect(func(): settings_panel.visible = false)

    StoryRunner.load_story("res://story/chapters/ch00_lab.txt")
    StoryRunner.start()

func _unhandled_input(event: InputEvent) -> void:
    if history_panel.visible or settings_panel.visible:
        if event.is_action_pressed("ui_cancel"):
            history_panel.visible = false
            settings_panel.visible = false
        return
    if qte_overlay.visible:
        return
    if event.is_action_pressed("advance") or (event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT):
        if _is_typing:
            text_label.visible_characters = -1
            _is_typing = false
            _after_text_done()
        elif not StoryRunner.waiting_choice:
            if _skip_mode:
                StoryRunner.advance()
            else:
                StoryRunner.advance()

func _process(_delta: float) -> void:
    if _skip_mode and not _is_typing and not StoryRunner.waiting_choice and not qte_overlay.visible:
        StoryRunner.advance()

# ── 台词 ──────────────────────────────────────

func _on_say(speaker: String, text: String) -> void:
    name_label.text = speaker
    _full_text = text
    text_label.text = text
    text_label.visible_characters = 0
    _is_typing = true
    _type_timer.wait_time = 1.0 / Settings.text_speed
    _type_timer.start()
    _history.append({"speaker": speaker, "text": text})
    _set_speaker_color(speaker)

func _set_speaker_color(speaker: String) -> void:
    var path := "res://story/cast.txt"
    if FileAccess.file_exists(path):
        var f := FileAccess.open(path, FileAccess.READ)
        while not f.eof_reached():
            var line := f.get_line().strip_edges()
            if line.begins_with("#") or line.is_empty():
                continue
            var p := line.split(":", false, 3)
            if p.size() >= 3 and p[0] == speaker:
                _current_speaker_color = Color(p[2])
                name_label.add_theme_color_override("font_color", _current_speaker_color)
                return
    name_label.add_theme_color_override("font_color", Color.WHITE)

func _on_type_tick() -> void:
    if not _is_typing:
        _type_timer.stop()
        return
    text_label.visible_characters += 1
    if text_label.visible_characters >= _full_text.length():
        _is_typing = false
        _type_timer.stop()
        _after_text_done()

func _after_text_done() -> void:
    if _skip_mode:
        return
    if _auto_mode:
        _auto_timer.start(max(1.5, _full_text.length() * 0.06))

# ── 背景/立绘 ─────────────────────────────────

func _on_bg(key: String) -> void:
    var path := "res://assets/backgrounds/%s.png" % key
    if ResourceLoader.exists(path):
        bg_layer.texture = load(path)

func _on_portrait_enter(character: String, expression: String, pos: String) -> void:
    var target: TextureRect
    match pos:
        "left": target = portrait_left
        "center": target = portrait_center
        "right": target = portrait_right
        _: target = portrait_center
    var path := "res://assets/characters/%s_%s.png" % [character, expression]
    if ResourceLoader.exists(path):
        target.texture = load(path)
    target.visible = true

func _on_portrait_exit(character: String) -> void:
    for p in [portrait_left, portrait_center, portrait_right]:
        if p.visible and p.texture and character + "_" in p.texture.resource_path:
            p.visible = false

func _on_expr_change(character: String, expression: String) -> void:
    var path := "res://assets/characters/%s_%s.png" % [character, expression]
    for p in [portrait_left, portrait_center, portrait_right]:
        if p.visible and p.texture and character + "_" in p.texture.resource_path:
            if ResourceLoader.exists(path):
                p.texture = load(path)

# ── 选项/QTE ─────────────────────────────────

func _on_choice(options: Array) -> void:
    for c in choice_panel.get_children():
        c.queue_free()
    for i in range(options.size()):
        var btn := Button.new()
        btn.text = options[i]["text"]
        btn.add_theme_font_size_override("font_size", 28)
        var idx := i
        btn.pressed.connect(func():
            choice_panel.visible = false
            _history.append({"speaker": "▶ 选择", "text": options[idx]["text"]})
            StoryRunner.on_choice_selected(idx, options))
        choice_panel.add_child(btn)
    choice_panel.visible = true

func _on_qte(params: Dictionary) -> void:
    qte_overlay.visible = true
    qte_overlay.setup(params)

func _on_story_finished() -> void:
    if GameState.came_from_explore:
        GameState.came_from_explore = false
        get_tree().change_scene_to_file("res://scenes/explore/explore.tscn")
    else:
        get_tree().change_scene_to_file("res://scenes/title/title.tscn")

# ── HUD ─────────────────────────────────────

func _on_hud_btn(btn_name: String) -> void:
    match btn_name:
        "AutoBtn":
            _auto_mode = not _auto_mode
            auto_btn.modulate = Color(1, 1, 0.5) if _auto_mode else Color.WHITE
            if _auto_mode and not _is_typing and not StoryRunner.waiting_choice:
                _auto_timer.start(0.5)
            elif not _auto_mode:
                _auto_timer.stop()
        "SkipBtn":
            _skip_mode = not _skip_mode
            skip_btn.modulate = Color(1, 1, 0.5) if _skip_mode else Color.WHITE
            if _skip_mode:
                _auto_mode = false
                auto_btn.modulate = Color.WHITE
                _auto_timer.stop()
        "LogBtn":
            _show_history()
        "SaveBtn":
            SaveSystem.save_slot(1)
            _toast("已保存到槽位 1")
        "LoadBtn":
            if SaveSystem.load_slot(1):
                _toast("已读取槽位 1")
            else:
                _toast("槽位 1 为空")
        "SettingsBtn":
            settings_panel.visible = not settings_panel.visible
        "MenuBtn":
            get_tree().change_scene_to_file("res://scenes/title/title.tscn")

func _show_history() -> void:
    for c in history_list.get_children():
        c.queue_free()
    for h in _history:
        var lbl := RichTextLabel.new()
        lbl.bbcode_enabled = true
        lbl.fit_content = true
        lbl.custom_minimum_size = Vector2(0, 0)
        lbl.text = "[color=#c8b870][b]%s[/b][/color]  %s" % [h["speaker"], h["text"]]
        history_list.add_child(lbl)
    history_panel.visible = true

func _toast(msg: String) -> void:
    var toast := Label.new()
    toast.text = msg
    toast.add_theme_font_size_override("font_size", 24)
    toast.set_anchors_preset(Control.PRESET_CENTER)
    add_child(toast)
    var tw := create_tween()
    tw.tween_interval(1.5)
    tw.tween_property(toast, "modulate:a", 0.0, 0.5)
    tw.tween_callback(toast.queue_free)

func _on_auto_advance() -> void:
    if _auto_mode and not _is_typing and not StoryRunner.waiting_choice:
        StoryRunner.advance()


