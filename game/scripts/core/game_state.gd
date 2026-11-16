extends Node
## 全局状态：变量、旗标、信任值、章节进度

var variables: Dictionary = {}
var chapter_index: int = 0
var story_position: Dictionary = {}
var came_from_explore: bool = false  # {file: String, line: int}

func _ready() -> void:
    reset()

func reset() -> void:
    variables.clear()
    came_from_explore = false
    chapter_index = 0
    story_position.clear()
    load_defaults()

func load_defaults() -> void:
    var path := "res://story/defaults.txt"
    if not FileAccess.file_exists(path):
        return
    var f := FileAccess.open(path, FileAccess.READ)
    while not f.eof_reached():
        var line := f.get_line().strip_edges()
        if line.is_empty() or line.begins_with("#"):
            continue
        var parts := line.split("=", false, 1)
        if parts.size() == 2:
            var key := parts[0].strip_edges()
            var val: Variant = parts[1].strip_edges()
            # 类型推断
            if val.is_valid_int():
                variables[key] = int(val)
            elif val.is_valid_float():
                variables[key] = float(val)
            elif val == "true":
                variables[key] = true
            elif val == "false":
                variables[key] = false
            else:
                variables[key] = val

func get_var(key: String, fallback: Variant = null) -> Variant:
    return variables.get(key, fallback)

func set_var(key: String, value: Variant) -> void:
    variables[key] = value

func apply_op(key: String, op: String, value: Variant) -> void:
    var cur: Variant = variables.get(key, 0)
    match op:
        "+=": variables[key] = _num(cur) + _num(value)
        "-=": variables[key] = _num(cur) - _num(value)
        "=": variables[key] = value
        _: push_warning("Unknown op: %s" % op)

func _num(v: Variant) -> float:
    return float(v) if v is int or v is float else 0.0

func evaluate_condition(expr: String) -> bool:
    ## 简化条件： key op value（支持 >= <= == != > <）
    var ops := [">=", "<=", "==", "!=", ">", "<"]
    for op in ops:
        var idx := expr.find(op)
        if idx >= 0:
            var key := expr.substr(0, idx).strip_edges()
            var val_str := expr.substr(idx + op.length()).strip_edges()
            var left: Variant = variables.get(key, 0)
            var right: Variant = _parse_value(val_str)
            match op:
                ">=": return _num(left) >= _num(right)
                "<=": return _num(left) <= _num(right)
                "==": return left == right
                "!=": return left != right
                ">": return _num(left) > _num(right)
                "<": return _num(left) < _num(right)
    return false

func _parse_value(s: String) -> Variant:
    if s.is_valid_int(): return int(s)
    if s.is_valid_float(): return float(s)
    if s == "true": return true
    if s == "false": return false
    return s

