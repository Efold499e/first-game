extends Control

func _ready() -> void:
    $VBox/StartButton.pressed.connect(_on_start)
    $VBox/ContinueButton.pressed.connect(_on_continue)
    $VBox/QuitButton.pressed.connect(func(): get_tree().quit())
    $VBox/ExploreButton.pressed.connect(_on_explore)
    $VBox/ContinueButton.disabled = not SaveSystem.has_save(1)

func _on_start() -> void:
    GameState.reset()
    get_tree().change_scene_to_file("res://scenes/dialogue/dialogue.tscn")

func _on_explore() -> void:
    get_tree().change_scene_to_file("res://scenes/explore/lab_prototype.tscn")

func _on_continue() -> void:
    if SaveSystem.has_save(1):
        # 先切场景再读档（dialogue._ready 会重新加载剧本）
        GameState.reset()
        get_tree().change_scene_to_file("res://scenes/dialogue/dialogue.tscn")
        await get_tree().process_frame
        await get_tree().process_frame
        SaveSystem.load_slot(1)
        StoryRunner.start()

