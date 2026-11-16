extends SceneTree
## Load an experimental 4x2 green-background sheet in the real lab scene.
## This checks Godot playback and captures frames, not artistic acceptance.

func _initialize() -> void:
    call_deferred("_run")

func _align_frame(sprite: AnimatedSprite2D, bounds: Array[Rect2i]) -> void:
    var box: Rect2i = bounds[sprite.frame]
    sprite.offset = Vector2(-(box.position.x + box.size.x * 0.5), -box.end.y)

func _run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() < 2:
        push_error("Expected sprite sheet and output directory")
        quit(2)
        return
    var sheet := Image.new()
    if sheet.load(args[0]) != OK or sheet.get_width() < 4 or sheet.get_height() < 2:
        push_error("Missing sheet or image too small for 4x2")
        quit(2)
        return
    var texture := ImageTexture.create_from_image(sheet)
    var frames := SpriteFrames.new()
    frames.add_animation("experiment")
    frames.set_animation_speed("experiment", 8.0)
    frames.set_animation_loop("experiment", true)
    var bounds: Array[Rect2i] = []
    for i in range(8):
        # Divide on integer boundaries even if the generated sheet is not
        # exactly divisible by 4x2. Individual cells may differ by one pixel.
        var col := i % 4
        var row := i / 4
        var origin := Vector2i(int(floor(col * sheet.get_width() / 4.0)), int(floor(row * sheet.get_height() / 2.0)))
        var cell_w := int(floor((col + 1) * sheet.get_width() / 4.0)) - origin.x
        var cell_h := int(floor((row + 1) * sheet.get_height() / 2.0)) - origin.y
        var atlas := AtlasTexture.new()
        atlas.atlas = texture
        atlas.region = Rect2(origin.x, origin.y, cell_w, cell_h)
        frames.add_frame("experiment", atlas)
        var left := cell_w
        var top := cell_h
        var right := -1
        var bottom := -1
        for y in range(cell_h):
            for x in range(cell_w):
                var c := sheet.get_pixel(origin.x + x, origin.y + y)
                if c.a > 0.1 and not (c.g > 0.7 and c.g > c.r * 1.4 and c.g > c.b * 1.4):
                    left = mini(left, x)
                    top = mini(top, y)
                    right = maxi(right, x)
                    bottom = maxi(bottom, y)
        if bottom < top:
            push_error("Empty frame %d" % i)
            quit(2)
            return
        bounds.append(Rect2i(left, top, right-left+1, bottom-top+1))
    var stage = load("res://scenes/explore/lab_prototype.tscn").instantiate()
    root.add_child(stage)
    await process_frame
    stage.player_grid = Vector2i(20, 14)
    stage.player.position = stage._cell_pos(stage.player_grid)
    stage.player.visible = false
    stage.camera.position_smoothing_enabled = false
    stage.camera.zoom = Vector2.ONE
    stage.camera.reset_smoothing()
    stage.top_label.hide()
    var sprite := AnimatedSprite2D.new()
    sprite.centered = false
    sprite.sprite_frames = frames
    sprite.material = stage.player.material.duplicate()
    # Use the existing green-key shader without applying old asset-specific color correction.
    var material := sprite.material as ShaderMaterial
    material.set_shader_parameter("color_gain", Vector3.ONE)
    material.set_shader_parameter("color_bias", Vector3.ZERO)
    material.set_shader_parameter("shadow_bias", Vector3.ZERO)
    sprite.scale = Vector2.ONE * (158.0 / float(bounds[0].size.y))
    sprite.position = stage.player.position + Vector2(0, 24.745)
    stage.world.add_child(sprite)
    sprite.frame_changed.connect(_align_frame.bind(sprite, bounds))
    _align_frame(sprite, bounds)
    sprite.play("experiment")
    await create_timer(0.35).timeout
    var advanced := sprite.frame
    if advanced == 0:
        push_error("AnimatedSprite2D did not advance")
        quit(3)
        return
    sprite.pause()
    DirAccess.make_dir_recursive_absolute(args[1])
    for i in range(8):
        sprite.frame = i
        _align_frame(sprite, bounds)
        await RenderingServer.frame_post_draw
        await RenderingServer.frame_post_draw
        var error := root.get_texture().get_image().save_png(args[1].path_join("frame-%02d.png" % i))
        if error != OK:
            push_error("Frame capture failed: %s" % error)
            quit(4)
            return
    print("GODOT_MOTION_TEST_OK frames=8 advanced=", advanced, " sheet=", sheet.get_size(), " bounds=", bounds)
    quit()
