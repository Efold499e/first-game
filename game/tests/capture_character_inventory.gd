extends SceneTree
## Capture every actually used frame with the same camera, background and shader.
func _initialize() -> void:
    call_deferred("capture")

func capture() -> void:
    var lab = load("res://scenes/explore/lab_prototype.tscn").instantiate()
    root.add_child(lab)
    await process_frame
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    for child in lab.world.get_children():
        if child != lab.player and child is CanvasItem:
            child.hide()
    lab.audit_blank = true
    lab.queue_redraw()
    for child in lab.get_children():
        if child is CanvasLayer:
            child.hide()
    lab.camera.position_smoothing_enabled = false
    lab.camera.limit_left = -100000
    lab.camera.limit_top = -100000
    lab.camera.limit_right = 100000
    lab.camera.limit_bottom = 100000
    lab.camera.zoom = Vector2(2, 2)
    lab.camera.reset_smoothing()
    var output := ProjectSettings.globalize_path("res://../output/character-audit")
    DirAccess.make_dir_recursive_absolute(output)
    var inventory := []
    for direction in ["down", "left", "right", "up"]:
        for action in ["idle", "walk", "run", "investigate"]:
            lab.character_motion.call(action, direction)
            if lab.character_motion.motion and lab.character_motion.motion.is_valid():
                lab.character_motion.motion.kill()
            lab.player.pause()
            var anim: String = action + "_" + direction
            for frame in range(lab.player.sprite_frames.get_frame_count(anim)):
                lab.player.frame = frame
                lab._align_player_frame()
                await RenderingServer.frame_post_draw
                var filename := "%s-%d.png" % [anim, frame]
                if root.get_texture().get_image().save_png(output.path_join(filename)) != OK:
                    quit(1)
                    return
                inventory.append({"animation": anim, "frame": frame, "scale": lab.player.scale.x, "image": filename})
    var file := FileAccess.open(output.path_join("inventory.json"), FileAccess.WRITE)
    file.store_string(JSON.stringify(inventory, "  "))
    print("CHARACTER_INVENTORY_OK frames=", inventory.size())
    quit()
