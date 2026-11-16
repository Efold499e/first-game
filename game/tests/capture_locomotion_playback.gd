extends SceneTree
## Automated input and real scene capture, for visual review rather than acceptance.

func _initialize() -> void:
    call_deferred("capture")

func capture() -> void:
    var lab = load("res://scenes/explore/lab_prototype.tscn").instantiate()
    root.add_child(lab)
    await process_frame
    var start := Vector2i(-1, -1)
    for y in range(5, lab.HEIGHT - 1):
        for x in range(1, lab.WIDTH - 20):
            var clear := true
            for offset in range(19):
                if lab.blocked.has(Vector2i(x + offset, y)):
                    clear = false
                    break
            if clear:
                start = Vector2i(x, y)
                break
        if start.x >= 0:
            break
    if start.x < 0:
        printerr("No clear capture route")
        quit(2)
        return
    lab.player_grid = start
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.camera.position_smoothing_enabled = false
    lab.camera.zoom = Vector2(2.0, 2.0)
    lab.camera.reset_smoothing()
    var output := ProjectSettings.globalize_path("res://../output/video/locomotion-timing-review")
    DirAccess.make_dir_recursive_absolute(output)
    for frame in range(75):
        if frame == 5:
            Input.action_press("ui_right")
        if frame == 20:
            Input.action_press("run")
        if frame == 52:
            Input.action_release("run")
        if frame == 65:
            Input.action_release("ui_right")
        await process_frame
        await RenderingServer.frame_post_draw
        var shot := root.get_texture().get_image()
        shot.resize(640, 360, Image.INTERPOLATE_LANCZOS)
        var filename := output.path_join("frame-%03d.png" % frame)
        if shot.save_png(filename) != OK:
            quit(1)
            return
    Input.action_release("run")
    Input.action_release("ui_right")
    print("LOCOMOTION_PLAYBACK_CAPTURE_OK frames=75 automated_input=true route=", start)
    quit()
