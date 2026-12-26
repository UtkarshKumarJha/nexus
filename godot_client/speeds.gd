extends HBoxContainer
## Buttons for the speed of the match: slower, each speed the server offers, faster.

signal chosen(message: Dictionary)

var speed := 1.0
var _choices: Array = []


## Without choices, as while people play, there are no buttons.
func show_speed(now: float, choices: Array) -> void:
	speed = now
	if choices != _choices:
		_choices = choices
		_build()
	for i in _choices.size():
		var button: Button = get_child(i + 1)
		button.set_pressed_no_signal(is_equal_approx(_choices[i], speed))
	visible = not _choices.is_empty()


func _build() -> void:
	for child in get_children():
		remove_child(child)
		child.queue_free()
	_add("−", "Slower", _step.bind(-1))
	for choice: float in _choices:
		var button := _add(String.num(choice).trim_suffix(".0") + "x", "", _choose.bind(choice))
		button.toggle_mode = true
	_add("+", "Faster", _step.bind(1))


## To the next choice in this direction, also from a speed that is not one of them.
func _step(direction: int) -> void:
	var further := _choices.filter(
		func(choice: float) -> bool: return (choice - speed) * direction > 0.0
	)
	if further:
		_choose(further.min() if direction > 0 else further.max())


func _choose(choice: float) -> void:
	chosen.emit({"type": "speed", "speed": choice})


func _add(label: String, hint: String, action: Callable) -> Button:
	var button := Button.new()
	button.text = label
	button.tooltip_text = hint
	button.custom_minimum_size = Vector2(42, 28)
	button.focus_mode = Control.FOCUS_NONE  # the keys belong to the game
	button.add_theme_font_override("font", Kit.FONT)
	button.add_theme_font_size_override("font_size", 14)
	for look: Array in [["normal", 0.0], ["hover", 0.14], ["pressed", 0.35], ["hover_pressed", 0.35]]:
		var box := StyleBoxFlat.new()
		box.bg_color = Palette.PANEL.blend(Color(Palette.GOLD, look[1]))
		box.border_color = Color(Palette.GOLD, 0.9) if look[1] > 0.2 else Color(1, 1, 1, 0.12)
		box.set_border_width_all(2)
		box.set_corner_radius_all(6)
		button.add_theme_stylebox_override(look[0], box)
	button.pressed.connect(action)
	add_child(button)
	return button
