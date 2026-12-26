extends SceneTree
## A building shows how much of its health is gone: nothing at first, then smoke, then fire as well.


func _initialize() -> void:
	for kind: String in ["tower", "base"]:
		var unit := {"kind": kind, "team": 0, "x": 0.0, "y": 0.0, "hp": 100.0, "max_hp": 100.0, "reach": 8.0, "radius": 1.0}
		var figure := Figure.new(unit)
		root.add_child(figure)
		var seen := []
		for hp: float in [100.0, 80.0, 60.0, 40.0, 5.0, 100.0]:
			unit.hp = hp
			figure.show_state(unit, Vector2.ZERO, Vector2.RIGHT, 0.0, false, 0.05)
			seen.append([figure._smoke, figure._fires].map(func(part: MultiMeshInstance3D) -> int: return part.multimesh.visible_instance_count if part.visible else 0))
		var smoke := seen.map(func(two: Array) -> int: return two[0])
		var fires := seen.map(func(two: Array) -> int: return two[1])
		var well: bool = smoke.slice(0, 2) == [0, 0] and 0 < smoke[2] and smoke[2] < smoke[3] and smoke[3] < smoke[4] and smoke[5] == 0
		if not well or fires.slice(0, 3) != [0, 0, 0] or not (0 < fires[3] and fires[3] < fires[4]) or fires[5] != 0:
			printerr("%s: smoke %s, fires %s" % [kind, smoke, fires])
			return quit(1)
		figure.free()
	print("wounds work")
	quit()
