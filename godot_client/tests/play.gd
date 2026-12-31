extends SceneTree
## Plays through the real client and server with faked mouse and keyboard, and reports the result.
##
##   godot --headless --path godot_client -s res://tests/play.gd -- --server=ws://...

var main: Node


func _initialize() -> void:
	main = load("res://main.tscn").instantiate()
	root.add_child(main)
	_run.call_deferred()


func _run() -> void:
	while main.orders.open_seats.is_empty():
		await process_frame
	_press(KEY_ENTER)
	while main.orders.hero < 0:
		await process_frame
	while not main.hud.shop_open():
		await process_frame
	_press(KEY_4)
	while _hero().items.is_empty():
		await process_frame
	print("bought %s, %d gold left" % [_hero().items, _hero().gold])
	var start: Dictionary = _hero()
	for i in 60:  # let the camera arrive before clicking on the picture
		await process_frame
	var goal := Vector2(start.x + 6.0, start.y + 3.0)
	_click_at(goal)
	for i in 300:
		await process_frame
	var hero := _hero()
	print("walked to within %.2f" % Vector2(hero.x, hero.y).distance_to(goal))
	_press(KEY_Q)
	for i in 20:
		await process_frame
	var kept: bool = main.world.aim != null and _hero().abilities[0].wait <= 0.0
	_click_at(goal)
	kept = kept and main.world.aim == null
	_press(KEY_Q, false)
	for i in 20:
		await process_frame
	print("a lance is %s" % ("kept" if kept and _hero().abilities[0].wait <= 0.0 else "lost"))
	_press(KEY_Q)
	_press(KEY_Q, false)
	while _hero().abilities[0].wait <= 0.0:
		await process_frame
	print("threw a lance")
	print("the shop is %s" % ("open" if main.hud.shop_open() else "closed"))
	quit()


func _hero() -> Dictionary:
	return main.world.units[main.orders.hero]


func _press(key: Key, down := true) -> void:
	var event := InputEventKey.new()
	event.keycode = key
	event.pressed = down
	root.push_input(event)


func _click_at(spot: Vector2) -> void:
	var at: Vector2 = main.world.on_screen(spot)
	var motion := InputEventMouseMotion.new()
	motion.position = at
	root.push_input(motion, true)
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_RIGHT
	click.position = at
	click.pressed = true
	root.push_input(click, true)
