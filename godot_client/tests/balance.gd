extends SceneTree
## Checks that a body leans into its start, back when it stops and into a turn, and then stands straight,
## whichever way it looks. It lies flat when it falls in the middle of that.


func _initialize() -> void:
	var ok := true
	for kind: String in ["camp", "minion"]:
		var unit := {"id": 3, "team": 1, "kind": kind, "reach": 1.0, "hp": 50.0, "max_hp": 100.0}
		for way: Vector2 in [Vector2(0, 1), Vector2(1, 0), Vector2(-0.6, -0.8)]:
			var figure := Figure.new(unit)
			root.add_child(figure)
			var lean := func(going: Vector2, pace: float, pictures: int) -> Vector2:
				for i in pictures:
					figure.show_state(unit, Vector2.ZERO, going, pace, false, 1.0 / 60.0)
				var up := figure._model.basis.y.normalized()
				return Vector2(up.x, up.z)
			lean.call(way, 0.0, 90)
			ok = ok and lean.call(way, 0.0, 1).length() < 0.001
			ok = ok and lean.call(way, 4.0, 10).dot(way) > 0.05
			ok = ok and lean.call(way, 4.0, 120).length() < 0.01
			ok = ok and lean.call(way.orthogonal(), 4.0, 10).dot(way.orthogonal()) > 0.05
			lean.call(way, 4.0, 120)
			ok = ok and lean.call(way, 0.0, 10).dot(way) < -0.05
			await process_frame  # the first picture is long, and a timer would count it
			await process_frame
			figure.fall(1.0)
			await create_timer(0.5).timeout
			ok = ok and absf(figure._model.rotation.x) < 0.001 and absf(figure._model.rotation.z) < 0.001
			figure.queue_free()
	print("balance works" if ok else "balance fails")
	await process_frame
	quit()
