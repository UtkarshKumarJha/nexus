class_name Portrait
extends SubViewport
## The head and shoulders of a hero, photographed once.

func _init(unit: Dictionary) -> void:
	size = Vector2i(192, 192)
	own_world_3d = true
	transparent_bg = true
	msaa_3d = Viewport.MSAA_4X
	render_target_update_mode = SubViewport.UPDATE_ONCE
	var figure := Figure.new(unit)
	for part in figure.get_children():
		if part is MeshInstance3D:  # marks on the ground
			part.hide()
	add_child(figure)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-38, 35, 0)
	sun.light_energy = 0.95
	add_child(sun)
	var camera := Camera3D.new()
	camera.fov = 22.0
	var face := Vector3(0, 0.70 * figure.height, 0)
	camera.look_at_from_position(face + Vector3(1.5, 0.35, 4.2), face)
	add_child(camera)


## The picture stays when the model is gone.
func _ready() -> void:
	for i in 2:
		await RenderingServer.frame_post_draw
	for child in get_children():
		child.queue_free()
