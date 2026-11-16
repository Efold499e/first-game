extends Node
## 设置：音量、文本速度、自动播放

var master_volume: float = 1.0
var bgm_volume: float = 0.8
var sfx_volume: float = 0.8
var text_speed: float = 30.0
var auto_play: bool = false

func _ready() -> void:
    apply_volumes()

func apply_volumes() -> void:
    AudioServer.set_bus_volume_db(0, linear_to_db(master_volume))
    if AudioServer.bus_count > 1:
        AudioServer.set_bus_volume_db(1, linear_to_db(bgm_volume))
    if AudioServer.bus_count > 2:
        AudioServer.set_bus_volume_db(2, linear_to_db(sfx_volume))
