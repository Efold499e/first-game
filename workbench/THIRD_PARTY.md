# Upstream reference and license

Controller reference: Godot Engine's official [3D Kinematic Character Demo](https://github.com/godotengine/godot-demo-projects/tree/master/3d/kinematic_character), specifically [player/cubio.gd](https://github.com/godotengine/godot-demo-projects/blob/master/3d/kinematic_character/player/cubio.gd).

Retrieved 2026-11-17. GitHub contents API reported cubio.gd blob SHA `1d4399bac8b8b4f28da7f633cdb8ec9dbe2c055e`; the retrieved source is retained as `reference/cubio.gd.txt` for audit and is not loaded by the game.

`scripts/player.gd` adapts its camera-relative ground-plane input, normalization, gravity, move_and_slide and teleport interpolation-reset pattern. It removes the upstream acceleration/deceleration, jumping, reset/death gameplay and orbit-camera dependency. This is a narrow controller adaptation, not a claim that the upstream demo supplies the building, door interactions, elevator or staircase solution.

Upstream license: https://github.com/godotengine/godot-demo-projects/blob/master/LICENSE.md

## MIT License — Godot demo projects

Copyright (c) 2014-present Godot Engine contributors.
Copyright (c) 2007-2014 Juan Linietsky, Ariel Manzur.

Permission is hereby granted, free of charge, to any person obtaining
a copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,
TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
