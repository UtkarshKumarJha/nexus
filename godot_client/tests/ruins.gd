extends SceneTree
## Only the building that is destroyed breaks down, and all stand again in the next match.


func _initialize() -> void:
	for lanes: int in [1, 3]:
		var ground := Backdrop.new({"lanes": range(lanes)})
		root.add_child(ground)
		var shares := func() -> Array:
			return ground._falls.map(func(one: ShaderMaterial) -> float: return one.get_shader_parameter("fallen"))
		for which in ground._ruins.size():
			ground.restore()
			ground.ruin(ground._ruins[which], 0.01)
			for i in 20:
				await process_frame
			var wanted := range(ground._ruins.size()).map(func(i: int) -> float: return float(i == which))
			if shares.call() != wanted:
				printerr("building %d: %s" % [which, shares.call()])
				return quit(1)
		ground.free()
	print("ruins work")
	quit()
