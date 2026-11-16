extends Node
## 剧本解析器：逐行解析 .story 文本 → 发事件信号

signal say(speaker: String, text: String)
signal bg_changed(key: String)
signal bgm_changed(key: String)
signal sfx_triggered(key: String)
signal portrait_entered(character: String, expression: String, position: String)
signal portrait_exited(character: String)
signal portrait_expression_changed(character: String, expression: String)
signal choice_presented(options: Array)
signal qte_requested(params: Dictionary)
signal story_finished()
signal label_reached(label: String)

var current_file: String = ""
var lines: Array[String] = []
var line_index: int = 0
var labels: Dictionary = {}  # label_name -> line_index
var waiting_choice: bool = false

func load_story(path: String) -> void:
    current_file = path
    lines.clear()
    labels.clear()
    line_index = 0
    waiting_choice = false
    if not FileAccess.file_exists(path):
        push_error("Story file not found: %s" % path)
        return
    var f := FileAccess.open(path, FileAccess.READ)
    var idx := 0
    while not f.eof_reached():
        var raw := f.get_line()
        var stripped := raw.strip_edges()
        if stripped.begins_with("@label "):
            var lbl := stripped.substr(7).strip_edges()
            labels[lbl] = idx
        lines.append(stripped)
        idx += 1

func start() -> void:
    line_index = 0
    _step()

func _step() -> void:
    if waiting_choice:
        return
    if line_index >= lines.size():
        story_finished.emit()
        return
    var line := lines[line_index]
    line_index += 1
    if line.is_empty() or line.begins_with("#"):
        _step()
        return
    if line.begins_with("@"):
        _parse_command(line)
    else:
        _parse_dialogue(line)

func _parse_command(line: String) -> void:
    var parts := line.substr(1).split(" ", false, 1)
    var cmd := parts[0].strip_edges()
    var args := parts[1].strip_edges() if parts.size() > 1 else ""
    match cmd:
        "bg": bg_changed.emit(args); _step()
        "bgm": bgm_changed.emit(args); _step()
        "sfx": sfx_triggered.emit(args); _step()
        "enter":
            var p := args.split(" ", false)
            if p.size() >= 3:
                portrait_entered.emit(p[0], p[1], p[2])
            _step()
        "exit":
            portrait_exited.emit(args)
            _step()
        "expr":
            var p := args.split(" ", false)
            if p.size() >= 2:
                portrait_expression_changed.emit(p[0], p[1])
            _step()
        "choice":
            _parse_choice()
        "flag":
            _parse_flag(args)
            _step()
        "if":
            var target := args.get_slice("->", 1).strip_edges()
            var cond := args.get_slice("->", 0).strip_edges()
            if GameState.evaluate_condition(cond):
                jump_to_label(target)
            else:
                _step()
        "label":
            _step()
        "jump":
            _load_chapter(args)
        "qte":
            _parse_qte(args)
        "goto":
            jump_to_label(args)
        _:
            push_warning("Unknown command: @%s" % cmd)
            _step()

func _parse_dialogue(line: String) -> void:
    var colon := line.find(":")
    if colon > 0:
        var speaker := line.substr(0, colon).strip_edges()
        var text := line.substr(colon + 1).strip_edges()
        say.emit(speaker, text)
    else:
        say.emit("旁白", line)

func _parse_choice() -> void:
    var options: Array = []
    waiting_choice = true
    while line_index < lines.size():
        var l := lines[line_index].strip_edges()
        if l.begins_with("*"):
            var body := l.substr(1).strip_edges()
            var arrow := body.find("->")
            if arrow > 0:
                options.append({
                    "text": body.substr(0, arrow).strip_edges(),
                    "target": body.substr(arrow + 2).strip_edges()
                })
            else:
                options.append({"text": body, "target": ""})
            line_index += 1
        else:
            break
    if options.is_empty():
        waiting_choice = false
        _step()
    else:
        choice_presented.emit(options)

func on_choice_selected(index: int, options: Array) -> void:
    waiting_choice = false
    var target: String = options[index]["target"]
    if not target.is_empty():
        jump_to_label(target)
    else:
        _step()

func _parse_flag(args: String) -> void:
    var p := args.split(" ", false)
    if p.size() >= 3:
        GameState.apply_op(p[0], p[1], GameState._parse_value(p[2]))
    elif p.size() == 2 and p[1] == "=":
        GameState.set_var(p[0], null)

func _parse_qte(args: String) -> void:
    var params := {}
    for part in args.split(" ", false):
        var kv := part.split("=", false, 1)
        if kv.size() == 2:
            params[kv[0]] = kv[1]
    qte_requested.emit(params)

func jump_to_label(label: String) -> void:
    if labels.has(label):
        line_index = labels[label] + 1
        _step()
    else:
        push_warning("Label not found: %s" % label)
        _step()

func _load_chapter(chapter: String) -> void:
    var path := "res://story/chapters/%s.txt" % chapter
    if FileAccess.file_exists(path):
        load_story(path)
        start()
    else:
        push_warning("Chapter not found: %s" % path)
        story_finished.emit()

func advance() -> void:
    if not waiting_choice:
        _step()
