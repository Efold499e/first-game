extends Node
## JSON 存档系统

const SAVE_DIR := "user://saves/"
const SLOT_COUNT := 6

func _ready() -> void:
    DirAccess.make_dir_recursive_absolute(SAVE_DIR)

func save_slot(slot: int) -> void:
    var data := {
        "version": 1,
        "timestamp": Time.get_datetime_string_from_system(),
        "chapter": StoryRunner.current_file,
        "line": StoryRunner.line_index,
        "variables": GameState.variables,
    }
    var path := SAVE_DIR + "save_%d.json" % slot
    var f := FileAccess.open(path, FileAccess.WRITE)
    f.store_string(JSON.stringify(data, "\t"))
    f.close()

func load_slot(slot: int) -> bool:
    var path := SAVE_DIR + "save_%d.json" % slot
    if not FileAccess.file_exists(path):
        return false
    var f := FileAccess.open(path, FileAccess.READ)
    var data: Dictionary = JSON.parse_string(f.get_as_text())
    f.close()
    if data == null:
        return false
    GameState.variables = data.get("variables", {})
    var chapter: String = data.get("chapter", "")
    var line: int = data.get("line", 0)
    if not chapter.is_empty():
        StoryRunner.load_story(chapter)
        StoryRunner.line_index = line
    return true

func has_save(slot: int) -> bool:
    return FileAccess.file_exists(SAVE_DIR + "save_%d.json" % slot)

func get_save_info(slot: int) -> Dictionary:
    var path := SAVE_DIR + "save_%d.json" % slot
    if not FileAccess.file_exists(path):
        return {}
    var f := FileAccess.open(path, FileAccess.READ)
    var data: Dictionary = JSON.parse_string(f.get_as_text())
    f.close()
    return data if data != null else {}
