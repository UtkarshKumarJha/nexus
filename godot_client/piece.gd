class_name Piece
extends Node2D
## A part of the display that is only painted again when something in it has changed.

var _paint: Callable
var _shown := []


func _init() -> void:
	show_behind_parent = true  # what the display itself draws lies on top


## `paint` gets this node to draw on. `now` is everything that the picture depends on.
func show_state(paint: Callable, now: Array) -> void:
	show()
	_paint = paint
	if now != _shown:
		_shown = now
		queue_redraw()


func _draw() -> void:
	_paint.call(self)
