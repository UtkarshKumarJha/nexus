extends Node
## Turns mouse and keys into orders while this client controls a hero. The server decides what
## they do.
##
## Right click walks or attacks, S stops. KEYS use abilities, those with an aim towards the cursor:
## hold the key to see how far one goes, let go to use it, or right click to keep it.
## In the shop, a left click or the number of an item buys it.

signal ordered(message: Dictionary)
signal useless(ability: int)  ## it is not ready, or there is not enough mana for it

const REPEAT := 0.1  ## seconds between orders while the button is held
const KEYS := {
	KEY_Q: "ability_1", KEY_W: "ability_2", KEY_R: "ultimate", KEY_D: "self_heal", KEY_F: "area_heal", KEY_B: "recall",
}

var hero := -1  ## the hero this client plays, or -1 for a spectator
var open_seats: Array = []  ## seats that wait for a person
var world: Node3D
var hud: Control  ## it knows where things lie in the shop
var _repeat_in := 0.0
var _held := KEY_NONE  ## of the ability that is shown now


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.keycode == _held and not event.is_pressed():
		_keep()
		_aim(KEYS[event.keycode])
	if not event.is_pressed() or event.is_echo():
		return
	if hero < 0:
		if event is InputEventKey and event.keycode in [KEY_ENTER, KEY_KP_ENTER] and open_seats:
			ordered.emit({"type": "join", "seat": open_seats[0]})
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT:
		_keep()
		_click()
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		_buy(hud.item_here())
	elif event is InputEventKey:
		if event.keycode in range(KEY_1, KEY_1 + hud.shop.size()):
			_buy(hud.shop[event.keycode - KEY_1].item)
		elif event.keycode in KEYS:
			var which := KEYS.keys().find(event.keycode)
			_keep()
			if hud.can(which) and world.take_aim(which):
				_held = event.keycode
				return
			_aim(KEYS[event.keycode])  # the server decides, even if it looks useless from here
			if not hud.can(which):
				useless.emit(which)
		elif event.keycode == KEY_S:
			ordered.emit({"type": "order", "order": "stop"})


## Whoever switches to another window lets go of a key without a word.
func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_keep()


## Do not use the ability that is shown.
func _keep() -> void:
	if _held != KEY_NONE:
		_held = KEY_NONE
		world.take_aim(-1)


func _process(delta: float) -> void:
	_repeat_in -= delta
	var held := hero >= 0 and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT)
	if held and _repeat_in <= 0.0 and world.enemy_at_cursor(hero % 2).is_empty():
		_walk()


func _click() -> void:
	var enemy: Dictionary = world.enemy_at_cursor(hero % 2)
	if enemy.is_empty():
		_walk()
		world.effects.click(world.cursor(), Palette.PALE[hero % 2])
	else:
		ordered.emit({"type": "order", "order": "attack", "target": enemy.id})
		world.effects.click(Vector2(enemy.x, enemy.y), Palette.TEAM[1 - hero % 2])


## The server refuses what is too dear, or too far from home.
func _buy(item: String) -> void:
	if item:
		ordered.emit({"type": "order", "order": "buy", "item": item})


func _walk() -> void:
	_repeat_in = REPEAT
	_aim("walk")


func _aim(order: String) -> void:
	var spot: Vector2 = world.cursor()
	ordered.emit({"type": "order", "order": order, "x": spot.x, "y": spot.y})
