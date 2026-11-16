extends Control
## QTE 覆盖层（M2 完整版）
## 类型: tap = 限时按一次 / mash = 连打到指定次数 / timing = 时机条停在目标区

signal qte_finished(success: bool)

@onready var prompt_label: Label = $VBox/Prompt
@onready var progress: ProgressBar = $VBox/Progress
@onready var mash_label: Label = $VBox/MashLabel
@onready var timing_bar: Control = $VBox/TimingBar
@onready var timing_cursor: ColorRect = $VBox/TimingBar/Cursor
@onready var timing_target: ColorRect = $VBox/TimingBar/Target
@onready var result_label: Label = $ResultLabel

enum QteType { TAP, MASH, TIMING }

var _type: int = QteType.TAP
var _time_limit: float = 2.0
var _elapsed: float = 0.0
var _active: bool = false
var _mash_count: int = 0
var _mash_target: int = 8
var _cursor_dir: float = 1.0
var _cursor_speed: float = 600.0
var _timing_width: float = 400.0
var _target_width: float = 80.0
var _pending_advance: bool = false
var _result_var: String = "qte_result"

func _ready() -> void:
    visible = false
    result_label.visible = false

func setup(params: Dictionary) -> void:
    var t := params.get("type", "tap")
    match t:
        "warn", "tap": _type = QteType.TAP
        "mash": _type = QteType.MASH
        "timing": _type = QteType.TIMING
        _: _type = QteType.TAP
    _time_limit = float(params.get("time", "2.0"))
    _mash_target = int(params.get("count", "8"))
    _result_var = params.get("var", "qte_result")
    _elapsed = 0.0
    _mash_count = 0
    _cursor_dir = 1.0
    _active = true
    _pending_advance = false

    prompt_label.visible = true
    result_label.visible = false
    mash_label.visible = false
    timing_bar.visible = false
    progress.visible = true
    progress.max_value = _time_limit
    progress.value = _time_limit

    match _type:
        QteType.TAP:
            prompt_label.text = "按 SPACE！"
        QteType.MASH:
            prompt_label.text = "连按 SPACE！"
            mash_label.visible = true
            mash_label.text = "0 / %d" % _mash_target
        QteType.TIMING:
            prompt_label.text = "在光标进入蓝色区域时按 SPACE！"
            timing_bar.visible = true
            _timing_width = timing_bar.size.x
            _target_width = _timing_width * 0.18
            timing_target.custom_minimum_size = Vector2(_target_width, 0)
            timing_target.position = Vector2((_timing_width - _target_width) / 2.0, 0)
            timing_cursor.position = Vector2(0, 0)

func _process(delta: float) -> void:
    if not _active:
        return
    _elapsed += delta
    progress.value = _time_limit - _elapsed
    match _type:
        QteType.TIMING:
            var cx := timing_cursor.position.x + _cursor_dir * _cursor_speed * delta
            if cx >= _timing_width:
                cx = _timing_width
                _cursor_dir = -1.0
            elif cx <= 0:
                cx = 0
                _cursor_dir = 1.0
            timing_cursor.position = Vector2(cx, 0)
        _:
            pass
    if _elapsed >= _time_limit:
        if _type == QteType.MASH:
            _finish(_mash_count >= _mash_target)
        else:
            _finish(false)

func _unhandled_input(event: InputEvent) -> void:
    if not _active:
        return
    if event.is_action_pressed("advance"):
        match _type:
            QteType.TAP:
                _finish(true)
            QteType.MASH:
                _mash_count += 1
                mash_label.text = "%d / %d" % [_mash_count, _mash_target]
                if _mash_count >= _mash_target:
                    _finish(true)
            QteType.TIMING:
                var cx := timing_cursor.position.x
                var in_target := cx >= timing_target.position.x and cx <= timing_target.position.x + _target_width
                _finish(in_target)

func _finish(success: bool) -> void:
    _active = false
    progress.visible = false
    prompt_label.visible = false
    mash_label.visible = false
    timing_bar.visible = false
    result_label.text = "SUCCESS!" if success else "MISS..."
    result_label.add_theme_color_override("font_color", Color(0.4, 0.9, 0.4) if success else Color(0.9, 0.4, 0.4))
    result_label.visible = true
    qte_finished.emit(success)
    var tw := create_tween()
    tw.tween_interval(0.8)
    tw.tween_callback(func():
        visible = false
        result_label.visible = false
        GameState.set_var(_result_var, success)
        StoryRunner.advance())

