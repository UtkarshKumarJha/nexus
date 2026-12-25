extends SceneTree
## Clicks on the speed buttons of the real client, and reports the speeds the server answers with.
##
##   godot --headless --path godot_client -s res://tests/speed.gd -- --server=ws://...

var main: Node


func _initialize() -> void:
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	_run.call_deferred()


func _run() -> void:
	while not main.speeds.visible:
		await process_frame
	await process_frame  # the buttons get their places
	var labels: Array = main.speeds.get_children().map(func(button: Button) -> String: return button.text)
	print("buttons ", " ".join(labels))
	var last := labels.size() - 1
	var told := ["10x: %s" % await _after(labels.find("10x"))]
	told.append("faster: %s" % await _after(last))
	told.append("slower: %s" % await _after(0))
	await _after(1)
	told.append("slowest: %s" % main.world.speed)
	told.append("and slower: %s" % await _after(0))
	print(", ".join(told).replace(".0", ""))
	quit()


## The speed after a click on this button.
func _after(index: int) -> float:
	var middle: Vector2 = main.speeds.get_child(index).get_global_rect().get_center()
	for down: bool in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.position = middle
		click.pressed = down
		root.push_input(click, true)
	for i in 30:  # to the server and back
		await process_frame
	return main.world.speed
