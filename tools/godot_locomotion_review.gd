extends SceneTree
## Capture the actual scene's candidate walk/run frames at the normal camera.

func _initialize() -> void:
    call_deferred("_run")

func _run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.is_empty():
        quit(2)
        return
    var target := args[0]
    DirAccess.make_dir_recursive_absolute(target)
    var stage = load("res://scenes/explore/lab_prototype.tscn").instantiate()
    root.add_child(stage)
    await process_frame
    stage.player_grid = Vector2i(20, 14)
    stage.player.position = stage._cell_pos(stage.player_grid)
    stage.camera.position_smoothing_enabled = false
    stage.camera.zoom = Vector2.ONE
    stage.camera.reset_smoothing()
    stage.top_label.hide()
    for action in ["walk", "run"]:
        for dir in ["down", "left", "right", "up"]:
            if action == "walk":
                stage.character_motion.walk(dir)
            else:
                stage.character_motion.run(dir)
            stage.player.pause()
            for i in range(stage.player.sprite_frames.get_frame_count(action + "_" + dir)):
                stage.player.frame = i
                stage._align_player_frame()
                await RenderingServer.frame_post_draw
                await RenderingServer.frame_post_draw
                var file := target.path_join("%s-%s-%d.png" % [action, dir, i])
                if root.get_texture().get_image().save_png(file) != OK:
                    quit(3)
                    return
    print("LOCOMOTION_CAPTURE_OK all current walk/run frames")
    quit()
