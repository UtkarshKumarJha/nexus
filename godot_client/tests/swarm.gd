extends SceneTree
## Checks that grains share one node that hides when the last is gone, that the newest push out the
## oldest, that clearing keeps the swarms, and that a runner raises dust with each foot but nobody else.


func _initialize() -> void:
	var effects := Effects.new()
	root.add_child(effects)
	await process_frame
	var nodes := effects.get_child_count()
	effects._glints(Vector3.ONE, Color.RED, 9, 5.0)
	effects._stones(Vector3.ONE, 5, 0.4)
	effects.lights.throw(Vector3(3, 0, 0), Vector3(1, 2, 3), 0.2, 0.5, Color.RED, -9.0)
	var ok := effects.get_child_count() == nodes and effects.lights._next == 10 and effects.stones._next == 5
	await process_frame
	await process_frame
	ok = ok and effects.lights.visible and effects.stones.visible and not effects.dust.visible
	await create_timer(1.2).timeout
	ok = ok and not effects.lights.visible and effects.stones.visible
	effects.clear()
	await process_frame
	await process_frame
	ok = ok and effects.get_child_count() == nodes and not effects.stones.visible
	effects.sizes = {"kestrel": {"radius": 3.0}, "willow": {"radius": 4.0}}
	for hero: String in effects.sizes:  # a second one costs no new mesh: Godot would compile its glow again
		var meshes := [0, 1].map(func(_i: int) -> Array:
			var place := effects._place({"hero": hero, "team": 0})
			place.queue_free()
			return [1, 2].map(func(k: int) -> Mesh: return place.get_child(k).mesh))
		ok = ok and (meshes[0] == meshes[1] if hero == "kestrel" else meshes[0][1] == meshes[1][1])
	for i in Swarm.ROOM + 3:
		effects._burst(Vector3.ZERO, Color.RED, 1.0)
	ok = ok and effects.lights._next == 13

	var unit := {"id": 1, "team": 1, "kind": "camp", "reach": 1.0, "hp": 50.0, "max_hp": 100.0}
	var figure := Figure.new(unit)
	root.add_child(figure)
	figure.seen = true
	await process_frame
	for pace: float in [3.0, 0.0]:
		var steps := 0
		for i in 120:
			figure.show_state(unit, Vector2.ZERO, Vector2(0, 1), pace, false, 1.0 / 30.0)
			if i >= 30:
				steps += int(figure.stepped)
				ok = ok and (not figure.stepped or figure.foot.y < 0.3)
		ok = ok and (steps >= 4 and steps <= 30 if pace else steps == 0)
	print("swarms work" if ok else "swarms fail")
	effects.queue_free()
	figure.queue_free()
	await process_frame
	quit()
