extends SceneTree

var failures: Array[String] = []
var observed_frames: Array[int] = []

func capture_frame(sprite: AnimatedSprite2D) -> void:
    if String(sprite.animation).begins_with("walk_") and not observed_frames.has(sprite.frame):
        observed_frames.append(sprite.frame)

func check(condition: bool, message: String) -> void:
    if not condition:
        failures.append(message)
        printerr("FAIL: ", message)
    else:
        print("PASS: ", message)

func reachable(lab, start: Vector2i) -> Dictionary:
    var visited := {start: true}
    var pending: Array[Vector2i] = [start]
    var index := 0
    while index < pending.size():
        var current := pending[index]
        index += 1
        for direction in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
            var next: Vector2i = current + direction
            if next.x < 0 or next.y < 0 or next.x >= lab.WIDTH or next.y >= lab.HEIGHT:
                continue
            if not visited.has(next) and not lab.blocked.has(next):
                visited[next] = true
                pending.append(next)
    return visited

func _initialize() -> void:
    call_deferred("run_checks")

func run_checks() -> void:
    var scene: PackedScene = load("res://scenes/explore/lab_prototype.tscn")
    var lab = scene.instantiate()
    root.add_child(lab)
    await process_frame
    check(lab.blocked.has(Vector2i(0, 5)), "边界阻止穿墙")
    check(lab.blocked.has(Vector2i(33, 2)), "服务器占据碰撞格")
    check(not lab.blocked.has(Vector2i(20, 14)), "两区中央通道畅通")
    check(lab.interactions.has(Vector2i(39, 4)), "正门可以从左侧调查")
    check(lab.interactions.has(Vector2i(39, 25)), "后门可以从左侧调查")
    check(lab.interactions.has(Vector2i(39, 5)) and lab.interactions.has(Vector2i(39, 26)), "两处门洞的两格都可调查")
    check(lab.blocked.has(Vector2i(39, 5)) and lab.blocked.has(Vector2i(39, 26)), "门洞在连接其他地图前仍是边界")
    check(lab.interactions.has(Vector2i(33, 2)), "服务器存在互动")
    check(lab.interactions.has(Vector2i(3, 11)), "焊台存在互动")
    check(lab.interactions.has(Vector2i(8, 4)), "普通零件盒存在互动")
    check(lab.blocked.has(Vector2i(17, 19)), "椅子具有碰撞")
    lab._toggle_overview()
    check(lab.overview and lab.overview_camera.is_current(), "F1 全图相机可用")
    lab._teleport_from_overview(Vector2(20.5 * lab.CELL, 20.5 * lab.CELL))
    check(lab.player_grid == Vector2i(20, 20), "全图可前往空地")
    lab._teleport_from_overview(Vector2(33.5 * lab.CELL, 2.5 * lab.CELL))
    check(lab.player_grid == Vector2i(20, 20), "全图不能传送进障碍")
    lab._toggle_overview()
    check(not lab.overview and lab.camera.is_current(), "退出全图后恢复行走相机")
    var accessible := reachable(lab, lab.player_grid)
    check(accessible.has(Vector2i(20, 22)), "从入口可走到工位区")
    check(accessible.has(Vector2i(32, 2)), "从入口可走到服务器旁")
    check(accessible.has(Vector2i(38, 4)) and accessible.has(Vector2i(38, 25)), "正门和后门旁都可以到达")
    check(lab.FACE["right"] == Vector2i.RIGHT and lab.FACE["up"] == Vector2i.UP, "面向方向映射")
    lab.player_grid = Vector2i(32, 2)
    lab.facing = "right"
    var interact := InputEventKey.new()
    interact.physical_keycode = KEY_Z
    interact.pressed = true
    lab._unhandled_input(interact)
    check(lab.dialogue_open, "面向服务器按 Z 打开对话")
    check("服务器" in lab.dialogue_label.text, "服务器对话内容正确")
    lab._unhandled_input(interact)
    check(not lab.dialogue_open, "再次按 Z 关闭对话")
    lab.player_grid = Vector2i(38, 4)
    lab.facing = "right"
    lab._unhandled_input(interact)
    check(lab.main_door_open and lab.dialogue_open, "正门调查后显示半开状态")
    lab._unhandled_input(interact)
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.facing = "down"
    lab._move_to(Vector2i(20, 15))
    await create_timer(0.6).timeout
    check(lab.player_grid == Vector2i(20, 15) and not lab.moving, "角色移动并完成位置更新")
    check(lab.camera.limit_right == lab.WIDTH * lab.CELL and lab.camera.limit_bottom == lab.HEIGHT * lab.CELL, "相机限制在地图范围")
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.player.frame_changed.connect(capture_frame.bind(lab.player))
    Input.action_press("ui_right")
    await create_timer(0.7).timeout
    Input.action_release("ui_right")
    await create_timer(0.5).timeout
    check(lab.player_grid.x > 20 and lab.facing == "right", "方向键驱动连续移动并更新朝向")
    check(observed_frames.size() >= 3, "连续行走时动画帧不会每格重置")
    lab.player_grid = Vector2i(38, 4)
    lab.player.position = lab._cell_pos(lab.player_grid)
    Input.action_press("ui_right")
    await create_timer(0.2).timeout
    Input.action_release("ui_right")
    check(lab.player_grid == Vector2i(38, 4), "面向墙持续移动不会穿过边界")
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.facing = "down"
    lab._move_to(Vector2i(20, 15))
    lab._toggle_overview()
    await create_timer(0.7).timeout
    check(lab.overview and not lab.overview_pending, "移动中请求全图会在步伐结束后打开")
    lab._toggle_overview()
    lab.character_motion.investigate("left")
    check(lab.character_motion.state == "investigate", "调查时进入动作状态")
    await create_timer(0.8).timeout
    check(lab.character_motion.state == "idle" and lab.player.animation == "idle_left", "调查动作结束后恢复面向和待机")
    check(lab.player.sprite_frames.get_frame_count("idle_down") == 3, "正面待机包含眨眼序列")
    lab.character_motion.investigate("down")
    check(lab.player.animation == "investigate_down", "面向下调查使用逐帧动作")
    await create_timer(0.8).timeout
    check(lab.character_motion.state == "idle" and lab.player.animation == "idle_down", "逐帧调查结束后恢复待机")
    lab.character_motion.investigate("up")
    check(lab.player.animation == "investigate_up", "背向调查使用逐帧动作")
    await create_timer(0.8).timeout
    check(lab.character_motion.state == "idle" and lab.player.animation == "idle_up", "背向逐帧调查结束恢复待机")
    lab.character_motion.investigate("left")
    check(lab.player.animation == "investigate_left", "左向调查使用逐帧动作")
    await create_timer(0.8).timeout
    check(lab.character_motion.state == "idle" and lab.player.animation == "idle_left", "左向逐帧调查结束恢复待机")
    lab.character_motion.investigate("right")
    check(lab.player.animation == "investigate_right", "右向调查使用逐帧动作")
    await create_timer(0.8).timeout
    check(lab.character_motion.state == "idle" and lab.player.animation == "idle_right", "右向逐帧调查结束恢复待机")
    lab.character_motion.investigate("right")
    lab.character_motion.walk("up")
    check(lab.character_motion.state == "walk" and lab.player.animation == "walk_up", "行走可中断调查动作")
    await create_timer(0.8).timeout
    check(lab.character_motion.state == "walk" and lab.player.animation == "walk_up", "已取消的调查不会覆盖后续动作")
    lab.character_motion.idle("up")
    check(is_zero_approx(lab.player.rotation), "切回待机时复位倾斜")
    lab.character_motion.walk("left")
    check(lab.player.sprite_frames.get_frame_count("walk_left") == 4 and is_equal_approx(lab.player.scale.x, 0.48), "左向行走使用新动作及正确缩放")
    lab.character_motion.idle("left")
    check(is_equal_approx(lab.player.scale.x, 0.48), "左向行走结束恢复待机比例")
    lab.character_motion.walk("right")
    check(lab.player.sprite_frames.get_frame_count("walk_right") == 4 and is_equal_approx(lab.player.scale.x, 0.48), "右向行走使用独立动作及正确缩放")
    lab.character_motion.idle("right")
    check(is_equal_approx(lab.player.scale.x, 0.48), "右向行走结束恢复待机比例")
    lab.character_motion.walk("left")
    lab.player.set_frame_and_progress(2, 0.35)
    var phase_before: float = lab.character_motion._cycle_phase()
    lab.character_motion.run("left")
    check(absf(lab.character_motion._cycle_phase() - phase_before) < 0.001, "同方向切换跑步保留循环相位")
    lab.character_motion.walk("left")
    check(absf(lab.character_motion._cycle_phase() - phase_before) < 0.001, "同方向从跑步切回行走保留循环相位")
    lab.character_motion.idle("left")
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.step_run = 0
    lab.movement_direction = ""
    Input.action_press("ui_right")
    await create_timer(0.04).timeout
    check(lab.moving and is_equal_approx(lab.current_step_time, lab.STEP_TIME * 1.5), "水平起步使用较慢速度")
    var start_x: float = lab.player.position.x
    var start_animation_speed: float = lab.player.speed_scale
    await create_timer(0.07).timeout
    var mid_x: float = lab.player.position.x
    await create_timer(0.07).timeout
    var later_x: float = lab.player.position.x
    check(later_x - mid_x > mid_x - start_x, "起步阶段实际位移逐渐增加")
    check(lab.player.speed_scale > start_animation_speed, "起步时动画速度跟随移动加快")
    await create_timer(0.65).timeout
    check(lab.step_run >= 2 and lab.current_step_time <= lab.STEP_TIME, "连续行走逐步加速")
    await create_timer(0.12).timeout
    check(is_equal_approx(lab.current_step_time, lab.STEP_TIME), "连续行走达到稳定速度")
    Input.action_release("ui_right")
    await create_timer(0.04).timeout
    check(lab.moving and lab.release_slowed, "松键时当前格内减速")
    var release_x: float = lab.player.position.x
    var release_animation_speed: float = lab.player.speed_scale
    await create_timer(0.05).timeout
    var coast_x: float = lab.player.position.x
    await create_timer(0.05).timeout
    var settle_x: float = lab.player.position.x
    check(settle_x - coast_x < coast_x - release_x, "松键后实际位移逐渐减小")
    check(lab.player.speed_scale < release_animation_speed, "松键时动画速度跟随移动减慢")
    await create_timer(0.5).timeout
    var stopped_position: Vector2 = lab.player.position
    check(not lab.moving and stopped_position.distance_to(lab._cell_pos(lab.player_grid)) < 0.01, "减速后停在当前网格")
    await create_timer(0.2).timeout
    check(lab.player.position.distance_to(stopped_position) < 0.01, "停稳后不会继续滑动")
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.step_run = 0
    lab.movement_direction = ""
    Input.action_press("ui_left")
    await create_timer(0.04).timeout
    Input.action_release("ui_left")
    await create_timer(0.5).timeout
    check(not lab.moving and lab.player_grid == Vector2i(19, 14), "水平短按只前进一步并停稳")
    check(lab.player.position.distance_to(lab._cell_pos(lab.player_grid)) < 0.01, "短按减速后准确落格")
    for direction in ["down", "left", "right", "up"]:
        check(lab.player.sprite_frames.get_frame_count("run_" + direction) == 8, "跑步有八帧四向素材：" + direction)
        lab.character_motion.run(direction)
        for frame in range(8):
            lab.player.frame = frame
            lab._align_player_frame()
            var spec: Dictionary = lab.locomotion_data["run"]["directions"][direction][frame]
            var region: Array = spec["region"]
            var lowest: float = (float(spec["bottom"]) - float(region[3]) / 2.0 + lab.player.offset.y) * lab.player.scale.y
            check(absf(lowest - 25.0) <= 2.0, "跑步最低可见轮廓靠近基线：%s 帧 %d" % [direction, frame])
    var shift := InputEventKey.new()
    shift.physical_keycode = KEY_SHIFT
    check(InputMap.event_is_action(shift, "run"), "Shift 映射到跑步")
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.step_run = 0
    lab.movement_direction = ""
    Input.action_press("run")
    Input.action_press("ui_right")
    await create_timer(0.40).timeout
    check(lab.character_motion.state == "run" and lab.player.animation == "run_right", "按住 Shift 和方向键播放跑姿")
    check(is_equal_approx(lab.current_step_time, lab.RUN_STEP_TIME), "持续跑步比行走更快")
    Input.action_release("run")
    await create_timer(0.35).timeout
    check(lab.character_motion.state == "walk" and lab.player.animation == "walk_right", "松开 Shift 后回到行走")
    Input.action_release("ui_right")
    await create_timer(0.5).timeout
    check(not lab.moving and lab.character_motion.state == "idle", "跑步停止后回到待机并落格")
    lab.player_grid = Vector2i(38, 4)
    lab.player.position = lab._cell_pos(lab.player_grid)
    Input.action_press("run")
    Input.action_press("ui_right")
    await create_timer(0.18).timeout
    Input.action_release("run")
    Input.action_release("ui_right")
    check(lab.player_grid == Vector2i(38, 4) and not lab.moving, "跑步撞墙不穿越障碍")
    lab.blocked.clear()
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.step_run = 0
    lab.movement_direction = ""
    Input.action_press("ui_right")
    await create_timer(0.08).timeout
    Input.action_press("run")
    await create_timer(0.06).timeout
    check(lab.moving and lab.character_motion.state == "run", "移动中按 Shift 不必等待走完整格")
    Input.action_release("run")
    await create_timer(0.06).timeout
    check(lab.moving and lab.character_motion.state == "walk", "移动中松开 Shift 立即恢复行走")
    Input.action_release("ui_right")
    await create_timer(0.8).timeout
    check(not lab.moving and lab.player.position.distance_to(lab._cell_pos(lab.player_grid)) < 0.01, "格中切换模式后正常落格")
    for direction in ["down", "left", "right", "up"]:
        lab.player_grid = Vector2i(20, 14)
        lab.player.position = lab._cell_pos(lab.player_grid)
        lab.step_run = 0
        lab.movement_direction = ""
        Input.action_press("ui_" + direction)
        await create_timer(0.12).timeout
        check(lab.character_motion.state == "walk" and lab.player.animation == "walk_" + direction, "行走输入与朝向：" + direction)
        Input.action_press("run")
        await create_timer(0.9).timeout
        check(lab.character_motion.state == "run" and lab.player.animation == "run_" + direction, "跑步输入与朝向：" + direction)
        Input.action_release("run")
        await create_timer(0.3).timeout
        check(lab.character_motion.state == "walk", "松开跑步恢复行走：" + direction)
        Input.action_release("ui_" + direction)
        await create_timer(0.8).timeout
        check(not lab.moving and lab.character_motion.state == "idle", "停止后落格并待机：" + direction)
    print("LAB_TEST_RESULT failures=", failures.size())
    quit(0 if failures.is_empty() else 1)
