extends TextureRect
## Holds the picture of the heads-up display. It changes ten times a second at most, so it is painted
## then, and in all other frames it is one flat picture.

@onready var _view: SubViewport = $View
@onready var _hud: Control = $View/Hud


func _ready() -> void:
	texture = _view.get_texture()
	_hud.draw.connect(_paint)
	_hud.visibility_changed.connect(_paint)
	get_viewport().size_changed.connect(_fit)
	_fit()


func _paint() -> void:
	_view.render_target_update_mode = SubViewport.UPDATE_ONCE


## As sharp as the window, and measured in the units of everything else on the screen.
func _fit() -> void:
	var room := get_viewport().get_visible_rect().size
	_view.size = Vector2i((room * get_viewport().get_screen_transform().get_scale()).round())
	_view.size_2d_override = Vector2i(room.ceil())
	_paint()
