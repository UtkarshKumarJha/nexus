class_name Portrait
extends SubViewport
## The head and shoulders of a hero in a ring, photographed once.

const MEDAL := preload("res://shaders/medal.gdshader")
const ROOM := 1.12  ## half the width of the picture, measured in radii of the ring

var _studio := SubViewport.new()


func _init(unit: Dictionary) -> void:
	size = Vector2i(160, 160)
	transparent_bg = true
	disable_3d = true
	_studio.size = 2 * size
	_studio.own_world_3d = true
	_studio.transparent_bg = true
	_studio.msaa_3d = Viewport.MSAA_4X
	add_child(_studio)
	var figure := Figure.new(unit)
	for part in figure.get_children():
		if part is MeshInstance3D:  # marks on the ground
			part.hide()
	_studio.add_child(figure)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-38, 35, 0)
	sun.light_energy = 0.95
	_studio.add_child(sun)
	var camera := Camera3D.new()
	camera.fov = 22.0
	var face := Vector3(0, figure.face, 0)
	camera.look_at_from_position(face + Vector3(1.3, 0.55, 3.0), face)
	_studio.add_child(camera)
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
		await RenderingServer.frame_post_draw
	render_target_update_mode = SubViewport.UPDATE_DISABLED
	for child in get_children():
		child.queue_free()
