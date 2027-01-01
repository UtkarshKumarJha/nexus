class_name Piece
extends Node2D
## A part of the display that is only painted again when something in it has changed.

const TURNS := 4  ## pictures over which pieces that change together are spread, or that one would come late

var _paint: Callable
var _waits := false
var _shown := []


func _init() -> void:
	show_behind_parent = true  # what the display itself draws lies on top


## `paint` gets this node to draw on. `now` is everything that the picture depends on.
func show_state(paint: Callable, now: Array) -> void:
	var is_new := not visible or _shown.is_empty()
	show()
	_paint = paint
	if now == _shown:
		return
	_shown = now
	if _waits:
		return
	if not is_new:
		_waits = true
		for i in get_index() % TURNS:
			await get_tree().process_frame
		_waits = false
	queue_redraw()


func _draw() -> void:
	_paint.call(self)
