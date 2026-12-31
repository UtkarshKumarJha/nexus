extends SceneTree
## What is called out after each kill of a made-up match between two teams of two, and who wears what.

var main: Node
var kills := [0, 0, 0, 0, 0, 0]


func _initialize() -> void:
	main = load("res://main.tscn").instantiate()
	main.get_node("Connection").set_script(load("res://tests/silent_connection.gd"))
	root.add_child(main)
	await process_frame
	main.herald.process_mode = Node.PROCESS_MODE_DISABLED  # only this test moves its clock, however busy the computer is
	main.hud.names = ["a", "b", "c", "d"]
	var wanted := [  # when, who, whom, who is dead then, and the call
		[10.0, 0, 1, [1], "FIRST BLOOD"],
		[15.0, 0, 3, [3], "DOUBLE KILL"],
		[40.0, 0, 1, [1], "3 KILLS IN A ROW"],
		[60.0, 1, 0, [0], "STREAK ENDED"],
		[90.0, 3, 2, [2], "WILLOW DEFEATED"],
		[95.0, 3, 0, [0, 2], "TEAM WIPED OUT"],
		[130.0, 9, 1, [1], "KESTREL DEFEATED"],  # by a tower
	]
	for one: Array in wanted:
		if one[1] < 4:
			kills[one[1]] += 1
		main.hud.time = one[0]
		for i in 4:
			main.hud.heroes[i] = _hero(i, one[3])
			main.world.units[i] = _hero(i, one[3])
		var killer := _hero(one[1], []) if one[1] < 4 else {"id": 9, "kind": "tower", "team": 0}
		main.herald.tell({"kind": "death"}, killer, _hero(one[2], one[3]))
		if main.herald._calls[-1].title != one[4]:
			printerr("%s was called %s" % [one, main.herald._calls[-1].title])
			return quit(1)
		await process_frame
	if main.herald._calls.size() != 3 or main.herald._calls[0].title != "FIRST BLOOD":
		printerr("too many wait: %d" % main.herald._calls.size())
		return quit(1)
	main.herald._process(main.herald.HURRY)
	main.herald._process(main.herald.HURRY)
	main.herald._process(main.herald.SECONDS)
	if main.herald.visible or main.herald._calls:
		printerr("the last call stays")
		return quit(1)
	Figure.hand_out_costumes([4, 1, 2, 0, 3, 5].map(_hero.bind([])))  # two Willows on each side, and one Kestrel
	if Figure.second.keys() != [4, 5]:
		printerr("second costumes for %s" % [Figure.second.keys()])
		return quit(1)
	var willow := Figure.new(_hero(4, []))
	if not willow._skin.get_shader_parameter("skin").resource_path.ends_with("willow_2.webp"):
		printerr("the second Willow looks like the first")
		return quit(1)
	willow.free()
	print("calls work")
	quit()


func _hero(id: int, dead: Array) -> Dictionary:
	return {
		"id": id, "kind": "hero", "team": id % 2, "hero": "kestrel" if id < 2 else "willow", "hp": 0.0 if id in dead else 100.0,
		"max_hp": 100.0, "kills": kills[id], "deaths": 0, "level": 1,
	}
