extends Node
## 启动场景：加载完成后跳转到标题

func _ready() -> void:
    await get_tree().process_frame
    get_tree().change_scene_to_file("res://scenes/title/title.tscn")
