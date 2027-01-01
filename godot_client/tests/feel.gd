extends SceneTree
## Checks what makes a blow felt: when it arrives, how it shakes the picture, who stops for it, the rim
## of danger, and the buttons that have to wait. Also the evening that comes with the siege.
##
##   godot --headless --path godot_client -s res://tests/feel.gd -- FILE

var wrong: Array[String] = []


func _initialize() -> void:
	var main: Node = load("res://main.tscn").instantiate()
	main.get_node("Connection").set_script(load("res://tests/silent_connection.gd"))
	root.add_child(main)
	_run.call_deferred(main)


func _check(title: String, fine: bool) -> void:
	if not fine:
		wrong.append(title)


func _run(main: Node) -> void:
	await process_frame
	main._play(0)
	for line in FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]).split("\n", false):
		main.receive(JSON.parse_string(line))
	await create_timer(0.5).timeout  # until the newest one is shown
	var effects: Effects = main.world.effects
	var hero: Dictionary = main.world.units[0]
	var enemy: Dictionary = main.world.units[1]

	var shot := {"kind": "damage", "source": 0, "target": 1, "amount": 200.0, "action": "attack"}
	_check("an arrow takes its time", Effects.flight(shot, hero) == 0.13)
	_check("a hammer does not", Effects.flight(shot, hero.merged({"reach": 1.3}, true)) == 0.0)
	_check("an ability has already arrived", Effects.flight(shot.merged({"action": "Lance"}, true), hero) == 0.0)
	var victim: Figure = main.world.figures[1]
	victim._hit = 0.0
	main.world._react(shot)
	_check("nobody is hurt before the arrow is there", victim._hit == 0.0 and effects.words.is_empty())
	await create_timer(0.16).timeout
	_check("then it hurts", victim._hit > 0.0 and effects.words.any(func(word: Dictionary) -> bool: return word.text == "200"))

	effects.kick = Vector3.ZERO
	effects.shaking = 0.0
	effects.jolt(effects.heart + Vector3(40, 0, 0), 1.0, Vector3.RIGHT)
	_check("far away nothing shakes", effects.shaking == 0.0 and effects.kick == Vector3.ZERO)
	effects.jolt(effects.heart, 1.0, Vector3.RIGHT)
	_check("here it does", effects.shaking == 1.0 and effects.kick.x > 0.1)
	effects._process(1.0)
	_check("and ends", effects.shaking == 0.0 and effects.kick.length() < 0.001)

	var was: Dictionary = main.world.before[0]
	var toward := Vector2(enemy.x - hero.x, enemy.y - hero.y).normalized()
	main.world.before[0] = hero.merged({"x": hero.x + toward.x, "y": hero.y + toward.y}, true)
	main.world.facing[0] = -toward
	main.world._react(shot)
	_check("who walks away and shoots keeps its way", main.world.facing[0] == -toward)
	main.world.before[0] = hero
	main.world._react(shot)
	_check("who stands turns to its target", main.world.facing[0].is_equal_approx(toward))
	main.world.before[0] = was

	for pace: float in [0.0, 3.0]:
		victim.show_state(enemy, Vector2.ZERO, Vector2.RIGHT, pace, false, 0.01)
		victim._holds = 0.0
		victim.hold(0.05)
		_check("who %s for a blow" % ("runs does not stop" if pace else "stands stops"), (victim._holds > 0.0) == (pace == 0.0))

	var rim: Hurt = main.get_node("Screen/Hurt")
	_check("no rim without danger", not rim.visible)
	hero.hp = 0.1 * hero.max_hp
	await process_frame
	await process_frame
	_check("a rim in danger", rim.visible)
	hero.hp = hero.max_hp
	await create_timer(1.2).timeout
	_check("which goes", not rim.visible)

	hero.mana = hero.max_mana
	for ability: Dictionary in hero.abilities:
		ability.wait = 0.0
	main.hud.heroes[0] = hero
	_check("a ready ability", main.hud.can(0))
	hero.abilities[0].wait = 3.0
	_check("one that waits", not main.hud.can(0) and main.hud.can(1))
	hero.mana = 10.0
	_check("no mana", not main.hud.can(1) and main.hud.can(5))
	main.orders.useless.emit(1)
	_check("the button says so", main.hud._in_vain(hero) == 1 and main.sound.played.has("no"))

	hero.items = ["windsteel", "boots"]
	await process_frame
	await process_frame
	_check("a gem for each item", main.world.figures[0]._mark.material_override.get_shader_parameter("gems") == 2)

	var arena: Backdrop = main.world._arena
	var tower: Vector2 = arena._ruins.filter(func(spot: Vector2) -> bool: return spot.x < 0.0)[-1]
	var shine := func() -> float:
		var picture := arena._lit()
		return picture.get_pixelv(Vector2i(Backdrop.on_picture(Vector3(tower.x, 0, tower.y)) * Vector2(picture.get_size()))).b
	var before: float = shine.call()
	_check("the crystal of a tower shines", before > 0.5)
	arena._set_fallen(1.0, arena._ruins.find(tower))
	_check("until it falls", shine.call() < before - 0.4)
	_check("it is day", main.world._dusk == 0.0 and arena._birds.visible)
	main.world._siege = 2.0
	await create_timer(0.3).timeout
	_check("the siege brings the evening", main.world._dusk > 0.0 and main.world._dusk < 0.1)

	var world: World = main.world
	var guard: Dictionary = world.units.values().filter(func(unit: Dictionary) -> bool: return unit.kind == "tower" and unit.hp > 0.0)[0]
	var comer: Dictionary = world.units.values().filter(func(unit: Dictionary) -> bool: return unit.kind == "hero" and unit.team != guard.team)[0]
	comer.hp = comer.max_hp
	for away: float in [guard.reach + 9.0, guard.reach]:
		comer.x = guard.x + away * signf(-guard.x)
		comer.y = guard.y
		world._show_figures(0.5)
		_check("a tower shows its reach only to who is near", world.figures[int(guard.id)]._danger.visible == (away == guard.reach))

	arena.tell_hour(0.5)
	_check("birds sleep at night", not arena._birds.visible)

	_check("each crystal is at its end of the map", effects.homes[0].x < 0.0 and effects.homes[1].x > 0.0)
	var others := effects.get_children()
	effects.go_home(hero, 10.0)
	var soul: Node3D = effects.get_children().filter(func(node: Node) -> bool: return node not in others)[0]
	await create_timer(0.38).timeout
	_check("a fallen hero flies home", soul.visible and soul.position.distance_to(effects.homes[0]) < effects._spot(hero, 0.4).distance_to(effects.homes[0]))
	await create_timer(0.3).timeout
	_check("and arrives", not is_instance_valid(soul))

	print("blows are felt" if wrong.is_empty() else "wrong: %s" % ", ".join(wrong))
	quit()
