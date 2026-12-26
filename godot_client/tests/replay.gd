extends SceneTree
## Shows recorded messages without a server, for tests and pictures.
##
##   godot --headless --path godot_client -s res://tests/replay.gd -- --messages=FILE
##   godot --path godot_client -s res://tests/replay.gd -- --messages=FILE --pictures=DIR --at=100,900
##
## FILE holds one JSON message per line. `--at` lists ticks to save as pictures.
## `--follow=0` looks closely at blue, `--follow=1` at red, `--follow=whole` shows the whole map.
## `--mine=0` shows it as the player of blue sees it. With `--fixed-fps 20`, time runs as in the match.

var options := {"messages": "", "pictures": "", "at": "", "follow": "-1", "mine": "-1"}
var main: Node


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		var parts := argument.trim_prefix("--").split("=", true, 1)
		options[parts[0]] = parts[1]
	main = load("res://main.tscn").instantiate()
	main.get_node("Connection").set_script(load("res://tests/silent_connection.gd"))
	root.add_child(main)
	_run.call_deferred()


func _run() -> void:
	await process_frame
	main._play(int(options.mine))
	main.world.follow = int(options.follow)
	main.world.whole = options.follow == "whole"
	main.hud.show_status("")
	if options.pictures != "":  # always with all the polish, however long that takes
		main.world.quality.set_process(false)
	var wanted := Array(options.at.split(",", false)).map(func(tick: String) -> int: return int(tick))
	var shown := 0
	var arrived := false
	var file := FileAccess.open(options.messages, FileAccess.READ)
	while not file.eof_reached():
		var line := file.get_line()
		if line == "":
			continue
		var message: Dictionary = JSON.parse_string(line)
		main.receive(message)
		shown += 1
		await process_frame
		if int(message.get("tick", -1)) in wanted:
			for i in 0 if arrived else 90:  # let the camera arrive
				await process_frame
			arrived = true
			await RenderingServer.frame_post_draw
			var picture := root.get_texture().get_image()
			picture.save_png("%s/tick_%05d.png" % [options.pictures, int(message.tick)])
	for i in 30:  # the last ones wait for their moment
		await process_frame
	print("shown %d messages, %d units at the end" % [shown, main.world.units.size()])
	quit()
