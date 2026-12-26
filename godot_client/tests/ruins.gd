extends SceneTree
## Only the building that is destroyed breaks down, and all stand again in the next match.


func _initialize() -> void:
	var ground := Backdrop.new()
	root.add_child(ground)
	var shares := func() -> Array:
		return ground._falls.map(func(one: ShaderMaterial) -> float: return one.get_shader_parameter("fallen"))
	for which in 4:
		ground.restore()
		ground.ruin(which > 1, which % 2, 0.01)
		for i in 20:
			await process_frame
		var wanted := [0.0, 0.0, 0.0, 0.0]
		wanted[which] = 1.0
		if shares.call() != wanted:
			printerr("building %d: %s" % [which, shares.call()])
			return quit(1)
	print("ruins work")
	quit()
