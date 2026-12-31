extends SceneTree
## Shows recorded messages and tells which sounds they made. With `--record=FILE.wav` it also keeps
## what one would hear, and then has to run at the speed of the match.
##
##   godot --headless --path godot_client --fixed-fps 20 -s res://tests/sounds.gd -- FILE [--record=OUT.wav]


func _initialize() -> void:
	var main: Node = load("res://main.tscn").instantiate()
	main.get_node("Connection").set_script(load("res://tests/silent_connection.gd"))
	root.add_child(main)
	_run.call_deferred(main)


func _run(main: Node) -> void:
	await process_frame
	main.sound.on = true
	main.sound.music = true
	AudioServer.set_bus_mute(0, false)
	main._play(-1)
	main.hud.show_status("")
	var arguments := OS.get_cmdline_user_args()
	var recorder := AudioEffectRecord.new()
	if arguments.size() > 1:
		main.sound.deaf = false
		AudioServer.add_bus_effect(0, recorder)
		recorder.set_recording_active(true)
	var file := FileAccess.open(arguments[0], FileAccess.READ)
	while not file.eof_reached():
		var line := file.get_line()
		if line:
			main.receive(JSON.parse_string(line))
			await process_frame
	for i in 120:
		await process_frame
	if arguments.size() > 1:
		recorder.set_recording_active(false)
		recorder.get_recording().save_to_wav(arguments[1].trim_prefix("--record="))
	var names: Array = main.sound.played.keys()
	names.sort()
	print("heard ", " ".join(names.map(func(title: String) -> String: return "%s:%d" % [title, main.sound.played[title]])))
	var missing := []
	for list: Dictionary in main.sound.CASTS.values() + [main.sound.LANDS]:
		missing += list.values()
	for pair: Array in main.sound.BLOWS.values():
		missing += pair.filter(func(title: String) -> bool: return title != "")
	missing += ["renew", "wellspring", "recall", "home", "level", "coin", "buy", "crack", "hero_down", "beast_down", "avalanche_land"]
	missing += ["soldier_down", "tower", "tower_hit", "tower_down", "nexus_down", "wall", "steel", "spark", "siege", "fanfare", "dirge", "victory", "defeat"]
	print("without a file: ", missing.filter(func(title: String) -> bool: return not main.sound._library.has(title)))
	quit()
