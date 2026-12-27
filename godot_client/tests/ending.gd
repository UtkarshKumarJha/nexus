extends SceneTree
## The title gives way to the match. Then a nexus falls: the camera goes there, it bursts, and only
## then the result covers the picture, with the crest of the winner. A new match takes it away.


func _initialize() -> void:
	var main: Node = load("res://main.tscn").instantiate()
	main.get_node("Connection").set_script(load("res://tests/silent_connection.gd"))
	root.add_child(main)
	await process_frame
	var title: WeakRef = weakref(main.title)
	var lines := FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]).split("\n", false)
	for line in lines:
		main.receive(JSON.parse_string(line))
		for i in 3:
			await process_frame
	var world: Node3D = main.world
	var steps := []
	for i in 60 * 5:  # at 60 pictures a second
		if world._lost != Vector2.INF and not steps:
			steps.append("gone")
		if world._arena._falls.any(func(one: ShaderMaterial) -> bool: return one.get_shader_parameter("fallen") > 0.5) and steps.size() == 1:
			var off: Vector2 = world.camera.unproject_position(Vector3(world._lost.x, 0, world._lost.y)) - root.get_visible_rect().size / 2.0
			steps.append("covered" if main.hud._ended else "burst in the middle" if off.length() < 0.2 * root.get_visible_rect().size.y else "burst at %s" % off)
		if main.hud._ended and steps.size() == 2:
			steps.append("result")
		await process_frame
	if steps != ["gone", "burst in the middle", "result"]:
		printerr("the end went like this: %s" % [steps])
		return quit(1)
	var panels := [main.bars, main.get_node("Screen/Sheet")].map(func(panel: CanvasItem) -> Color: return panel.modulate)
	if title.get_ref() or panels != [Color.WHITE, Color.WHITE]:
		printerr("the title is still there, or the panels are not: %s" % [panels])
		return quit(1)
	var crest: WeakRef = weakref(main.hud._crest)
	var shown: bool = crest.get_ref() != null
	main.receive(JSON.parse_string(lines[0]))
	await process_frame
	await process_frame
	if not shown or crest.get_ref():
		printerr("the crest came: %s, and stayed in the next match: %s" % [shown, crest.get_ref() != null])
		return quit(1)
	print("the end works")
	quit()
