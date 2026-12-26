class_name Minimap
## The whole map in a corner, for when the camera is close. It knows nothing that the world does
## not: units the server left out are missing here too.

const WIDTH := 236.0


## What the minimap shows of a painted world: a share of its picture.
const CUT := Rect2(0.0, 0.035, 1.0, 0.93)


static func height(map: Dictionary) -> float:
	if Backdrop.shows(map):
		return WIDTH * (Backdrop.PICTURE.size.y * CUT.size.y) / (Backdrop.PICTURE.size.x * CUT.size.x)
	var half := Vector2(map.half_length, map.half_width)
	return WIDTH * absf(Iso.at(half.x, -half.y).y) / Iso.at(half.x, half.y).x


static func draw(on: CanvasItem, world: Node3D, corner: Vector2) -> void:
	var map: Dictionary = world.map
	var room := Vector2(WIDTH, height(map))
	Kit.panel(on, Rect2(corner, room).grow(6.0))
	var to_map := _draw_world(on, corner, room) if Backdrop.shows(map) else _draw_land(on, world, corner, room)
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


static func _draw_land(on: CanvasItem, world: Node3D, corner: Vector2, room: Vector2) -> Transform2D:
	var map: Dictionary = world.map
	var half := Vector2(map.half_length, map.half_width)
	var scale := WIDTH / (2.0 * Iso.at(half.x, half.y).x)
	var to_map := Transform2D(0.0, Vector2(scale, scale), 0.0, corner + room / 2.0) * Iso.GROUND
	on.draw_set_transform_matrix(to_map)
	on.draw_rect(Rect2(-half, half * 2.0), Color("3f7a4b"))  # the two lands, as in the world
	on.draw_rect(Rect2(Vector2(0, -half.y), Vector2(half.x, half.y * 2.0)), Color("80793a"))
	var river := PackedVector2Array()
	for y in range(-int(half.y), int(half.y) + 1):
		river.append(Vector2(map.river.x[y + map.river.x.size() / 2], y))
	on.draw_polyline(river, Color("2f8fc4"), 2.0 * map.river.half_width)
	for lane: Array in map.lanes:
		var points := PackedVector2Array()
		for point: Array in lane:
			points.append(Vector2(point[0], point[1]))
		on.draw_polyline(points, Color("a39a88"), 2.0 * map.river.bridge)
	world.fog.draw_tiles(on)
	on.draw_rect(Rect2(-half, half * 2.0), Color(1, 1, 1, 0.25), false, 0.5)
	return to_map
