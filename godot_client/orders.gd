extends Node
## Turns mouse and keys into orders while this client controls a hero. The server decides what
## they do.
##
## Right click walks or attacks, Q throws the Lance and W slipsteps towards the cursor, S stops.

signal ordered(message: Dictionary)

const REPEAT := 0.1  ## seconds between orders while the button is held

var team := -1  ## the side this client plays, or -1 for a spectator
var open_seats: Array = []  ## seats that wait for a person
var world: Node2D
var _repeat_in := 0.0


func _unhandled_input(event: InputEvent) -> void:
	if not event.is_pressed() or event.is_echo():
		return
	if team < 0:
		if event is InputEventKey and event.keycode in [KEY_ENTER, KEY_KP_ENTER] and open_seats:
			ordered.emit({"type": "join", "team": open_seats[0]})
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT:
		_click()
	elif event is InputEventKey:
		match event.keycode:
			KEY_Q: _aim("lance")
			KEY_W: _aim("slipstep")
			KEY_S: ordered.emit({"type": "order", "order": "stop"})


func _process(delta: float) -> void:
	_repeat_in -= delta
	var held := team >= 0 and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT)
	if held and _repeat_in <= 0.0 and world.enemy_at_cursor(team).is_empty():
		_walk()


func _click() -> void:
	var enemy: Dictionary = world.enemy_at_cursor(team)
	if enemy.is_empty():
		_walk()
		world.effects.click(Iso.GROUND * world.cursor(), Palette.PALE[team])
	else:
		ordered.emit({"type": "order", "order": "attack", "target": enemy.id})
		world.effects.click(Iso.of(enemy), Palette.TEAM[1 - team])


func _walk() -> void:
	_repeat_in = REPEAT
	_aim("walk")


func _aim(order: String) -> void:
	var spot: Vector2 = world.cursor()
	ordered.emit({"type": "order", "order": order, "x": spot.x, "y": spot.y})
