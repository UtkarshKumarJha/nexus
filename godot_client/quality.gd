class_name Quality
extends Node
## Keeps the picture smooth on weak computers: takes away polish while there are too few frames,
## and gives it back when the graphics chip has room again.

const SPAN := 2.0  ## seconds between two decisions
const ENOUGH := 0.9  ## of the frames that the screen can show; project.godot stops at 60
const ROOM := 5.0  ## milliseconds a frame, below which more polish fits in
const BUSY := 10.0  ## below this, polish is not what holds the frames up: a hidden window, for example
const PIXELS := 2.4e6  ## more than a 1920 x 1200 screen are drawn at a lower resolution and stretched
const LEVELS := [
	{"smooth": Viewport.MSAA_DISABLED, "shadows": false, "size": 0.7},
	{"smooth": Viewport.MSAA_DISABLED, "shadows": true, "size": 1.0},
	{"smooth": Viewport.MSAA_2X, "shadows": true, "size": 1.0},
]

var level := LEVELS.size() - 1
var sun: DirectionalLight3D
var painted := false  ## a painted world has shadows and smooth edges of its own
var _passed := -SPAN  ## the first moments are for loading
var _frames := 0
var _drawing := 0.0  ## milliseconds of the graphics chip


func _ready() -> void:
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	get_viewport().size_changed.connect(func() -> void: _apply(LEVELS[level]))


func _process(delta: float) -> void:
	_passed += delta
	if _passed < 0.0:
		return
	_frames += 1
	var took := RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid())
	_drawing += minf(took, 100.0)  # some drivers report a wild number now and then
	if _passed >= SPAN:
		var screen := DisplayServer.screen_get_refresh_rate()  # -1 if unknown
		choose(_frames / _passed / minf(60.0, screen if screen > 0.0 else 60.0), _drawing / _frames)
		_passed = 0.0
		_frames = 0
		_drawing = 0.0


## `smooth` is 1 when every frame arrives. `drawing` is 0 where the graphics chip cannot tell.
func choose(smooth: float, drawing: float) -> void:
	var better := level
	if smooth < ENOUGH and (drawing == 0.0 or drawing > BUSY):
		better = maxi(level - 1, 0)
	elif drawing > 0.0 and drawing < ROOM:
		better = mini(level + 1, LEVELS.size() - 1)
	if better != level:
		level = better
		_apply(LEVELS[level])


func paint(on: bool) -> void:
	painted = on
	_apply(LEVELS[level])


func _apply(what: Dictionary) -> void:
	var picture := get_viewport()
	picture.msaa_3d = Viewport.MSAA_DISABLED if painted else what.smooth
	var size := Vector2(get_window().size)
	picture.scaling_3d_scale = what.size * minf(1.0, sqrt(PIXELS / maxf(size.x * size.y, 1.0)))
	sun.shadow_enabled = what.shadows and not painted
