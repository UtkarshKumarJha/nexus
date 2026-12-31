class_name Portrait
extends SubViewport
## The head and shoulders of a hero in a ring, photographed once.

const MEDAL := preload("res://shaders/medal.gdshader")
const ROOM := 1.12  ## half the width of the picture, measured in radii of the ring
const FROM := Vector3(1.15, 0.15, 2.2)  ## where the camera stands, seen from a face of size 1: not behind a shield
const TO_SUN := Vector3(0.9, 0.6, 0.6)

var _studio := SubViewport.new()
var _figure: Figure
var _camera := Camera3D.new()


func _init(unit: Dictionary) -> void:
	size = Vector2i(160, 160)
	transparent_bg = true
	disable_3d = true
	_studio.size = 2 * size
	_studio.own_world_3d = true
	_studio.transparent_bg = true
	_studio.msaa_3d = Viewport.MSAA_4X
	add_child(_studio)
	_figure = Figure.new(unit)
	for part in _figure.get_children():
		if part is MeshInstance3D:  # marks on the ground
			part.hide()
	_figure.light_from(TO_SUN)
	_studio.add_child(_figure)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-38, 35, 0)
	sun.light_energy = 0.95
	_studio.add_child(sun)
	_camera.fov = 18.5
	_studio.add_child(_camera)
	var medal := ColorRect.new()
	medal.size = size
	var paint := ShaderMaterial.new()
	paint.shader = MEDAL
	paint.set_shader_parameter("face", _studio.get_texture())
	paint.set_shader_parameter("room", ROOM)
	paint.set_shader_parameter("ring", Palette.TEAM[int(unit.team)])
	paint.set_shader_parameter("behind", Palette.DEEP[int(unit.team)].lerp(Palette.TEAM[int(unit.team)], 0.25))
	medal.material = paint
	add_child(medal)
	for view: SubViewport in [self, _studio]:
		view.render_target_update_mode = SubViewport.UPDATE_ALWAYS


## The picture stays when everything in it is gone.
func _ready() -> void:
	for i in 3:
		await RenderingServer.frame_pre_draw
		var face := _figure.head()
		face.y -= 0.09 * _figure.size()  # so that a crown has room
		_camera.look_at_from_position(face + FROM * _figure.size(), face)
	await RenderingServer.frame_post_draw
	render_target_update_mode = SubViewport.UPDATE_DISABLED
	for child in get_children():
		child.queue_free()
