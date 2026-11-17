@echo off
start "" "D:\Tools\Godot\godot.exe" --path "%~dp0game" --windowed --resolution 1280x720 --position 0,0 --script "res://tests/sprite_3d_lab_runner.gd" -- playtest "manifest=res://../output/protagonist-3d/locomotion-bob-left-v3-mask2/manifest.json"
