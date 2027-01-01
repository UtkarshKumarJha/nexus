class_name Figure
extends Node3D
## One unit in the world: its model, what it is doing, and the marks on the ground around it.

const PERSON := preload("res://shaders/person.gdshader")
const LEAVING := preload("res://shaders/person_leaving.gdshader")
const CONTOUR := preload("res://shaders/contour.gdshader")
const SHADE := preload("res://shaders/shade.gdshader")
const SHADOW := preload("res://shaders/shadow.gdshader")
const THINGS := preload("res://shaders/things.tres")
const CRYSTAL := preload("res://shaders/crystal.gdshader")
const POOL := preload("res://shaders/pool.gdshader")
const SMOKE := preload("res://shaders/smoke.gdshader")
const PUFFS := preload("res://assets/effects/dust.webp")
const PATTERN := preload("res://assets/world/pattern.png")
const HEARTS := [  ## what the pool of a base is made of
	{"deep": Color("04213f"), "color": Color("1590d8"), "hot": Color("d8fbff"), "crust": 0.0, "pattern": PATTERN},
	{"deep": Color("2a0b08"), "color": Color("f0500e"), "hot": Color("ffe08a"), "crust": 1.0, "pattern": PATTERN},
]
const HALO := preload("res://shaders/halo.gdshader")
const OUTLINES := -55  ## they show the ground, so shadows come before, and marks and fog after
const LEANS := 0.055  ## radians for each body length a second that is gained or lost at once
const MOST := 0.24  ## and no further, or it would fall
const TOUCHES := 0.18  ## how high a heel is, in a body of size 1, when the foot comes down
const TURN := 14.0  ## how fast a figure turns
const FLASH := 0.14
const SHOVE := 1.0  ## world units that a blow which takes all health pushes a body back
const SPRING := 10.0  ## it is furthest after 1 / SPRING seconds: when the shot arrives
const AIMS := 1.1  ## seconds that a character keeps aiming: a little longer than from shot to shot
const LIES := 1.5  ## seconds from the fall until a body turns into light
const DISSOLVES := 1.0
const EMBER := Color(1.0, 0.55, 0.2)  ## what soldiers and creatures leave
const CASTS := {1: "ability_1", 2: "ability_2", 3: "ultimate", 4: "heal", 5: "heal"}  ## and the clip of each
const HOVERS := 0.55  ## how high a hero has risen when it leaves for home
const BEHIND := 1.8  ## what is further around than this is aimed at while running backwards
const NECK := 1.1  ## how far a head turns, in radians

## What each unit looks like. A cast in `whole` moves the legs too, even on the run.
const LOOKS := {
	"kestrel": {
		"model": "res://assets/characters/kestrel.glb", "size": 1.38, "face": 2.16,
		"skin": "res://assets/characters/kestrel.webp", "whole": ["ability_2"],
	},
	"bastion": {
		"model": "res://assets/characters/bastion.glb", "size": 1.48, "face": 2.16,
		"skin": "res://assets/characters/bastion.webp", "whole": ["ability_1", "ability_2", "ultimate"],
		"shield": [Vector3(0, 0, -0.55), Vector3(0, 0, 0.55)],
	},
	"willow": {
		"model": "res://assets/characters/willow.glb", "size": 1.34, "face": 2.16,
		"skin": "res://assets/characters/willow.webp", "whole": ["ability_1", "ability_2", "ultimate"],
		"light": Vector3(0.45, 0.46, 0.75),  # in her staff, seen from the hand that holds it
	},
	"guard": {
		"model": "res://assets/characters/guard.glb", "size": 0.76, "face": 2.16,
		"skin": "res://assets/characters/guard.webp",
	},
	"veteran": {
		"model": "res://assets/characters/veteran.glb", "size": 0.76, "face": 2.16,
		"skin": "res://assets/characters/veteran.webp",
	},
	"bulwark": {
		"model": "res://assets/characters/bulwark.glb", "size": 0.76, "face": 2.16,
		"skin": "res://assets/characters/bulwark.webp",
	},
	"shooter": {
		"model": "res://assets/characters/acolyte.glb", "size": 0.76, "face": 2.16,
		"skin": "res://assets/characters/acolyte.webp", "muzzle": Vector3(0, 2.37, 1.84),  # the tip of the staff
	},
	"camp": {
		"model": "res://assets/characters/mossback.glb", "size": 1.2, "face": 2.16,
		"skin": "res://assets/characters/mossback.webp",
	},
	"warden": {
		"model": "res://assets/characters/warden.glb", "size": 1.95, "face": 2.16,
		"skin": "res://assets/characters/warden.webp",
	},
}
const CHAMPION := 1.45  ## how much larger the one is who leads a wave past a fallen tower
const FRONT := ["guard", "veteran", "bulwark"]  ## who fights in the front row of a wave
static var recall_time := 3.0  ## as the server says
static var second := {}  ## the ids of heroes in their second costume, because a teammate wears the first
var lift := 0.0  ## how high it is in the air, on a leap
var height := 2.2  ## where the bar above it belongs
var face := 1.8  ## how high its eyes are
var muzzle := Vector3(0, 1.2, 0)  ## where its shots begin, before it turns
var _look := {}
var _model: Node3D
var _motion  ## a Motion, or the March of a soldier
var march: March  ## only of a soldier, whom Ranks draws
var skin: Texture2D
var team := 0
var _skin: ShaderMaterial
var _smoke: MultiMeshInstance3D  ## of a building, like the next two
var _fires: MultiMeshInstance3D
var _lost := 0.0  ## share of its health
var _danger: MeshInstance3D  ## how far a building shoots
var threatens := false  ## an enemy hero is near or in there
var _warns := 0.0  ## how visible that is
var _shade: ShaderMaterial  ## draws where its shadow falls
var _outline: ShaderMaterial
var seen := true  ## by the camera
var cheers := false  ## its team has won
var _mark: MeshInstance3D  ## the ring of a hero, with a gem for each item
var _items := 0
var _wait := 0.0  ## seconds that its animation is behind
var _calm_step := 0.0  ## seconds between two steps of its animation
var _aim := 0.0  ## the direction of its last attack
var _aiming := 0.0  ## seconds that it still aims there
var _twist := 0.0  ## of its upper body against its legs
var gaze := Vector2.ZERO  ## the way to whom it watches, or nothing
var _glance := 0.0  ## of its head against its body
var _idea := 0.0  ## where it looks when there is nobody to watch, against its body
var _bored := 0.0  ## seconds until it looks elsewhere
var _going := Vector2.ZERO  ## how it was moving until a moment ago: weight takes time to follow
var _lean := Vector2.ZERO  ## x and z of the world
var stepped := false  ## a foot has just come down
var foot := Vector3.ZERO  ## and there, seen from the middle of the body
var _left := false  ## it was the left one
var _cloth: Cloth  ## none for soldiers, whose cloth only knows how fast they run
var _hit := 0.0
var _sting := 1.0  ## how bright the last blow made it
var _second := false  ## the last attack was the other one of two
var _holds := 0.0  ## seconds that a heavy blow still stops it
var _blow := Vector2.ZERO  ## the way of the last one
var _shove := Vector2.ZERO  ## how far blows have pushed the body, which swings back
var _pace := Vector2.ZERO  ## of that, in each second
var _floats := 5.0  ## where the crystal of a building hangs
var _time := 0.0
var _crystal: Node3D
var _shield: Node3D
var _power: Node3D
var _thorns: Node3D
var _whirl: Node3D
var _hang := 0.0  ## how far somebody is bent forward who is stunned
var _way_home: Node3D
var _cracks: Node3D
var _leaving := false  ## for home


func _init(unit: Dictionary) -> void:
	team = int(unit.team)
	match unit.kind:
		"tower": _build_tower(team, unit)
		"base": _build_castle(team, unit)
		"hero":
			var look: Dictionary = LOOKS[unit.hero]
			if second.has(int(unit.id)):
				look = look.duplicate()
				look.skin = look.skin.replace(".webp", "_2.webp")
			_build_body(look)
		"minion" when unit.get("champion"):
			var look: Dictionary = LOOKS["shooter" if unit.reach > 1.0 else "bulwark"].duplicate()
			look.size *= CHAMPION
			_build_body(look)
			add_child(_at(0.05, Shapes.ring(0.95, Color(Palette.TEAM[team], 0.95), 0.03, 0.9)))
			add_child(_at(0.06, Shapes.ring(1.15, Palette.GOLD, 0.04, 0.0, 12.0)))
		"minion": _build_body(LOOKS["shooter" if unit.reach > 1.0 else FRONT[int(unit.id) % 3]])
		_: _build_body(LOOKS[unit.kind])
	_calm_step = 0.0 if march or unit.kind == "hero" else 1.0 / 32.0
	_wait = randf() * _calm_step  # not all in the same frame
	if unit.kind == "hero":
		_skin.set_shader_parameter("stature", 1.0)
		_mark = Shapes.ring(0.88, Color(Palette.TEAM[team], 0.95), 0.016, 0.7)
		_mark.material_override.set_shader_parameter("ornate", true)
		add_child(_at(0.05, _mark))
		_shield = _at(1.1, Shapes.bubble(1.45, Color(Palette.PALE[team], 0.9)))
		_power = _at(0.06, Shapes.ring(1.3, Palette.GOLD, 0.05, 0.8, 8.0))
		_thorns = Shapes.thing(Shapes.thorns(), THINGS)
		_whirl = _at(face + 0.1, Shapes.thing(Shapes.whirl(), null))
		_way_home = _build_way_home(Palette.TEAM[team])
		_cracks = _build_cracks()
		for extra: Node3D in [_shield, _power, _thorns, _whirl, _way_home, _cracks]:
			extra.hide()
			add_child(extra)


## Nobody meets their double on their own side: called with everybody in a match.
static func hand_out_costumes(units: Array) -> void:
	second = {}
	var worn := {}
	var heroes := units.filter(func(unit: Dictionary) -> bool: return unit.has("hero"))
	heroes.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.id < b.id)
	for hero: Dictionary in heroes:
		if worn.has([hero.hero, int(hero.id) % 2]):
			second[int(hero.id)] = true
		worn[[hero.hero, int(hero.id) % 2]] = true


func _build_body(look: Dictionary) -> void:
	_look = look
	height = 3.0 * look.size  # above helmets and antlers: the bar must not hide a face
	face = look.face * look.size
	muzzle = look.get("muzzle", Vector3(0, 1.15, 0.7)) * look.size
	skin = Shapes.kept(look.skin)
	if March.drill(look.model):
		_model = Node3D.new()
		var stout := randf_range(0.93, 1.1)  # no two of a wave are quite the same
		_model.scale = look.size * Vector3(stout, randf_range(0.92, 1.08), stout)
		add_child(_model)
		march = March.new(look.model)
		_motion = march
		return
	_model = Shapes.kept(look.model).instantiate()
	_model.scale = Vector3.ONE * look.size
	add_child(_model)
	_skin = _paint_with(PERSON)
	_skin.set_shader_parameter("skin", skin)
	Backdrop.tell(_skin)
	_outline = _paint_with(CONTOUR)
	_outline.render_priority = OUTLINES
	_shade = _paint_with(SHADE)
	_shade.set_shader_parameter("to_sun", Backdrop.TO_SUN)  # the same shape again, pressed flat onto the ground
	_shade.next_pass = _outline
	for part: Array in [["Body", _skin], ["Hull", _shade]]:  # see import_body.gd
		var mesh: MeshInstance3D = _model.find_child(part[0])
		mesh.material_override = part[1]
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_model.add_child(shadow())
	_motion = Motion.new(_model)
	_motion.shield = look.get("shield", [Vector3(0, -9, 0), Vector3(0, -9, 1)])  # or far below
	_cloth = Cloth.new()


## The sheet on the ground that the shadow of a body is painted on.
static func shadow() -> MeshInstance3D:
	var sheet := Shapes.thing(Effects._quad(1.0), Shapes.paint(SHADOW, {"to_sun": Backdrop.TO_SUN, "notes": Backdrop.notes, "room": Backdrop.as_vector()}))
	sheet.material_override.render_priority = -60  # below the rims of figures and all marks
	sheet.custom_aabb = AABB(Vector3(-4, -4, -4), Vector3(8, 8, 8))
	return sheet


## What moves and turns with its body.
func body() -> Node3D:
	return _model


static func _paint_with(shader: Shader) -> ShaderMaterial:
	var made := ShaderMaterial.new()
	made.shader = shader
	return made


## The client's part of a building: the crystal that hangs in it. The rest is in the picture.
func _build_crystal(team: int, unit: Dictionary, size: float) -> void:
	_crystal = Node3D.new()
	_model = _crystal
	var stone := Shapes.thing(Shapes.crystal(size), Shapes.paint(CRYSTAL, {"color": Palette.TEAM[team], "pattern": PATTERN}))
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
	_danger = Shapes.ring(unit.reach + unit.radius, Color(Palette.TEAM[team], 0.0), 0.04, 0.0, 40.0)
	_danger.hide()
	add_child(_at(0.045, _danger))


## What a building shows of its wounds. Each spot is how far to the side, up, and towards the camera.
func _build_wounds(fires: Array[Vector3], smoke: Vector3, size: float) -> void:
	var flame := QuadMesh.new()
	flame.size = Vector2(1.0, 1.7) * size
	flame.center_offset = Vector3(0, 0.62, 0) * size
	_fires = _several(flame, Shapes.paint(Backdrop.FLAME, {"fire": Backdrop.FIRE, "pattern": PATTERN, "soot": 0.7}), fires)
	var puffs: Array[Vector3] = []
	puffs.resize(12)
	puffs.fill(smoke)
	_smoke = _several(QuadMesh.new(), Shapes.paint(SMOKE, {"picture": PUFFS}), puffs)
	_smoke.extra_cull_margin = 8.0


func _several(mesh: Mesh, material: Material, spots: Array[Vector3]) -> MultiMeshInstance3D:
	var all := MultiMesh.new()
	all.transform_format = MultiMesh.TRANSFORM_3D
	all.mesh = mesh
	all.instance_count = spots.size()
	for i in spots.size():
		var spot := Vector3(spots[i].x - spots[i].z, 0, spots[i].x + spots[i].z) / sqrt(2.0)
		var large: float = [1.0, 0.72, 1.3, 0.85, 1.12][i % 5]
		# Nearer to the camera, where it looks the same, the wall does not cut it.
		all.set_instance_transform(i, Transform3D(World.FACING.scaled(Vector3.ONE * large), spot + Vector3.UP * spots[i].y + World.FACING.z * 1.2))
	var made := MultiMeshInstance3D.new()
	made.multimesh = all
	made.material_override = material
	made.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	made.visible = false
	add_child(made)
	return made


## It smokes when a quarter of its health is gone, burns when half is, and gets worse from there.
func _show_wounds(lost: float) -> void:
	if lost == _lost:
		return
	_lost = lost
	for part: Array in [[_smoke, 0.25], [_fires, 0.5]]:
		var all: MultiMesh = part[0].multimesh
		var share := clampf((lost - part[1]) / (0.9 - part[1]), 0.0, 1.0)
		part[0].visible = share > 0.0
		all.visible_instance_count = ceili(share * all.instance_count)


func _build_tower(team: int, unit: Dictionary) -> void:
	_floats = 5.0
	height = 7.4
	muzzle = Vector3(0, 5.2, 0)
	_build_crystal(team, unit, 0.95)
	_build_wounds([Vector3(-0.7, 3.2, 1.6), Vector3(0.9, 1.5, 1.7), Vector3(0.6, 3.8, 1.3), Vector3(-1.2, 0.7, 2.0), Vector3(-0.3, 2.0, 2.0)], Vector3(0, 4.4, 0), 1.0)


func _build_castle(team: int, unit: Dictionary) -> void:
	_floats = 2.5
	height = 5.6
	muzzle = Vector3(0, 3.0, 0)
	_build_crystal(team, unit, 1.35)
	_build_wounds([Vector3(-2.2, 0.8, 1.6), Vector3(1.9, 0.9, 1.9), Vector3(-0.4, 0.6, 2.7), Vector3(2.15, 2.0, 0.3), Vector3(-1.8, 3.5, 1.0), Vector3(0.9, 0.5, 2.8)], Vector3(0.6, 1.4, -1.9), 1.3)
	var pool := Shapes.thing(PlaneMesh.new(), Shapes.paint(POOL, HEARTS[team]))
	pool.mesh.size = Vector2.ONE * 2.26
	add_child(_at(0.83, pool))
	_shield = _at(1.6, Shapes.bubble(3.5, Color(Palette.TEAM[team], 0.45)))
	add_child(_shield)


## Splinters around a hero whom an ability has cracked: whoever attacks it now strikes harder.
func _build_cracks() -> Node3D:
	var whole := Node3D.new()
	var paint := Shapes.paint(CRYSTAL, {"color": Effects.CRACK, "pattern": PATTERN})
	for i in 4:
		var splinter := Shapes.thing(Shapes.crystal(0.20), paint)
		splinter.position = Vector3(cos(i * TAU / 4), 0.22 * (i % 2) - 0.1, sin(i * TAU / 4)) * 0.95
		splinter.rotation = Vector3(0.5, i, 0.7)
		whole.add_child(splinter)
	whole.add_child(_at(-1.13, Shapes.ring(1.12, Effects.CRACK, 0.05, 0.5, 5.0)))
	return _at(1.2, whole)


## A circle of signs, a pillar of light, and sparks that rise in it.
func _build_way_home(color: Color) -> Node3D:
	var whole := Node3D.new()
	var circle := ShaderMaterial.new()
	circle.shader = preload("res://shaders/recall.gdshader")
	circle.set_shader_parameter("color", color)
	whole.add_child(_at(0.07, Shapes.thing(Effects._plane(4.2), circle)))
	var tube := CylinderMesh.new()
	tube.top_radius = 1.5
	tube.bottom_radius = 1.3
	tube.height = 6.0
	tube.cap_top = false
	tube.cap_bottom = false
	var light := ShaderMaterial.new()
	light.shader = Effects.BEAM
	light.set_shader_parameter("color", color)
	light.set_shader_parameter("picture", PATTERN)
	whole.add_child(_at(3.0, Shapes.thing(tube, light)))
	var sparks := Effects.steady(Effects._cloud(Effects.GLINT, color, 20, 1.2, 0.4), 1.3)
	sparks.gravity = Vector3(0, 4.5, 0)
	sparks.emitting = false
	whole.add_child(_at(0.1, sparks))
	return whole


## How far a recall is: the light grows, and the hero rises in it.
func _leave(left: float, delta: float) -> void:
	_leaving = left > 0.0
	var done := 1.0 - left / recall_time if _leaving else 0.0
	_grow(_way_home, _leaving, Vector3.ONE, 5.0 * delta)
	_way_home.get_child(2).emitting = _leaving
	if _leaving:
		_way_home.get_child(0).material_override.set_shader_parameter("done", done)
		_way_home.get_child(1).material_override.set_shader_parameter("left", 0.3 + 1.1 * done * done)
	var high := lift + HOVERS * smoothstep(0.0, 1.0, done)
	_model.position.y = high if lift > 0.0 else lerpf(_model.position.y, high, 1.0 - exp(-12.0 * delta))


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
		_show_wounds(1.0 - unit.hp / unit.max_hp)
		if threatens != (_warns == 1.0):
			_warns = move_toward(_warns, float(threatens), 4.0 * delta)
			_danger.visible = _warns > 0.0
			_danger.material_override.set_shader_parameter("color", Color(Palette.TEAM[int(unit.team)], 0.55 * _warns))
	if unit.kind == "base":
		_shield.visible = guarded
		return
	if _motion == null:
		return
	if _pace != Vector2.ZERO:  # a spring that does not swing past the middle
		var pull := (_pace + SPRING * _shove) * delta
		var left := exp(-SPRING * delta)
		_shove = (_shove + pull) * left
		_pace = (_pace - SPRING * pull) * left
		if _shove.length() < 0.004 and _pace.length() < 0.04:
			_shove = Vector2.ZERO
			_pace = Vector2.ZERO
		_model.position.x = _shove.x
		_model.position.z = _shove.y
	if unit.kind == "hero":
		if unit.items.size() != _items:
			_items = unit.items.size()
			_mark.material_override.set_shader_parameter("gems", _items)
		_leave(unit.recall, delta)
		_shield.position.y = 1.1 + lift
	_stand_or_run(atan2(ahead.x, ahead.y), speed / _look.size, delta)
	_balance(ahead.normalized() * minf(speed / _look.size, 6.0), delta)
	_move(delta)
	if _cloth:
		_swing(delta)
	if unit.kind == "hero":
		_grow(_shield, unit.shield > 0.0, Vector3.ONE, 9.0 * delta)
		_grow(_thorns, unit.held > 0.0, Vector3(0, 1, 0), 9.0 * delta)
		_grow(_whirl, unit.stunned > 0.0, Vector3.ONE, 9.0 * delta)
		_whirl.rotation.y += 7.0 * delta
		_hang = move_toward(_hang, float(unit.stunned > 0.0), 6.0 * delta)
		_power.visible = unit.strong > 0.0
		_grow(_cracks, unit.cracked > 0.0, Vector3.ONE, 9.0 * delta)
		_cracks.rotation.y += 3.0 * delta


## Something appears or goes within a tenth of a second. `ways` are the directions it grows in.
static func _grow(what: Node3D, wanted: bool, ways: Vector3, step: float) -> void:
	if wanted == what.visible and (not wanted or what.scale.y == 1.0):
		return
	var size := move_toward(what.scale.y if what.visible else 0.0, 1.0 if wanted else 0.0, step)
	what.visible = size > 0.01
	what.scale = Vector3.ONE - ways * (1.0 - maxf(size, 0.01))


## The legs follow the way, the upper body the aim. Whoever shoots at a pursuer runs backwards.
func _stand_or_run(way: float, pace: float, delta: float) -> void:
	_aiming -= delta
	var twist := 0.0
	if pace == 0.0:
		_motion.be("recall" if _leaving else "cheer" if cheers else "idle")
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
	var turn := angle_difference(_model.rotation.y + _twist, atan2(gaze.x, gaze.y)) if gaze else 0.0
	turn = clampf(turn, -NECK, NECK) if absf(turn) < BEHIND else 0.0  # nobody looks through their own back
	if not gaze and pace == 0.0 and _aiming <= 0.0:
		turn = _look_around(delta)
	_glance = lerpf(_glance, turn, 1.0 - exp(-(6.0 if gaze else 3.5) * delta))
	if march:
		march.wind = move_toward(march.wind, clampf(pace / 4.0, 0.0, 1.0), 3.0 * delta)


## Heroes and creatures have cloth, hair or moss that follows them.
func _swing(delta: float) -> void:
	stepped = false
	_cloth.move(Vector2(position.x, position.z) + _shove, _model.rotation.y, _look.size, delta)
	if not seen:
		return
	var limbs: PackedVector3Array = _motion.limbs()
	var other := limbs[6 if _left else 2]  # the heel that is in the air, or was
	if other.y < TOUCHES and _motion.runs():
		_left = not _left
		stepped = true
		foot = _model.transform * other
	for drawn: ShaderMaterial in [_skin, _shade, _outline]:
		drawn.set_shader_parameter("swing", _cloth.swing)
		drawn.set_shader_parameter("limbs", limbs)


## Whoever starts leans forward, whoever stops leans back, and a turn is taken like a curve.
func _balance(going: Vector2, delta: float) -> void:
	_going = _going.lerp(going, 1.0 - exp(-5.0 * delta))
	_lean = _lean.lerp((LEANS * (going - _going)).limit_length(MOST), 1.0 - exp(-14.0 * delta))
	var seen_by_it := _lean.rotated(_model.rotation.y)  # as in Cloth.move: y is ahead
	_model.rotation.x = seen_by_it.y
	_model.rotation.z = -seen_by_it.x


## Standing clips barely move, so from far away everybody would look like a statue.
func _look_around(delta: float) -> float:
	_bored -= delta
	if _bored < 0.0:
		_bored = randf_range(1.2, 4.0)
		_idea = randf_range(0.4, NECK) * (1 if randf() < 0.5 else -1) if _idea == 0.0 else 0.0
	return _idea


## Moving bones is much of the work for a picture. Heroes do it in every frame, creatures in every
## second one, and nobody whom the camera does not see. Soldiers have none.
func _move(delta: float) -> void:
	if _holds > 0.0:
		_holds -= delta
		return
	_wait += delta
	if _wait >= _calm_step:
		if seen:
			_motion.move(_wait, _twist + 0.35 * _glance, 0.65 * _glance, _hang)  # the shoulders follow the head
		_wait = 0.0


## A heavy blow stops whoever gives and gets it for a moment, so that one feels its weight. Nobody stops
## on the run: that would look like a fault.
func hold(seconds: float) -> void:
	if _motion and not _motion.runs():
		_holds = seconds


## `along` is the way of the blow in world units, `share` the part of all its health that it took.
func hit(along := Vector2.ZERO, share := 0.0) -> void:
	_hit = FLASH
	_sting = clampf(0.55 + 3.0 * share, 0.0, 1.0)
	_tint()
	if _motion:
		_blow = along
		_pace = (_pace + along * SHOVE * sqrt(share) * SPRING * exp(1.0)).limit_length(SHOVE * SPRING * exp(1.0))
		_motion.flinch()


## Where its face is, in the pose that it has now.
func head() -> Vector3:
	return _motion.place("head", Vector3(0, 0.14, 0.05))


func light_from(sun: Vector3) -> void:
	_skin.set_shader_parameter("to_sun", sun)


## How much larger it is than its model.
func size() -> float:
	return _look.size


## Whether its next attack is the second one of two, which goes the other way.
func swings_back() -> bool:
	return not _second and _motion and _motion.has_animation("attack_2")


func attack(at: Vector2) -> void:
	if _motion:
		_second = swings_back()
		_act("attack_2" if _second else "attack", at)


func cast(ability: int, at: Vector2) -> void:
	if _motion and ability in CASTS:
		_act(CASTS[ability], at)


## Where its shots leave from, in the world.
func hand() -> Vector3:
	if _look.has("light"):
		return _motion.place("handslot.r", _look.light)
	return position + (muzzle.rotated(Vector3.UP, _aim) if _motion else muzzle)


## The last thing it does: it falls, and turns into light. It removes itself. `hurry` is the speed of the match.
func fall(hurry: float, light := EMBER) -> void:
	for child in get_children():
		if child != _model:
			child.queue_free()
	if _motion == null:  # the picture shows the ruin of a building
		_model.queue_free()
		return
	_motion.die(clampf(1.3 * hurry, 1.3, 6.0))
	_hit = 0.0  # nothing takes the shine away after this
	_tint()
	var thrown: Vector2 = _blow * 0.8 / _look.size  # the heavier, the less
	var there := Vector3(thrown.x, _model.position.y, thrown.y)
	var down := create_tween().set_parallel()
	down.tween_property(_model, "position", there, 0.35 / maxf(hurry, 1.0)).set_ease(Tween.EASE_OUT)
	down.tween_property(_model, "rotation", Vector3(0, _model.rotation.y, 0), 0.35 / maxf(hurry, 1.0))
	var end := create_tween()
	end.tween_interval(LIES / maxf(hurry, 1.0))
	if march:
		end.tween_property(march, "gone", 1.0, DISSOLVES / maxf(hurry, 1.0))
		end.tween_callback(queue_free)
		return
	for drawn: ShaderMaterial in [_skin, _shade, _outline]:  # what lies has no last step in its cape
		drawn.set_shader_parameter("limbs", null)
		drawn.set_shader_parameter("swing", Vector3.ZERO)
	end.tween_callback(func() -> void:
		_skin.shader = LEAVING
		_skin.set_shader_parameter("pattern", PATTERN)
		_skin.set_shader_parameter("becomes", Vector3(light.r, light.g, light.b))
		_shade.next_pass = null)  # no outline: it would show where the body is gone
	end.tween_method(func(share: float) -> void:
		_skin.set_shader_parameter("gone", share)
		_shade.set_shader_parameter("leaving", share), 0.0, 1.0, DISSOLVES / maxf(hurry, 1.0))
	end.tween_callback(queue_free)


func _act(title: String, at: Vector2) -> void:
	_aim = atan2(at.x, at.y)
	_aiming = AIMS
	_motion.act(title, title in _look.get("whole", []))


func _tint() -> void:
	if march:
		march.hit = _sting * _hit / FLASH
	elif _skin:
		_skin.set_shader_parameter("hit", _sting * _hit / FLASH)
