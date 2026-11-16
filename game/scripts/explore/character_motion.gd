extends Node
## Short procedural motions for the prototype. The underlying walk drawings remain placeholders.
var sprite: AnimatedSprite2D
var base_scale := Vector2(0.48, 0.48)
var motion: Tween
var state := ""
var direction := "down"
var walk_scale := 0.48
var run_scale := 0.48
var run_scales := {}

func setup(target: AnimatedSprite2D) -> void:
    sprite = target
    sprite.animation_finished.connect(_on_animation_finished)

func _clear_motion() -> void:
    if motion and motion.is_valid():
        motion.kill()
    sprite.scale = base_scale
    sprite.rotation = 0.0

func _cycle_phase() -> float:
    var name := String(sprite.animation)
    var count := sprite.sprite_frames.get_frame_count(name)
    var total := 0.0
    var elapsed := 0.0
    for i in range(count):
        var duration := sprite.sprite_frames.get_frame_duration(name, i)
        total += duration
        if i < sprite.frame:
            elapsed += duration
        elif i == sprite.frame:
            elapsed += duration * sprite.frame_progress
    return elapsed / total if total > 0.0 else 0.0

func _restore_cycle(phase: float) -> void:
    var name := String(sprite.animation)
    var count := sprite.sprite_frames.get_frame_count(name)
    var total := 0.0
    for i in range(count):
        total += sprite.sprite_frames.get_frame_duration(name, i)
    var remaining := clampf(phase, 0.0, 0.999999) * total
    for i in range(count):
        var duration := sprite.sprite_frames.get_frame_duration(name, i)
        if remaining < duration:
            sprite.set_frame_and_progress(i, remaining / duration)
            return
        remaining -= duration

func idle(facing: String) -> void:
    if state == "idle" and direction == facing and motion and motion.is_valid():
        return
    _clear_motion()
    direction = facing
    state = "idle"
    sprite.play("idle_" + facing)
    var idle_scale := Vector2(0.33, 0.33) if facing == "down" else base_scale
    sprite.scale = idle_scale
    # Quiet breathing, anchored at the sprite's foot position.
    motion = create_tween().set_loops()
    motion.tween_property(sprite, "scale", idle_scale * Vector2(1.0, 1.018), 1.8).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
    motion.tween_property(sprite, "scale", idle_scale, 1.8).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)

func walk(facing: String) -> void:
    if state == "walk" and direction == facing and sprite.is_playing():
        return
    var keep_phase := state == "run" and direction == facing
    var phase := _cycle_phase() if keep_phase else 0.0
    _clear_motion()
    direction = facing
    state = "walk"
    sprite.scale = Vector2.ONE * walk_scale
    sprite.play("walk_" + facing)
    if keep_phase:
        _restore_cycle(phase)

func run(facing: String) -> void:
    if state == "run" and direction == facing and sprite.is_playing():
        return
    var keep_phase := state == "walk" and direction == facing
    var phase := _cycle_phase() if keep_phase else 0.0
    _clear_motion()
    direction = facing
    state = "run"
    sprite.scale = Vector2.ONE * float(run_scales.get(facing, run_scale))
    sprite.play("run_" + facing)
    if keep_phase:
        _restore_cycle(phase)

func investigate(facing: String) -> void:
    _clear_motion()
    direction = facing
    state = "investigate"
    if sprite.sprite_frames.has_animation("investigate_" + facing):
        sprite.scale = Vector2(0.33, 0.33) if facing == "down" else (Vector2(0.27, 0.27) if facing == "up" else base_scale)
        sprite.play("investigate_" + facing)
        return
    sprite.play("idle_" + facing)
    # A small lean is only an interim gesture, not a replacement for drawn reach frames.
    var lean := -0.07 if facing == "left" else 0.07
    if facing == "up" or facing == "down":
        lean = 0.0
    motion = create_tween()
    motion.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
    motion.tween_property(sprite, "rotation", lean, 0.18)
    motion.tween_property(sprite, "scale", base_scale * Vector2(1.0, 0.97), 0.12)
    motion.tween_interval(0.12)
    motion.tween_property(sprite, "scale", base_scale, 0.16)
    motion.parallel().tween_property(sprite, "rotation", 0.0, 0.16)
    motion.tween_callback(func(): idle(direction))

func _on_animation_finished() -> void:
    if state == "investigate" and String(sprite.animation).begins_with("investigate_"):
        idle(direction)
