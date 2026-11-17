extends "res://scripts/explore/character_motion.gd"
## Test-only version of the production motion adapter. Preserve inherited
## walk/run cycle-phase handling; the new artwork has one common scale and
## provides its own idle frames, rather than the old candidate's scale tween.

func idle(facing: String) -> void:
    if state == "idle" and direction == facing and sprite.is_playing():
        return
    _clear_motion()
    direction = facing
    state = "idle"
    sprite.scale = base_scale
    sprite.play("idle_" + facing)

func investigate(facing: String) -> void:
    # Investigate is outside the requested movement asset scope.
    idle(facing)
