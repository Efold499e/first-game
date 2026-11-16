extends Node
## 音频管理：BGM 交叉淡入淡出 + SFX 池

var _bgm_a: AudioStreamPlayer
var _bgm_b: AudioStreamPlayer
var _active_bgm: AudioStreamPlayer
var _sfx_pool: Array[AudioStreamPlayer] = []
var _current_bgm_key: String = ""

func _ready() -> void:
    _bgm_a = AudioStreamPlayer.new()
    _bgm_b = AudioStreamPlayer.new()
    add_child(_bgm_a)
    add_child(_bgm_b)
    _active_bgm = _bgm_a
    for i in range(4):
        var p := AudioStreamPlayer.new()
        add_child(p)
        _sfx_pool.append(p)

func play_bgm(key: String) -> void:
    if key == _current_bgm_key:
        return
    _current_bgm_key = key
    var path := "res://assets/audio/bgm/%s.ogg" % key
    if not FileAccess.file_exists(path):
        path = "res://assets/audio/bgm/%s.wav" % key
    if not FileAccess.file_exists(path):
        push_warning("BGM not found: %s" % key)
        return
    var stream: AudioStream = load(path)
    var old := _active_bgm
    var new_bgm := _bgm_b if _active_bgm == _bgm_a else _bgm_a
    new_bgm.stream = stream
    new_bgm.volume_db = -40.0
    new_bgm.play()
    var tween := create_tween()
    tween.parallel().tween_property(new_bgm, "volume_db", 0.0, 1.5)
    if old.playing:
        tween.parallel().tween_property(old, "volume_db", -40.0, 1.5)
        tween.tween_callback(old.stop)
    _active_bgm = new_bgm

func stop_bgm(fade: float = 1.0) -> void:
    _current_bgm_key = ""
    if _active_bgm.playing:
        var tween := create_tween()
        tween.tween_property(_active_bgm, "volume_db", -40.0, fade)
        tween.tween_callback(_active_bgm.stop)

func play_sfx(key: String) -> void:
    var path := "res://assets/audio/sfx/%s.ogg" % key
    if not FileAccess.file_exists(path):
        path = "res://assets/audio/sfx/%s.wav" % key
    if not FileAccess.file_exists(path):
        push_warning("SFX not found: %s" % key)
        return
    for p in _sfx_pool:
        if not p.playing:
            p.stream = load(path)
            p.play()
            return
    _sfx_pool[0].stream = load(path)
    _sfx_pool[0].play()
