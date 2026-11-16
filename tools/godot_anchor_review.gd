extends SceneTree
## Standalone visual test: existing lab sprite and a candidate at the same
## rendered height, without changing the game scene or candidate source.

func _initialize() -> void:
    call_deferred("_run")

func _run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() < 2:
        push_error("Expected candidate PNG and output PNG paths")
        quit(2)
        return
    var pic := Image.new()
    var status := pic.load(args[0])
    if status != OK:
        push_error("Candidate image failed to load: %s" % status)
        quit(2)
        return
    var min_x := pic.get_width()
    var min_y := pic.get_height()
    var max_x := -1
    var max_y := -1
    for y in pic.get_height():
        for x in pic.get_width():
            if pic.get_pixel(x, y).a > 0.1:
                min_x = mini(min_x, x)
                min_y = mini(min_y, y)
                max_x = maxi(max_x, x)
                max_y = maxi(max_y, y)
    if max_y < min_y:
        push_error("No visible character pixels found")
        quit(2)
        return
    var stage = load("res://scenes/explore/lab_prototype.tscn").instantiate()
    root.add_child(stage)
    await process_frame
    stage.player_grid = Vector2i(20, 14)
    stage.player.position = stage._cell_pos(stage.player_grid)
    stage.character_motion.walk("left")
    stage.player.pause()
    stage.player.frame = 0
    stage._align_player_frame()
    stage.camera.position_smoothing_enabled = false
    stage.camera.zoom = Vector2.ONE
    stage.camera.reset_smoothing()
    stage.top_label.hide()
    var candidate := Sprite2D.new()
    candidate.texture = ImageTexture.create_from_image(pic)
    candidate.centered = false
    candidate.offset = Vector2(-(min_x + max_x + 1) * 0.5, -(max_y + 1))
    var scale_factor := 158.0 / float(max_y - min_y + 1)
    candidate.scale = Vector2.ONE * scale_factor
    # Existing walk-left frame 0: visible source bottom y=677 (exclusive),
    # centered texture 724/2, sprite offset -214, scale .245.
    # Align candidate's visible bottom to that actual rendered foot, rather
    # than assuming the player's node origin is already at the ground.
    var old_foot_offset := (677.0 - 362.0 - 214.0) * 0.245
    candidate.position = stage.player.position + Vector2(150, old_foot_offset)
    stage.world.add_child(candidate)
    await RenderingServer.frame_post_draw
    await RenderingServer.frame_post_draw
    var result := root.get_texture().get_image().save_png(args[1])
    if result != OK:
        push_error("Could not save screenshot: %s" % result)
        quit(2)
        return
    print("ANCHOR_REVIEW_OK bounds=", Rect2i(min_x, min_y, max_x-min_x+1, max_y-min_y+1), " scale=", scale_factor, " target_world_height=158 old_foot_offset=", old_foot_offset)
    quit()
