extends SceneTree
## Checks that a body turns its head to whom it watches, not too far, and never through its back.


func _initialize() -> void:
	var unit := {"id": 3, "team": 1, "kind": "camp", "reach": 1.0, "hp": 50.0, "max_hp": 100.0, "shield": 0.0}
	var figure := Figure.new(unit)
	root.add_child(figure)
	await process_frame  # bones move only from the first frame on
	var skeleton: Skeleton3D = figure.find_children("*", "Skeleton3D", true, false)[0]
	var head := skeleton.find_bone("head")
	var yaw := func(gaze: Vector2) -> float:
		figure.gaze = gaze
		for i in 120:
			figure.show_state(unit, Vector2.ZERO, Vector2(0, 1), 0.0, false, 0.02)
		var at: Vector3 = skeleton.get_bone_global_pose(head).basis * Vector3.BACK
		return atan2(at.x, at.z)
	# The clip moves the head as well, so what counts is the difference, and roughly.
	var rest: float = yaw.call(Vector2(0, 1))
	var ok := absf(angle_difference(rest, yaw.call(Vector2(1, 1))) - PI / 4) < 0.35
	ok = ok and absf(angle_difference(rest, yaw.call(Vector2(-1, 1))) + PI / 4) < 0.35
	ok = ok and absf(angle_difference(rest, yaw.call(Vector2(1, 0))) - Figure.NECK) < 0.35
	ok = ok and absf(angle_difference(rest, yaw.call(Vector2(0.1, -1)))) < 0.35
	var most := 0.0
	for i in 10:  # with nobody there it looks around
		most = maxf(most, absf(angle_difference(rest, yaw.call(Vector2.ZERO))))
	ok = ok and most > 0.3 and most < Figure.NECK + 0.35
	print("eyes work" if ok else "eyes fail")
	figure.queue_free()
	await process_frame
	quit()
