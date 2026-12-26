class_name Figure
extends Node3D
## One unit in the world: its model, what it is doing, and the marks on the ground around it.

const SKIN := preload("res://shaders/figure.gdshader")
const PERSON := preload("res://shaders/person.gdshader")
const THINGS := preload("res://shaders/things.tres")
const CONTOUR := preload("res://shaders/contour.gdshader")
const SHADOW := preload("res://shaders/shadow.gdshader")
const CRYSTAL := preload("res://shaders/crystal.gdshader")
const HALO := preload("res://shaders/halo.gdshader")
const TURN := 14.0  ## how fast a figure turns
const FLASH := 0.14
const AIMS := 1.1  ## seconds that a character keeps aiming: a little longer than from shot to shot
const BEHIND := 1.8  ## what is further around than this is aimed at while running backwards

## What each unit looks like. `cloth` are the hues that take the team's colour. A cast in `whole`
## moves the legs too, even on the run.
const LOOKS := {
	"kestrel": {
		"model": "res://assets/characters/kestrel.glb", "size": 1.2, "face": 2.16,
		"skin": "res://assets/characters/kestrel.webp", "whole": ["ability_2"],
	},
	"bastion": {
		"model": "res://assets/characters/bastion.glb", "size": 1.3, "face": 2.16,
		"skin": "res://assets/characters/bastion.webp", "whole": ["ability_1", "ability_2"],
	},
	"willow": {
		"model": "res://assets/characters/willow.glb", "size": 1.16, "face": 2.16,
		"skin": "res://assets/characters/willow.webp", "whole": ["ability_1", "ability_2"],
		"muzzle": Vector3(0, 2.2, 1.5),  # the light in her staff
	},
	"minion": {
		"model": "res://assets/characters/guard.glb", "size": 0.76, "face": 2.16,
		"skin": "res://assets/characters/guard.webp",
	},
	"shooter": {
		"model": "res://assets/characters/acolyte.glb", "size": 0.76, "face": 2.16,
		"skin": "res://assets/characters/acolyte.webp", "muzzle": Vector3(0, 2.37, 1.84),  # the tip of the staff
	},
	"camp": {
		"model": "res://assets/characters/barbarian.glb", "size": 1.3,
		"cloth": Vector2(0.50, 0.62),
	},
	"warden": {
		"model": "res://assets/characters/skeleton_warrior.glb", "size": 2.1,
		"cloth": Vector2(0.85, 0.98),
	},
}
const TOWERS := [
	"res://assets/world/building_tower_A_blue.gltf",
	"res://assets/world/building_tower_A_red.gltf",
]
const CASTLES := [
	"res://assets/world/building_castle_blue.gltf",
	"res://assets/world/building_castle_red.gltf",
]
const RUIN := "res://assets/world/building_destroyed.gltf"

var height := 2.2  ## where the bar above it belongs
var face := 1.8  ## how high its eyes are
var muzzle := Vector3(0, 1.2, 0)  ## where its shots begin, before it turns
var _look := {}
var _model: Node3D
var _motion: Motion
var _skin: ShaderMaterial
var _passes: Array[ShaderMaterial] = []  ## all that draw its body: its skin, a contour, a shadow
var seen := true  ## by the camera
var cheers := false  ## its team has won
var _wait := 0.0  ## seconds that its animation is behind
var _calm_step := 0.0  ## seconds between two steps of its animation
var _aim := 0.0  ## the direction of its last attack
var _aiming := 0.0  ## seconds that it still aims there
var _twist := 0.0  ## of its upper body against its legs
var _wind := 0.0  ## that pulls at its cape
var _hit := 0.0
var _painted := false
var _floats := 5.9  ## where the crystal of a building hangs
var _time := 0.0
var _crystal: Node3D
var _shield: Node3D
var _power: Node3D
var _stars: Node3D


## `painted`: the world is a picture, and buildings are in it.
func _init(unit: Dictionary, painted := false) -> void:
	var team := int(unit.team)
	_painted = painted
	match unit.kind:
		"tower": _build_tower(team, unit)
		"base": _build_castle(team, unit)
		"hero": _build_body(LOOKS[unit.hero], team)
		"minion": _build_body(LOOKS["shooter" if unit.reach > 1.0 else "minion"], team)
		_: _build_body(LOOKS[unit.kind], team)
	_calm_step = 0.0 if unit.kind == "hero" else 1.0 / 32.0
	_wait = randf() * _calm_step  # not all in the same frame
	if unit.kind == "hero":
		add_child(_at(0.05, Shapes.ring(0.85, Color(Palette.TEAM[team], 0.9), 0.045, 0.2, 0.0, 0.0 if _painted else 0.5)))
		_shield = _at(1.1, Shapes.bubble(1.45, Color(Palette.PALE[team], 0.9)))
		_power = _at(0.06, Shapes.ring(1.3, Palette.GOLD, 0.12, 0.35, 8.0))
		_stars = _circle_of_stars()
		for extra: Node3D in [_shield, _power, _stars]:
			extra.hide()
			add_child(extra)


func _build_body(look: Dictionary, team: int) -> void:
	_look = look
	_model = Shapes.kept(look.model).instantiate()
	_model.scale = Vector3.ONE * look.size
	add_child(_model)
	height = 2.55 * look.size
	face = look.get("face", 1.79) * look.size
	muzzle = look.get("muzzle", Vector3(0, 1.15, 0.7)) * look.size
	var body: MeshInstance3D = _model.find_children("*", "MeshInstance3D")[0]
	_skin = ShaderMaterial.new()
	_skin.set_shader_parameter("team", Palette.TEAM[team].lerp(Palette.DEEP[team], 0.35 if look.has("skin") else 0.0))
	if look.has("skin"):
		_skin.shader = PERSON
		_skin.set_shader_parameter("skin", Shapes.kept(look.skin))
		_skin.set_shader_parameter("notes", Backdrop.notes)
	else:
		_skin.shader = SKIN
		_skin.set_shader_parameter("skin", body.mesh.surface_get_material(0).albedo_texture)
		_skin.set_shader_parameter("cloth", look.cloth)
	body.material_override = _skin
	_passes = [_skin]
	if look.has("skin"):
		_add_pass(CONTOUR)
	if _painted:  # its shadow is the same shape again, pressed flat onto the ground
		var shadow := _add_pass(SHADOW)
		shadow.set_shader_parameter("notes", Backdrop.notes)
		shadow.set_shader_parameter("to_sun", Backdrop.TO_SUN)
		body.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_motion = Motion.new(_model)
	if look.size < 0.9:  # heroes and creatures have a ring of their own
		add_child(_at(0.04, Shapes.ring(0.62, Color(Palette.TEAM[team], 0.6), 0.04, 0.2, 0.0, 0.5)))


func _add_pass(shader: Shader) -> ShaderMaterial:
	var made := ShaderMaterial.new()
	made.shader = shader
	_passes[-1].next_pass = made
	_passes.append(made)
	return made


## The client's part of a painted building: the crystal that hangs in it.
func _build_crystal(team: int, unit: Dictionary, size: float) -> void:
	_crystal = Node3D.new()
	_model = _crystal
	var stone := Shapes.thing(Shapes.crystal(size), Shapes.paint(CRYSTAL, {"color": Palette.TEAM[team]}))
	stone.scale = Vector3(0.8, 0.8, 0.8)
	_crystal.add_child(stone)
	for i in 3:  # splinters that circle it
		var splinter := Shapes.thing(Shapes.crystal(0.26 * size), stone.material_override)
		splinter.position = Vector3(cos(i * TAU / 3), 0.25 * (i - 1), sin(i * TAU / 3)) * size * 0.85
		_crystal.add_child(splinter)
	var halo := Shapes.thing(QuadMesh.new(), Shapes.paint(HALO, {"color": Palette.TEAM[team]}))
	halo.mesh.size = Vector2.ONE * 4.5 * size
	halo.basis = World.FACING
	halo.position = Vector3(0, _floats, 0)
	add_child(halo)
	add_child(_at(_floats, _crystal))
	add_child(_at(0.045, Shapes.ring(unit.reach + unit.radius, Color(Palette.TEAM[team], 0.4), 0.04, 0.0, 40.0)))


func _build_tower(team: int, unit: Dictionary) -> void:
	if _painted:
		_floats = 5.0
		height = 7.4
		muzzle = Vector3(0, 5.2, 0)
		_build_crystal(team, unit, 0.95)
		return
	_model = Shapes.kept(TOWERS[team]).instantiate()
	_model.scale = Vector3(2.5, 2.3, 2.5)
	add_child(_model)
	_paint(_model)
	_crystal = _at(5.9, Shapes.light(Shapes.crystal(1.0), Palette.TEAM[team], 0.55))
	add_child(_crystal)
	height = 8.2
	muzzle = Vector3(0, 6.0, 0)
	add_child(_at(0.045, Shapes.ring(unit.reach + unit.radius, Color(Palette.TEAM[team], 0.5), 0.05, 0.0, 40.0)))


func _build_castle(team: int, unit: Dictionary) -> void:
	if _painted:
		_floats = 2.5
		height = 5.6
		muzzle = Vector3(0, 3.0, 0)
		_build_crystal(team, unit, 1.35)
		_shield = _at(1.6, Shapes.bubble(3.5, Color(Palette.TEAM[team], 0.45)))
		add_child(_shield)
		return
	_model = Shapes.kept(CASTLES[team]).instantiate()
	_model.scale = Vector3.ONE * 1.7
	_model.rotation.y = PI / 2 if team == 0 else -PI / 2
	add_child(_model)
	_paint(_model)
	height = 7.6
	muzzle = Vector3(0, 4.0, 0)
	_shield = _at(2.4, Shapes.bubble(4.2, Color(Palette.TEAM[team], 0.55)))
	add_child(_shield)
	add_child(_at(0.045, Shapes.ring(unit.reach + unit.radius, Color(Palette.TEAM[team], 0.5), 0.05, 0.0, 40.0)))


## In the same light as the rest of the world.
func _paint(building: Node3D) -> void:
	for part: MeshInstance3D in building.find_children("*", "MeshInstance3D", true, false):
		part.mesh = Shapes.coloured(part.mesh)
		part.material_override = THINGS


func _circle_of_stars() -> Node3D:
	var circle := Node3D.new()
	for i in 5:
		var star := Shapes.light(Shapes.ball(0.12), Palette.GOLD, 3.0)
		star.position = Vector3(cos(i * TAU / 5), 0, sin(i * TAU / 5)) * 0.65
		circle.add_child(star)
	return _at(2.5, circle)


static func _at(y: float, node: Node3D) -> Node3D:
	node.position.y = y
	return node


## Bring everything up to date. `ahead` is where the unit looks, in world units. `speed` is how far it
## walks in a second of real time.
func show_state(unit: Dictionary, spot: Vector2, ahead: Vector2, speed: float, guarded: bool, delta: float) -> void:
	position = Vector3(spot.x, 0, spot.y)
	_time += delta
	if _hit > 0.0:
		_hit = maxf(_hit - delta, 0.0)
		_tint()
	if _crystal:
		_crystal.rotation.y += delta
		_crystal.position.y = _floats + 0.12 * sin(_time * 2.0)
	if unit.kind == "base":
		_shield.visible = guarded
		return
	if _motion == null:
		return
	_stand_or_run(atan2(ahead.x, ahead.y), speed / _look.size, delta)
	_move(delta)
	if unit.kind == "hero":
		_shield.visible = unit.shield > 0.0
		_power.visible = unit.strong > 0.0
		_stars.visible = unit.held > 0.0
		_stars.rotation.y += 5.0 * delta


## The legs follow the way, the upper body the aim. Whoever shoots at a pursuer runs backwards.
func _stand_or_run(way: float, pace: float, delta: float) -> void:
	_aiming -= delta
	var twist := 0.0
	if pace == 0.0:
		_motion.be("cheer" if cheers else "idle")
		if _aiming > 0.0:
			way = _aim
	else:
		if _aiming > 0.0:
			twist = angle_difference(way, _aim)
			if absf(twist) > BEHIND:
				way += PI
				pace = -pace
				twist = angle_difference(way, _aim)
		_motion.be("run", pace)
	_model.rotation.y = lerp_angle(_model.rotation.y, way, 1.0 - exp(-TURN * delta))
	_twist = lerpf(_twist, twist, 1.0 - exp(-TURN * delta))
	var wind := move_toward(_wind, clampf(pace / 4.0, 0.0, 1.0), 3.0 * delta)
	if wind != _wind:
		_wind = wind
		for drawn in _passes:
			drawn.set_shader_parameter("wind", wind)


## Moving the bones of a crowd is much of the work for a picture. Heroes do it in every frame, all
## others in every second one, and nobody whom the camera does not see.
func _move(delta: float) -> void:
	_wait += delta
	if _wait >= _calm_step:
		if seen:
			_motion.move(_wait, _twist)
		_wait = 0.0


func hit() -> void:
	_hit = FLASH
	_tint()
	if _motion:
		_motion.flinch()


func attack(at: Vector2) -> void:
	if _motion:
		_act("attack", at)


func cast(ability: int, at: Vector2) -> void:
	if _motion:
		_act("ability_%d" % ability, at)


## Where its shots leave from, in the world.
func hand() -> Vector3:
	return position + (muzzle.rotated(Vector3.UP, _aim) if _motion else muzzle)


## The last thing it does. It removes itself. `hurry` is the speed of the match.
func fall(hurry: float) -> void:
	for child in get_children():
		if child != _model:
			child.queue_free()
	if _motion == null:
		_collapse()
		return
	_motion.die(clampf(1.3 * hurry, 1.3, 6.0))
	_hit = 0.0  # nothing takes the shine away after this
	_tint()
	var end := create_tween()
	end.tween_interval(1.5 / maxf(hurry, 1.0))
	end.tween_property(self, "position:y", -1.2, 0.8 / maxf(hurry, 1.0))
	end.tween_callback(queue_free)


## A building sinks, and leaves its ruin behind until the next match.
func _collapse() -> void:
	if _painted:  # the picture shows the ruin
		_model.queue_free()
		return
	var ruin: Node3D = Shapes.kept(RUIN).instantiate()
	ruin.scale = Vector3.ONE * 2.4
	add_child(ruin)
	var end := create_tween()
	end.tween_property(_model, "position:y", -9.0, 1.1).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	end.tween_callback(_model.queue_free)


func _act(title: String, at: Vector2) -> void:
	_aim = atan2(at.x, at.y)
	_aiming = AIMS
	_motion.act(title, title in _look.get("whole", []))


func _tint() -> void:
	if _skin:
		_skin.set_shader_parameter("hit", _hit / FLASH)
