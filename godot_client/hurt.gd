class_name Hurt
extends TextureRect
## A red rim around the picture: for a moment when the hero one plays or follows is hit, and for as long
## as it is close to death. Hidden otherwise, so it costs nothing.

const CLOSE := 0.3  ## share of its health from which on a hero is in danger
const DEEP := 0.75  ## the most that is shown

var world: Node3D
var _who := -1
var _share := 1.0  ## of its health, when last looked at
var _pain := 0.0


func _ready() -> void:
	var rim := Gradient.new()
	rim.offsets = PackedFloat32Array([0.55, 0.8, 1.0])
	rim.colors = PackedColorArray([Color(0.6, 0.02, 0.0, 0.0), Color(0.6, 0.02, 0.0, 0.28), Color(0.42, 0.0, 0.0, 0.95)])
	var picture := GradientTexture2D.new()
	picture.gradient = rim
	picture.fill = GradientTexture2D.FILL_RADIAL
	picture.fill_from = Vector2(0.5, 0.5)
	picture.fill_to = Vector2(1.0, 1.0)
	texture = picture
	hide()


func _process(delta: float) -> void:
	var hero: Dictionary = world.units.get(world.effects.purse, {})
	var share: float = hero.hp / hero.max_hp if hero.get("hp", 0.0) > 0.0 else 1.0
	if world.effects.purse == _who:
		_pain = minf(_pain + 2.2 * maxf(_share - share, 0.0), 1.0)
	else:
		_who = world.effects.purse
		_pain = 0.0
	_share = share
	_pain = maxf(_pain - 1.5 * delta, 0.0)
	var danger := clampf(1.0 - share / CLOSE, 0.0, 1.0) * (0.75 + 0.25 * sin(0.006 * Time.get_ticks_msec()))
	modulate.a = minf(maxf(_pain, danger), DEEP)
	visible = modulate.a > 0.02
