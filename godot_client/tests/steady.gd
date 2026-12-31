extends SceneTree
## Snapshots that come early or late must not make a walking unit jerk.

const PACE := 5.0  ## units per second
const LATE := [0.0, 0.016, 0.004, 0.022, 0.001, 0.012, 0.02, 0.007]  ## seconds, one after the other


func _initialize() -> void:
	var main: Node = load("res://main.tscn").instantiate()
	main.get_node("Connection").set_script(load("res://tests/silent_connection.gd"))
	root.add_child(main)
	await process_frame
	var world: World = main.world
	world.set_process(false)
	var file := FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.READ)
	world.start(JSON.parse_string(file.get_line()))
	var first: Dictionary = JSON.parse_string(file.get_line())
	var walker: Dictionary = first.units[0]
	var sent := 0
	var was := 0.0
	var worst := 0.0
	for picture in 600:
		while sent * 0.05 + LATE[sent % LATE.size()] <= picture / 60.0:
			var unit := walker.duplicate()
			unit.x = PACE * 0.05 * sent - 25.0
			world.show_snapshot({"time": 0.05 * sent, "units": [unit], "lances": [], "ultimates": [], "events": [], "outcome": "ongoing", "siege": 1.0})
			sent += 1
		world._process(1.0 / 60.0)
		var here: float = world.figures[int(walker.id)].position.x
		if picture > 120:
			worst = maxf(worst, absf((here - was) * 60.0 / PACE - 1.0))
		was = here
	print("steady: no step is more than %d%% too long or short" % ceili(worst * 100.0))
	quit()
