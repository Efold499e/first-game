@echo off
setlocal
set "GodotPath=D:\Tools\Godot\godot.exe"
if not exist "%GodotPath%" set "GodotPath=D:\Tools\Godot\godot_console.exe"
start "" "%GodotPath%" --path "%~dp0workbench" --windowed --resolution 960x600 --position 20,40 -- --structure-preview
