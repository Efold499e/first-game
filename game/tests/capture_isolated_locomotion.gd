extends SceneTree

func _initialize() -> void:
    call_deferred("capture")

func capture() -> void:
    var lab = load("res://scenes/explore/lab_prototype.tscn").instantiate()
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
    lab.camera.position_smoothing_enabled = false
    lab.camera.zoom = Vector2(2, 2)
    var output := ProjectSettings.globalize_path("res://../output/isolated-locomotion")
    DirAccess.make_dir_recursive_absolute(output)
    for direction in ["down", "left", "right", "up"]:
        var folder := output.path_join(direction)
        DirAccess.make_dir_recursive_absolute(folder)
        lab.player_grid = Vector2i(20, 14)
        lab.player.position = lab._cell_pos(lab.player_grid)
        lab.facing = direction
        lab.character_motion.idle(direction)
        lab.camera.reset_smoothing()
        for frame in range(105):
            if frame == 10:
                Input.action_press("ui_" + direction)
            if frame == 40:
                Input.action_press("run")
            if frame == 75:
                Input.action_release("run")
            if frame == 90:
                Input.action_release("ui_" + direction)
            await process_frame
            await RenderingServer.frame_post_draw
            var image := root.get_texture().get_image()
            image.resize(640, 360, Image.INTERPOLATE_LANCZOS)
            if image.save_png(folder.path_join("frame-%03d.png" % frame)) != OK:
                quit(1)
                return
        Input.action_release("run")
        Input.action_release("ui_" + direction)
        while lab.moving:
            await process_frame
    print("ISOLATED_LOCOMOTION_CAPTURE_OK directions=4 frames=420")
    quit()
