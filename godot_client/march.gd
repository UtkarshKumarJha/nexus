class_name March
extends RefCounted
## Moves one soldier. It has the same face as Motion, but no bones: it only knows which moments of
## which clips to show, and the graphics chip does the rest (ranks.gd, ranks.gdshaderinc).

const RATE := 30.0  ## as in import_body.gd
const NUMBERS := 8  ## that the shader gets for each soldier

static var _drills := {}  ## model -> what import_body.gd has prepared, or nothing

var model: String
var worn := randi_range(0, 7)  ## how dirty it is
var wind := 0.0
var hit := 0.0
var gone := 0.0  ## how much of it has turned into light
var dead := false
var _clips: Dictionary
var _state := ""
var _pace := 1.0
var _clip := ""  ## what the legs do, and the arms unless they have something else to do
var _at := 0.0  ## seconds in it
var _before := 0.0  ## the moment shown when that began
var _fade := 1.0  ## how far it has taken over from that
var _fades := 0.15  ## seconds that this takes
var _arms := ""  ## what the arms do instead
var _arms_at := 0.0
var _arms_out := 0.15  ## seconds in which they come back
var _since_hit := Motion.FLINCH
var _twist := 0.0
var _glance := 0.0


static func drill(which: String) -> Dictionary:
	if not _drills.has(which):
		var scene: Node = Shapes.kept(which).instantiate()
		_drills[which] = scene.get_meta("drill", {})
		scene.free()
	return _drills[which]


func _init(which: String) -> void:
	model = which
	_clips = drill(which).clips
	be("idle")
	_at = randf()  # not all in step


func has_animation(title: String) -> bool:
	return _clips.has(title)


func be(state: String, pace := 1.0) -> void:
	_pace = clampf(pace, -Motion.FASTEST, Motion.FASTEST)
	if state != _state:
		_state = state
		_go_on(state, 0.15)


func runs() -> bool:
	return _state == "run"


func act(title: String, whole := false) -> void:
	_arms = title
	_arms_at = 0.0
	_arms_out = 0.15
	if whole or _state == "idle":
		_go_on(title, 0.05)


func flinch() -> void:
	if _since_hit >= Motion.FLINCH and _arms == "":
		_since_hit = 0.0
		_arms = "hit"
		_arms_at = 0.0
		_arms_out = 0.2


func die(pace: float) -> void:
	dead = true
	_arms = ""
	be("death", pace)


func move(delta: float, twist := 0.0, glance := 0.0, _hang := 0.0) -> void:
	_since_hit += delta
	_twist = twist
	_glance = glance
	_fade = minf(_fade + delta / _fades, 1.0)
	_at += delta * (_pace if _clip == _state else 1.0)
	if _clip != _state and _at >= _long(_clip) - 0.12:  # a blow is over
		_go_on(_state, 0.12)
	if _arms:
		_arms_at += delta
		if _arms_at >= _long(_arms):
			_arms = ""


## For the shader: what it does, then how.
func numbers() -> Array[float]:
	var strong := 0.0
	if _arms:
		strong = clampf(minf(_arms_at / 0.05, (_long(_arms) - _arms_at) / _arms_out), 0.0, 1.0)
	return [
		_row(_clip, _at), _before, worn + 0.99 * _fade, _row(_arms, _arms_at) if _arms else 0.0,
		-gone if dead else strong, _twist, _glance, roundf(15.0 * wind) + 0.99 * hit,
	]


func _go_on(clip: String, seconds: float) -> void:
	_before = _row(_clip, _at) if _clip else 0.0
	_fade = 0.0 if _clip else 1.0
	_fades = seconds
	_clip = clip
	_at = 0.0


func _long(clip: String) -> float:
	return _clips[clip][1] / RATE


## The place of a moment in the picture with all of them.
func _row(clip: String, at: float) -> float:
	var known: Array = _clips[clip]
	return known[0] + (clampf(at * RATE, 0.0, known[1]) if known[2] else fposmod(at * RATE, known[1]))
