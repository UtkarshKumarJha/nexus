class_name Minimap
## The whole map in a corner, for when the camera is close. It knows nothing that the world does
## not: units the server left out are missing here too.

const WIDTH := 236.0


## What the minimap shows of the picture of the world.
const CUT := Rect2(0.0, 0.035, 1.0, 0.93)


static func height() -> float:
	return WIDTH * (Backdrop.room.size.y * CUT.size.y) / (Backdrop.room.size.x * CUT.size.x)


static func draw(on: CanvasItem, world: Node3D, corner: Vector2) -> void:
	var room := Vector2(WIDTH, height())
	Kit.panel(on, Rect2(corner, room).grow(6.0))
	var to_map := _draw_world(on, corner, room)
	on.draw_set_transform_matrix(to_map)
	world.fog.draw_tiles(on)
	on.draw_set_transform_matrix(Transform2D.IDENTITY)

	for unit: Dictionary in world.units.values():
		if unit.hp <= 0.0:
			continue
		var spot := to_map * Vector2(unit.x, unit.y)
		var color := Palette.TEAM[int(unit.team)]
		match unit.kind:
			"hero":
				on.draw_circle(spot, 5.5, Palette.TEXT if int(unit.id) == world.follow else Color.BLACK)
				on.draw_circle(spot, 4.0, color)
			"tower", "base":
				var size := Vector2(7, 7) if unit.kind == "tower" else Vector2(11, 11)
				on.draw_rect(Rect2(spot - size / 2.0, size), color)
			"warden": on.draw_circle(spot, 3.5, color)
			_: on.draw_circle(spot, 1.8, Color(color, 0.8))


static func _draw_world(on: CanvasItem, corner: Vector2, room: Vector2) -> Transform2D:
	var picture: Texture2D = Backdrop.picture()
	var size := picture.get_size()
	on.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	on.draw_texture_rect_region(
		picture, Rect2(corner, room), Rect2(CUT.position * size, CUT.size * size), Color(0.88, 0.88, 0.92)
	)
	var spots := []
	for at: Vector3 in [Vector3.ZERO, Vector3(1, 0, 0), Vector3(0, 0, 1)]:
		spots.append(corner + (Backdrop.on_picture(at) - CUT.position) / CUT.size * room)
	return Transform2D(spots[1] - spots[0], spots[2] - spots[0], spots[0])
