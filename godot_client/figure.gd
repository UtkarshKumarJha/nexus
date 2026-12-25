class_name Figure
extends Node3D
## One unit in the world: its model, what it is doing, and the marks on the ground around it.

const SKIN := preload("res://shaders/figure.gdshader")
const TURN := 14.0  ## how fast a figure turns
const FLASH := 0.14
const LOOPS := ["Idle", "Running_A", "2H_Melee_Idle", "Idle_Combat", "Walking_D_Skeletons"]

## What each unit looks like. `cloth` are the hues that take the team's colour. Attacks and casts are
## [animation, seconds to skip, speed].
const LOOKS := {
	"kestrel": {
		"model": preload("res://assets/characters/ranger.glb"), "size": 1.0, "cloth": Vector2(0.40, 0.53),
		"idle": "Idle", "walk": "Running_A", "die": "Death_A", "attack": ["2H_Ranged_Shoot", 0.1, 1.4],
		"casts": [["Throw", 0.35, 1.5], ["Dodge_Forward", 0.0, 1.8]],
	},
	"bastion": {
		"model": preload("res://assets/characters/knight.glb"), "size": 1.12, "cloth": Vector2(0.93, 1.03),
		"idle": "Idle", "walk": "Running_A", "die": "Death_A",
		"attack": ["1H_Melee_Attack_Slice_Diagonal", 0.35, 1.5],
		"casts": [["1H_Melee_Attack_Chop", 0.35, 1.3], ["Block", 0.0, 1.0]],
	},
	"willow": {
		"model": preload("res://assets/characters/mage.glb"), "size": 0.98, "cloth": Vector2(0.62, 0.97),
		"idle": "Idle", "walk": "Running_A", "die": "Death_A", "attack": ["Spellcast_Shoot", 0.3, 1.6],
		"casts": [["Spellcast_Shoot", 0.25, 1.2], ["Spellcast_Raise", 0.2, 1.3]],
	},
	"minion": {
		"model": preload("res://assets/characters/skeleton.glb"), "size": 0.66, "cloth": Vector2(0.85, 0.98),
		"idle": "Idle_Combat", "walk": "Walking_D_Skeletons", "die": "Death_C_Skeletons",
		"attack": ["1H_Melee_Attack_Chop", 0.3, 1.4], "casts": [],
	},
	"shooter": {
		"model": preload("res://assets/characters/skeleton_mage.glb"), "size": 0.66,
		"cloth": Vector2(0.85, 0.98), "idle": "Idle_Combat", "walk": "Walking_D_Skeletons",
		"die": "Death_C_Skeletons", "attack": ["Spellcast_Shoot", 0.3, 1.5], "casts": [],
	},
	"camp": {
		"model": preload("res://assets/characters/barbarian.glb"), "size": 1.3, "cloth": Vector2(0.50, 0.62),
		"idle": "2H_Melee_Idle", "walk": "Running_A", "die": "Death_A",
		"attack": ["2H_Melee_Attack_Chop", 0.4, 1.4], "casts": [],
	},
	"warden": {
		"model": preload("res://assets/characters/skeleton_warrior.glb"), "size": 2.1,
		"cloth": Vector2(0.85, 0.98), "idle": "Idle_Combat", "walk": "Walking_D_Skeletons",
		"die": "Death_C_Skeletons", "attack": ["2H_Melee_Attack_Slice", 0.4, 1.2], "casts": [],
	},
}
const TOWERS := [
	preload("res://assets/world/building_tower_base_blue.gltf"),
	preload("res://assets/world/building_tower_base_red.gltf"),
]
const CASTLES := [
	preload("res://assets/world/building_castle_blue.gltf"),
	preload("res://assets/world/building_castle_red.gltf"),
]
const RUIN := preload("res://assets/world/building_destroyed.gltf")

var height := 2.2  ## where the bar above it belongs
var muzzle := Vector3(0, 1.2, 0)  ## where its shots begin, before it turns
var _look := {}
var _model: Node3D
var _player: AnimationPlayer
var _skin: ShaderMaterial
var seen := true  ## by the camera
var _wait := 0.0  ## seconds that its animation is behind
var _calm_step := 0.0  ## seconds between two steps of its animation
var _busy := 0.0  ## seconds until an attack or a cast has been shown
var _hit := 0.0
var _time := 0.0
var _crystal: Node3D
var _shield: Node3D
var _power: Node3D
var _stars: Node3D


func _init(unit: Dictionary) -> void:
	var team := int(unit.team)
	match unit.kind:
		"tower": _build_tower(team, unit)
		"base": _build_castle(team, unit)
		"hero": _build_body(LOOKS[unit.hero], team)
		"minion": _build_body(LOOKS["shooter" if unit.reach > 1.0 else "minion"], team)
		_: _build_body(LOOKS[unit.kind], team)
	_calm_step = 0.0 if unit.kind == "hero" else 1.0 / 32.0
	_wait = randf() * _calm_step  # not all in the same frame
	if unit.kind == "hero":
		add_child(_at(0.05, Shapes.ring(0.85, Color(Palette.TEAM[team], 0.95), 0.09, 0.3)))
		_shield = _at(1.1, Shapes.bubble(1.45, Color(Palette.PALE[team], 0.9)))
		_power = _at(0.06, Shapes.ring(1.3, Palette.GOLD, 0.12, 0.35, 8.0))
		_stars = _circle_of_stars()
		for extra: Node3D in [_shield, _power, _stars]:
			extra.hide()
			add_child(extra)


func _build_body(look: Dictionary, team: int) -> void:
	_look = look
	_model = look.model.instantiate()
	_model.scale = Vector3.ONE * look.size
	add_child(_model)
	height = 2.55 * look.size
	muzzle = Vector3(0, 1.15, 0.7) * look.size
	_player = _model.find_child("AnimationPlayer")
	for title: String in LOOPS:
		if _player.has_animation(title):
			_player.get_animation(title).loop_mode = Animation.LOOP_LINEAR
	var body: MeshInstance3D = _model.find_children("*", "MeshInstance3D")[0]
	_skin = ShaderMaterial.new()
	_skin.shader = SKIN
	_skin.set_shader_parameter("skin", body.mesh.surface_get_material(0).albedo_texture)
	_skin.set_shader_parameter("team", Palette.TEAM[team])
	_skin.set_shader_parameter("cloth", look.cloth)
	body.material_override = _skin
	_player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	_player.play(look.idle)
	_player.seek(randf() * 0.8, true)


func _build_tower(team: int, unit: Dictionary) -> void:
	_model = TOWERS[team].instantiate()
	_model.scale = Vector3(2.5, 2.3, 2.5)
	add_child(_model)
	_calm(_model)
	_crystal = _at(5.9, Shapes.light(Shapes.crystal(1.0), Palette.TEAM[team], 0.55))
	add_child(_crystal)
	height = 8.2
	muzzle = Vector3(0, 6.0, 0)
	add_child(_at(0.045, Shapes.ring(unit.reach + unit.radius, Color(Palette.TEAM[team], 0.5), 0.05, 0.09, 40.0)))


func _build_castle(team: int, unit: Dictionary) -> void:
	_model = CASTLES[team].instantiate()
	_model.scale = Vector3.ONE * 1.7
	_model.rotation.y = PI / 2 if team == 0 else -PI / 2
	add_child(_model)
	_calm(_model)
	height = 7.6
	muzzle = Vector3(0, 4.0, 0)
	_shield = _at(2.4, Shapes.bubble(4.2, Color(Palette.TEAM[team], 0.55)))
	add_child(_shield)
	add_child(_at(0.05, Shapes.ring(unit.radius + 1.6, Color(Palette.TEAM[team], 0.9), 0.1, 0.2)))


## Sun on pale walls is dazzling next to everything else.
func _calm(building: Node3D) -> void:
	for part: MeshInstance3D in building.find_children("*", "MeshInstance3D", true, false):
		var paint: BaseMaterial3D = part.mesh.surface_get_material(0).duplicate()
		paint.albedo_color = Color("b9b4ac")
		part.material_override = paint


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


## Bring everything up to date. `ahead` is where the unit looks, in world units.
func show_state(unit: Dictionary, spot: Vector2, ahead: Vector2, walking: bool, guarded: bool, delta: float) -> void:
	position = Vector3(spot.x, 0, spot.y)
	_time += delta
	_busy -= delta
	if _hit > 0.0:
		_hit = maxf(_hit - delta, 0.0)
		_tint()
	if _crystal:
		_crystal.rotation.y += delta
		_crystal.position.y = 5.9 + 0.12 * sin(_time * 2.0)
	if unit.kind == "base":
		_shield.visible = guarded
		return
	if _player == null:
		return
	_model.rotation.y = lerp_angle(_model.rotation.y, atan2(ahead.x, ahead.y), 1.0 - exp(-TURN * delta))
	if _busy <= 0.0:
		_play(_look.walk if walking else _look.idle, 0.15)
	_move(delta)
	if unit.kind == "hero":
		_shield.visible = unit.shield > 0.0
		_power.visible = unit.strong > 0.0
		_stars.visible = unit.held > 0.0
		_stars.rotation.y += 5.0 * delta


## Moving the bones of a crowd is much of the work for a picture. Heroes do it in every frame, all
## others in every second one, and nobody whom the camera does not see.
func _move(delta: float) -> void:
	_wait += delta
	if _wait >= _calm_step:
		if seen:
			_player.advance(_wait)
		_wait = 0.0


func hit() -> void:
	_hit = FLASH
	_tint()


func attack() -> void:
	if _player:
		_act(_look.attack)


func cast(ability: int) -> void:
	if _player and _look.casts.size() >= ability:
		_act(_look.casts[ability - 1])


## Where its shots leave from, in the world.
func hand() -> Vector3:
	return position + (muzzle.rotated(Vector3.UP, _model.rotation.y) if _player else muzzle)


## The last thing it does. It removes itself. `hurry` is the speed of the match.
func fall(hurry: float) -> void:
	for child in get_children():
		if child != _model:
			child.queue_free()
	if _player == null:
		_collapse()
		return
	_player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_IDLE
	_play(_look.die, 0.05, clampf(1.3 * hurry, 1.3, 6.0))
	var end := create_tween()
	end.tween_interval(1.5 / maxf(hurry, 1.0))
	end.tween_property(self, "position:y", -1.2, 0.8 / maxf(hurry, 1.0))
	end.tween_callback(queue_free)


## A building sinks, and leaves its ruin behind until the next match.
func _collapse() -> void:
	var ruin: Node3D = RUIN.instantiate()
	ruin.scale = Vector3.ONE * 2.4
	add_child(ruin)
	var end := create_tween()
	end.tween_property(_model, "position:y", -9.0, 1.1).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	end.tween_callback(_model.queue_free)


func _act(what: Array) -> void:
	_player.stop()
	_player.play(what[0], 0.05, what[2])
	_player.seek(what[1])
	_busy = minf((_player.current_animation_length - what[1]) / what[2], 0.55)


func _play(title: String, blend: float, pace := 1.0) -> void:
	if _player.current_animation != title:
		_player.play(title, blend, pace)


func _tint() -> void:
	if _skin:
		_skin.set_shader_parameter("hit", _hit / FLASH)
