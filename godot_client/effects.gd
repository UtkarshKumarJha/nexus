class_name Effects
extends Node3D
## Short-lived pictures of what the server says has just happened.

const MOST := 70  ## at high speed, more would only be noise
const HEAVY := 0.12  ## of all health: about every tenth blow in a match
const NEAR := 2.0  ## whoever reaches further shoots, the others strike
const DUST_CLOUD := preload("res://shaders/dust.gdshader")
const SPARK := preload("res://shaders/spark.gdshader")
const TRAIL := preload("res://shaders/trail.gdshader")
const BEAM := preload("res://shaders/beam.gdshader")
const SLASH := preload("res://shaders/slash.gdshader")
const HALO := preload("res://shaders/halo.gdshader")
const CRYSTAL := preload("res://shaders/crystal.gdshader")
const WAVE := preload("res://shaders/wave.gdshader")
const CRATER := preload("res://shaders/crater.gdshader")
const THINGS := preload("res://shaders/things.tres")
const NOISE := preload("res://assets/world/pattern.png")
const CLOUD := preload("res://assets/effects/dust.webp")
const BROKEN := preload("res://assets/effects/crater.webp")
const DUST := Color("d6cab2")
const LEAF := Color("5d9c34")
const AUTUMN := Color("b9752a")
const LIFE := Color("9dff8a")  ## the light of healing
const COIN := Color("ffdf8a")
const CRACK := Color("ff9a3d")  ## of a hero whom an ability has just hit
const SPELL := Color("d9b8ff")  ## damage by an ability
const FLIES := {"tower": 0.2, "base": 0.2, "willow": 0.15}  ## seconds, and 0.13 for all others who shoot
const HEARD := 9.0  ## world units from the middle of the picture in which a blow shakes it fully
const RICH := 100.0  ## gold that everybody hears of; less than that only the hero in the picture
const SOULS := 9  ## lights that leave a broken nexus
const ROCK := Color("8b857d")
const SCRATCH := 0.04  ## of the health: smaller hits that come together are one number
enum { GLINT, PUFF, BURST, ORB, FOLIAGE, FEATHER }  ## shapes of spark.gdshader

static var SHRINKING := _curve(1.0, 0.0)
static var _lances := {}  ## color and falling or not -> mesh. Without one of them Godot compiles their glow anew
static var _beds := {}  ## radius -> flowers
static var _shapes := {}  ## what it is and its size -> mesh. Nobody changes one
static var _ground: ArrayMesh  ## the place of crater.webp, as art/effects.py saw it

var lights := Swarm.new(_quad(1.0), SPARK, {"picture": NOISE})
var dust := Swarm.new(_quad(1.0), DUST_CLOUD, {"picture": CLOUD})
var stones := Swarm.new(Shapes.stone(1.0), THINGS.shader)
var words: Array[Dictionary] = []  ## numbers and names that float up; the bars draw them
var missiles := {}  ## id of the owner -> node
var places := {}  ## id of the owner -> node, for ultimates that stay on the ground
var homes := [Vector3.ZERO, Vector3.ZERO]  ## the crystal of each team
var sizes := {}  ## name of a hero -> radius and time of its ultimate
var goods: Array = []  ## what the shop sells
var purse := -1  ## the hero whose gold is shown, down to the last coin
var shaking := 0.0  ## how much the ground trembles, 0 to 1
var kick := Vector3.ZERO  ## how far a blow has pushed the picture
var heart := Vector3.ZERO  ## what the camera looks at
var _arrows := [Shapes.arrow(Palette.TEAM[0]), Shapes.arrow(Palette.TEAM[1]), Shapes.arrow(Palette.TEAM[2])]


func _init() -> void:
	for swarm: Swarm in [dust, lights, stones]:
		add_child(swarm)


func clear() -> void:
	words.clear()
	missiles.clear()
	places.clear()
	for child in get_children():
		if child is Swarm:
			child.clear()
		else:
			child.queue_free()


func _process(delta: float) -> void:
	shaking = maxf(shaking - 3.5 * delta, 0.0)
	kick *= exp(-13.0 * delta)
	for word in words:
		word.age += delta
	words = words.filter(func(word: Dictionary) -> bool: return word.age < word.life)


func add(event: Dictionary, source: Dictionary, target: Dictionary, figures: Dictionary) -> void:
	if get_child_count() > MOST:
		return
	var from: Figure = figures.get(int(event.source))
	var to: Figure = figures.get(int(event.target))
	match event.kind:
		"damage":
			if target.is_empty():
				return
			var chest := _spot(target, 2.6 if target.kind in ["tower", "base"] else 1.0)
			var small := 0.6 if target.kind == "minion" else 1.0  # a wave that is hit at once must not turn white
			if _is_in_place(int(event.source), target):
				_burst(chest, Palette.TEAM[int(source.team)], 1.1 * small)
			elif from and not strikes(event):  # an ability lands, and has long been on its way
				_burst(chest, Palette.TEAM[int(source.team)], 1.4 * small)
			elif from and source.get("reach", 0.0) > NEAR:
				_shot(from.hand(), chest, int(source.team), source.get("hero", source.kind))
			else:
				_burst(chest, Color("ffb45a"), 1.0)
				_glints(chest, Color("ffc070"), 4, 3.5)
				if from:
					_slash(from, chest, Palette.TEAM[int(source.team)])
				if source.get("hero") == "bastion":  # a hammer that heavy also hits the ground
					_dust(_spot(target, 0.2), 4, 1.1 * small, 2.4, 0.8)
					_stones(_spot(target, 0.2), 5, 0.13)
		"death":
			if target.is_empty():
				return
			var team := int(target.team)
			if target.kind in ["tower", "base"]:
				_collapse(target, team)
			else:
				var big: bool = target.kind != "minion"
				_dust(_spot(target, 0.3), 6 if big else 3, 2.0 if big else 1.2, 1.4)
				_rise(_spot(target, 0.4), Palette.TEAM[team], 18 if big else 6)
				if big:
					_burst(_spot(target, 1.0), Palette.TEAM[team], 3.0)
					_wave(_spot(target, 0.06), 3.0, Palette.TEAM[team])
					jolt(_spot(target, 0.0), 0.8)
		"heal":
			if target.is_empty():
				return
			if target.kind == "hero":
				_say(int(target.id), "+%d" % event.amount, Color("8ff0a0"), 17)
			if target.kind != "hero" or _is_in_place(int(event.source), target):  # many at once
				_rise(_spot(target, 0.2), LIFE, 4)
			else:
				_mend(from, target)
		"fracture":
			if target.is_empty():
				return
			var chest := _spot(target, 1.2)
			_burst(chest, CRACK, 3.2)
			_glints(chest, CRACK, 12, 7.0)
			_wave(_spot(target, 0.1), 2.2, CRACK)
			_say(int(target.id), "CRACK +%d" % event.amount, CRACK, 22, 1.2, 24)  # above the damage
			jolt(chest, 0.6)
		"gold":
			if not target.is_empty() and (event.amount >= RICH or int(event.target) == purse):
				_say(int(target.id), "+%d gold" % event.amount, COIN, 15 if event.amount < RICH else 19, 1.3)
		"buy":
			if not target.is_empty() and int(event.amount) < goods.size():
				_say(int(target.id), goods[int(event.amount)].name, COIN, 17, 1.6)
				_rise(_spot(target, 0.2), COIN, 10)
		"recall":
			if from and not target.is_empty():
				_leave(from.position, Palette.TEAM[int(target.team)])
				_leave(_spot(target, 0.0), Palette.TEAM[int(target.team)])
		"respawn":
			if not target.is_empty():
				_beam(_spot(target, 0.0), Palette.TEAM[int(target.team)])
				_rise(_spot(target, 0.2), Palette.TEAM[int(target.team)], 16)
		"level_up":
			if not target.is_empty():
				if to:
					_beam(Vector3.ZERO, Palette.GOLD, 1.0, to)
				_wave(_spot(target, 0.1), 2.6, Palette.GOLD)
				_rise(_spot(target, 0.2), Palette.GOLD, 18)
				_say(int(target.id), "LEVEL %d" % event.amount, Palette.GOLD, 21, 1.5)
		"cast":
			if source.is_empty() or from == null:
				return
			var team := int(source.team)
			match [source.get("hero"), int(event.amount)]:
				["bastion", 2]:
					_quake(source, team)
				["kestrel", 3]:
					_dash(from, Palette.TEAM[team])
				["kestrel", 4]:
					for i in 3:  # they will come down again elsewhere
						var up := Vector3(randf_range(-0.8, 0.8), 9.0, randf_range(-0.8, 0.8))
						_shot(from.hand(), from.hand() + up, team, "kestrel")
					_wave(_spot(source, 0.06), 2.4, Palette.TEAM[team])
				["bastion", 4]:
					_dust(_spot(source, 0.3), 8, 1.7, 2.6)
					_stones(_spot(source, 0.2), 6, 0.2, 0.8)
				["willow", 2], ["willow", 3]:
					_wave(_spot(source, 0.06), 2.0, LIFE)
					_burst(from.hand(), LIFE, 1.8)
					_whirl(_spot(source, 0.3), 9)
				["willow", 4]:
					_wave(_spot(source, 0.06), sizes.willow.radius + 0.5, LIFE)
					_dust(_spot(source, 0.2), 8, 1.2, 2.0, 1.0, 0.6 * sizes.willow.radius)
					jolt(_spot(source, 0.0), 0.4)
				[_, 6]:
					_wave(_spot(source, 0.06), 5.5, LIFE)
					_wave(_spot(source, 0.08), 3.0, Color.WHITE)
					_rise(_spot(source, 0.2), LIFE, 16)
				[_, 5], [_, 7]:
					pass  # whoever is healed or on the way home shows it
				_:
					_wave(_spot(source, 0.06), 2.0, Palette.TEAM[team])
					_burst(from.hand(), Palette.TEAM[team], 1.8)


## What a blow does where it arrives, which is later than the attack when something has to fly there.
func land(event: Dictionary, source: Dictionary, target: Dictionary) -> void:
	var share: float = event.amount / target.max_hp
	if share > HEAVY and target.kind not in ["tower", "base"]:
		_dust(_spot(target, 0.3), 4, 0.9, 2.0, 0.7)
		_glints(_spot(target, 1.0), Color("fff0d0"), 7, 5.5)
		if target.kind == "hero" and not source.is_empty():
			var way := Vector3(target.x - source.x, 0, target.y - source.y).normalized()
			jolt(_spot(target, 0.0), minf(1.6 * share, 0.6), way)
	if target.kind != "minion":
		var color := Palette.TEXT if source.is_empty() else Palette.GOLD if strikes(event) else SPELL
		_count(int(target.id), event.amount, color, share < SCRATCH)


## The picture trembles and gives way to a blow, less for one far from its middle.
func jolt(at: Vector3, strength: float, way := Vector3.ZERO) -> void:
	strength *= clampf(2.0 - Vector2(at.x - heart.x, at.z - heart.z).length() / HEARD, 0.0, 1.0)
	shaking = maxf(shaking, strength)
	kick = (kick + 0.45 * strength * way).limit_length(0.35)


## Seconds until this damage is seen to arrive.
static func flight(event: Dictionary, source: Dictionary) -> float:
	if source.get("reach", 0.0) <= NEAR or not strikes(event):
		return 0.0
	return FLIES.get(source.get("hero", source.kind), 0.13)


## Whether this damage comes from an ordinary attack, and not from an ability.
static func strikes(event: Dictionary) -> bool:
	return event.get("action", "attack") == "attack"


func click(at: Vector2, color: Color) -> void:
	var ring := Shapes.ring(0.7, color, 0.1, 0.2)
	ring.position = Vector3(at.x, 0.12, at.y)
	add_child(ring)
	var end := create_tween()
	end.tween_property(ring, "scale", Vector3.ONE * 0.05, 0.35)
	end.tween_callback(ring.queue_free)


## Flying abilities, moved on from where the newest snapshot saw them.
func show_missiles(lances: Array, age: float) -> void:
	var seen := {}
	for lance: Dictionary in lances:
		var id := int(lance.id)
		seen[id] = true
		if not missiles.has(id):
			missiles[id] = _seed() if lance.hero == "willow" else _missile(int(lance.team))
			add_child(missiles[id])
		var ahead := Vector3(lance.aim_x, 0, lance.aim_y)
		missiles[id].position = Vector3(lance.x, 1.0, lance.y) + ahead * age * lance.speed
		missiles[id].look_at(missiles[id].position + ahead)
	for id: int in missiles.keys():
		if not seen.has(id):
			_burst(missiles[id].position, missiles[id].get_meta("color"), 2.2)
			missiles[id].queue_free()
			missiles.erase(id)


## Ultimates that last. `units` are the newest states.
func show_places(ultimates: Array, units: Dictionary) -> void:
	var seen := {}
	for one: Dictionary in ultimates:
		var id := int(one.id)
		seen[id] = true
		if not places.has(id):
			places[id] = _place(one)
			places[id].position = Vector3(one.x, 0, one.y)
			add_child(places[id])
	for id: int in places.keys():
		if not seen.has(id):
			var place: Node3D = places[id]
			places.erase(id)
			if place.get_meta("hero") == "bastion" and units.get(id, {}).get("hp", 0.0) > 0.0:
				_quake(units[id], int(units[id].team))
				_burst(_spot(units[id], 0.5), Palette.TEAM[int(units[id].team)], 3.4)
			var end := create_tween()
			for child in place.get_children():
				if child is CPUParticles3D:
					child.emitting = false
			end.tween_property(place, "scale:y", 0.01, 0.3)
			end.tween_callback(place.queue_free)


func _is_in_place(id: int, unit: Dictionary) -> bool:
	if not places.has(id) or places[id].get_meta("hero") == "bastion":
		return false
	var away := Vector2(places[id].position.x - unit.x, places[id].position.z - unit.y)
	return away.length() <= sizes[places[id].get_meta("hero")].radius + unit.radius


func _place(one: Dictionary) -> Node3D:
	var whole := Node3D.new()
	var radius: float = sizes[one.hero].radius
	var color := Palette.TEAM[int(one.team)]
	whole.set_meta("hero", one.hero)
	var ring := Shapes.ring(radius, color, 0.06, 0.25 if one.hero == "willow" else 0.7, 24.0)
	ring.position.y = 0.08
	whole.add_child(ring)
	match one.hero:
		"kestrel":  # lances rain, and break where they hit the ground
			var paint := Shapes.paint(CRYSTAL, {"color": Palette.PALE[int(one.team)], "pattern": Figure.PATTERN})
			for falls: bool in [true, false]:  # and some stay in the ground for a moment
				var rain := steady(_cloud(BURST, color, 16 if falls else 12, 0.32 if falls else 0.6, 1.0), radius)
				if not _lances.has([color, falls]):
					_lances[[color, falls]] = Shapes.spear(color if falls else Color.BLACK)
					_lances[[color, falls]].surface_set_material(0, paint)
				rain.mesh = _lances[[color, falls]]
				rain.particle_flag_align_y = true
				rain.angle_min = 0.0
				rain.angle_max = 0.0
				rain.direction = Vector3(-0.2, -1, 0.1)
				rain.spread = 0.0
				rain.initial_velocity_min = 25.0 if falls else 0.4
				rain.initial_velocity_max = rain.initial_velocity_min
				rain.scale_amount_min = 0.8
				rain.position = Vector3(1.6, 8.0, -0.8) if falls else Vector3(0.1, 0.75, 0)
				if not falls:
					rain.scale_amount_curve = SHRINKING
				whole.add_child(rain)
			var hits := steady(_cloud(BURST, color, 12, 0.4, 1.9), radius)
			hits.position.y = 0.25
			whole.add_child(hits)
			var splinters := steady(_cloud(GLINT, color, 20, 0.5, 0.4), radius)
			splinters.initial_velocity_min = 2.0
			splinters.initial_velocity_max = 5.0
			splinters.gravity = Vector3(0, -12.0, 0)
			splinters.position.y = 0.15
			whole.add_child(splinters)
		"willow":  # flowers grow, leaves and light rise from them
			var moss := Shapes.thing(_plane(2.4 * radius), Shapes.paint(HALO, {"color": LIFE.darkened(0.5)}))
			moss.position.y = 0.05
			whole.add_child(moss)
			if not _beds.has(radius):
				_beds[radius] = Shapes.flowers(radius)
			var bed := Shapes.thing(_beds[radius], THINGS)
			bed.scale.y = 0.01
			whole.add_child(bed)
			bed.create_tween().tween_property(bed, "scale:y", 1.0, 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			for layer: Array in [[FOLIAGE, LEAF, 18, 0.42], [GLINT, LIFE, 22, 0.4]]:
				var rising := steady(_cloud(layer[0], layer[1], layer[2], 1.6, layer[3]), radius)
				rising.gravity = Vector3(0, 1.8, 0)
				rising.position.y = 0.2
				whole.add_child(rising)
	return whole


## The same particles, but without end, from a round piece of ground.
static func steady(cloud: CPUParticles3D, radius: float) -> CPUParticles3D:
	cloud.one_shot = false
	cloud.explosiveness = 0.0
	cloud.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
	cloud.emission_ring_axis = Vector3.UP
	cloud.emission_ring_radius = radius
	cloud.emission_ring_inner_radius = 0.0
	cloud.emission_ring_height = 0.1
	return cloud


## A hero vanishes in a flash, or steps out of one at home.
## The crystal remembers its heroes: when a body has turned into light, that rises and flies home.
func go_home(hero: Dictionary, hurry: float) -> void:
	var from := _spot(hero, 0.4)
	_send(int(hero.team), from, from + Vector3(0, 2.2, 0), homes[int(hero.team)], Figure.LIES / maxf(hurry, 1.0), hurry)


## A light rises after `wait` seconds and flies to a crystal.
func _send(team: int, from: Vector3, up: Vector3, home: Vector3, wait: float, hurry := 1.0) -> void:
	var soul := Node3D.new()
	soul.add_child(Shapes.thing(_quad(1.9), _spark(ORB, Palette.TEAM[team])))
	soul.add_child(Shapes.thing(_quad(0.8), _spark(ORB, Palette.PALE[team])))
	soul.add_child(_glow_below(Palette.TEAM[team]))
	soul.add_child(_wake(GLINT, Palette.TEAM[team], 26, 0.34))
	soul.hide()
	add_child(soul)
	soul.position = from
	var way := create_tween()
	way.tween_interval(wait)
	way.tween_callback(soul.show)
	way.tween_property(soul, "position", up, Figure.DISSOLVES / maxf(hurry, 1.0)).set_trans(Tween.TRANS_SINE)
	way.tween_property(soul, "position", home, 1.5 / maxf(hurry, 1.0)).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	way.tween_callback(_burst.bind(home, Palette.TEAM[team], 5.0))
	way.tween_callback(_glints.bind(home, Palette.TEAM[team], 14, 6.0))
	way.tween_callback(soul.queue_free)


func _leave(at: Vector3, color: Color) -> void:
	_beam(at, color)
	_burst(at + Vector3(0, 1.0, 0), color, 4.0)
	_wave(at + Vector3(0, 0.06, 0), 3.0, color)
	_rise(at + Vector3(0, 0.2, 0), color, 16)


## Lance: a splinter of light, and its glow on the ground.
func _missile(team: int) -> Node3D:
	var whole := Node3D.new()
	whole.set_meta("color", Palette.TEAM[team])
	var tip := Shapes.thing(Shapes.crystal(0.34), Shapes.paint(CRYSTAL, {"color": Palette.PALE[team], "pattern": Figure.PATTERN}))
	tip.scale = Vector3(0.7, 2.6, 0.7)
	tip.rotation.x = -PI / 2
	whole.add_child(tip)
	whole.add_child(Shapes.thing(_quad(2.0), _spark(ORB, Palette.TEAM[team])))
	whole.add_child(_trail(Palette.TEAM[team], 1.5, 5.0))
	whole.add_child(_trail(Palette.PALE[team], 0.45, 3.4))
	whole.add_child(_glow_below(Palette.TEAM[team]))
	whole.add_child(_wake(GLINT, Palette.TEAM[team], 18, 0.30))
	return whole


## Snare: a seed that drags leaves along.
func _seed() -> Node3D:
	var whole := Node3D.new()
	whole.set_meta("color", LIFE)
	whole.add_child(Shapes.thing(_quad(1.7), _spark(ORB, LIFE)))
	whole.add_child(_trail(LEAF, 1.1, 2.8))
	whole.add_child(_glow_below(LIFE))
	whole.add_child(_wake(FOLIAGE, LEAF, 16, 0.42))
	return whole


func _glow_below(color: Color) -> MeshInstance3D:
	var spot := Shapes.thing(_plane(4.0), Shapes.paint(HALO, {"color": color.darkened(0.45)}))
	spot.position.y = -0.95
	return spot


## What stays behind something that flies.
func _wake(shape: int, color: Color, amount: int, size: float) -> CPUParticles3D:
	var cloud := _cloud(shape, color, amount, 0.55, size)
	cloud.one_shot = false
	cloud.explosiveness = 0.0
	cloud.emission_sphere_radius = 0.3
	cloud.initial_velocity_max = 0.8
	cloud.local_coords = false
	return cloud


## Quake: the ground breaks open where the hammer comes down.
func _quake(hero: Dictionary, team: int) -> void:
	if _ground == null:
		_ground = _seen_flat(Vector2(7.5, 6.5), 0.15)
	_let_go(_sheet(_ground, CRATER, {"color": Palette.TEAM[team], "picture": BROKEN}, 2.6), _spot(hero, 0.02))
	_wave(_spot(hero, 0.06), 4.2, Palette.TEAM[team])
	_dust(_spot(hero, 0.3), 12, 1.9, 3.0, 1.3, 2.4)  # around the hero, not in front
	_stones(_spot(hero, 0.2), 16, 0.30, 1.5)
	_glints(_spot(hero, 0.3), Color("ffb060"), 14, 7.0)
	jolt(_spot(hero, 0.0), 1.0)


## Mend: light flows from the staff, and leaves whirl around whoever gets it.
func _mend(from: Figure, target: Dictionary) -> void:
	if from and Vector2(from.position.x - target.x, from.position.z - target.y).length() > 0.5:
		_fly(from.hand(), _spot(target, 1.0), LIFE, 0.9, 0.22)
	_whirl(_spot(target, 0.3), 12)
	_beam(_spot(target, 0.0), Color("4fb84a"))
	_wave(_spot(target, 0.06), 1.9, LIFE)
	_rise(_spot(target, 0.2), LIFE, 12)


## Leaves that turn around somebody.
func _whirl(at: Vector3, amount: int) -> void:
	for i in amount:
		var out := Vector3(0, randf_range(0.0, 0.6), randf_range(0.6, 0.95)).rotated(Vector3.UP, TAU * randf())
		lights.throw(at, out, 1.1, 0.4 * _some(), LEAF, 2.4, 0.0, TAU * randf(), FOLIAGE, 4.5, 0.45 * randf())


func _shot(from: Vector3, to: Vector3, team: int, kind: String) -> void:
	if from.is_equal_approx(to):
		return
	var takes: float = FLIES.get(kind, 0.13)
	match kind:
		"tower", "base": _fly(from, to, Palette.TEAM[team], 2.6, takes)
		"minion": _fly(from, to, Palette.TEAM[team], 0.9, takes)
		"willow":
			_fly(from, to, LIFE, 1.2, takes)
			_whirl(to - Vector3(0, 0.4, 0), 5)
		_:
			var arrow := Shapes.thing(_arrows[team], THINGS)
			arrow.scale = Vector3.ONE * 1.3
			_fly(from, to, Palette.TEAM[team], 0.7, takes, arrow)


## Something flies there within `takes` seconds and bursts: a ball of light, unless it is an arrow.
func _fly(from: Vector3, to: Vector3, color: Color, size: float, takes: float, what: Node3D = null) -> void:
	var bolt := Node3D.new()
	bolt.add_child(what if what else Shapes.thing(_quad(size), _spark(ORB, color)))
	var trail := _trail(color, 0.45 * size, 0.1)
	bolt.add_child(trail)
	add_child(bolt)
	bolt.look_at_from_position(from, to)
	var end := create_tween().set_parallel()
	end.tween_property(bolt, "position", to, takes)
	end.tween_property(trail, "scale:z", minf(from.distance_to(to) * 0.7, 3.4), takes * 0.6)
	end.chain().tween_callback(_burst.bind(to, color, 1.3 * size + 0.3))
	end.tween_callback(bolt.queue_free)
	if size > 2.0:
		end.tween_callback(_glints.bind(to, color, 12, 6.0))


## A hero that slips away leaves a stripe and dust where it was.
func _dash(hero: Figure, color: Color) -> void:
	var start := hero.position + Vector3(0, 0.8, 0)
	var stripe := _trail(color, 2.0, 0.1)
	stripe.material_override = stripe.material_override.duplicate()  # it fades by itself
	add_child(stripe)
	stripe.position = start
	_dust(hero.position + Vector3(0, 0.3, 0), 5, 1.4, 1.6)
	for i in 9:
		lights.throw(start + _upwards(180.0) * 0.5 * randf(), _upwards(75.0) * 2.0 * randf(), 1.3, 0.45 * _some(), color, -1.2, 1.0, TAU * randf(), FEATHER, 0.0, 0.25 * randf())
	var follow := func(_done: float) -> void:
		if is_instance_valid(hero):
			var here := hero.position + Vector3(0, 0.8, 0)
			if here.distance_to(start) > 0.2:
				stripe.look_at_from_position(here, here + here - start)
				stripe.scale = Vector3(1, 1, here.distance_to(start))
	var end := create_tween()
	end.tween_method(follow, 0.0, 1.0, 0.25)
	end.tween_property(stripe.material_override, "shader_parameter/left", 0.0, 0.25)
	end.tween_callback(stripe.queue_free)


func _collapse(building: Dictionary, team: int) -> void:
	for i in 4 if building.kind == "tower" else 2:  # there is more to see of a nexus than dust
		_dust(_spot(building, 0.6 + i * 1.5), 7, 4.2 - 0.6 * i, 3.5, 2.4)
	_burst(_spot(building, 2.5), Palette.TEAM[team], 7.0)
	_wave(_spot(building, 0.06), 7.0, Palette.TEAM[team])
	_glints(_spot(building, 3.0), Palette.TEAM[team], 26, 9.0)
	_stones(_spot(building, 2.0), 18, 0.45)
	jolt(_spot(building, 0.0), 1.0)
	if building.kind == "base":  # what was in the crystal goes up into the sky
		shaking = 2.0
		_beam(_spot(building, 0.0), Palette.TEAM[team].lightened(0.3), 2.6)
		_burst(_spot(building, 2.0), Color.WHITE, 12.0)
		_wave(_spot(building, 0.08), 11.0, Palette.TEAM[team])
		_stones(_spot(building, 2.5), 26, 0.7)
		_rise(_spot(building, 0.5), Palette.TEAM[team], 40)
		for i in SOULS:  # and everybody it remembered goes to the other half
			var out := Vector3.RIGHT.rotated(Vector3.UP, 2.4 * i)
			_send(team, _spot(building, 1.5) + out, _spot(building, 4.0 + 0.4 * (i % 4)) + 3.4 * out, homes[1 - team], 0.09 * i)


## They bounce, roll and lie there for a moment. `around` keeps them off whoever stands in the middle.
func _stones(at: Vector3, amount: int, size: float, around := 0.0) -> void:
	for i in amount:
		var way := _upwards(75.0) * randf_range(4.0, 9.0)
		var from := at + Vector3(way.x, 0, way.z).normalized() * around * randf_range(0.7, 1.0)
		stones.throw(from, way, randf_range(1.5, 2.4), size * _some(), ROCK, -16.0, 0.0, TAU * randf())


func _slash(from: Figure, at: Vector3, color: Color) -> void:
	var arc := _sheet(_plane(1.7 * from.height), SLASH, {"color": color, "core": Color.WHITE, "picture": NOISE}, 0.26)
	arc.local_coords = true  # so that it turns with its node
	_let_go(arc, from.position + Vector3(0, 0.45 * from.height, 0))
	arc.look_at(Vector3(at.x, arc.position.y, at.z))
	arc.rotate_object_local(Vector3.FORWARD, randf_range(-0.7, 0.7))
	arc.scale.x = -1.0 if from.swings_back() else 1.0


func _burst(at: Vector3, color: Color, size: float) -> void:
	lights.throw(at, Vector3.ZERO, 0.35, size, color, 0.0, 0.0, 0.0, BURST)


func _glints(at: Vector3, color: Color, amount: int, speed: float) -> void:
	for i in amount:
		lights.throw(at, _upwards(75.0) * randf_range(0.4, 1.0) * speed, randf_range(0.6, 0.95), 0.45 * _some(), color, -9.0)


## It rolls to all sides, along the ground.
func _dust(at: Vector3, amount: int, size: float, speed: float, life := 1.2, around := 0.0) -> void:
	for i in amount:
		var out := Vector3.RIGHT.rotated(Vector3.UP, TAU * randf())
		var from := at + out * (around * randf_range(0.8, 1.0) if around > 0.0 else 0.3 * size * randf())
		var way := (out + Vector3(0, randf_range(0.0, 0.1), 0)) * speed * randf_range(0.3, 1.0)
		var angle := randf_range(-0.6, 0.6)  # the light in it comes from above
		dust.throw(from, way, life, 1.6 * size * _some(), Color(DUST, 0.7), 0.5, speed * randf_range(1.0, 1.5), angle, PUFF)


func _rise(at: Vector3, color: Color, amount: int) -> void:
	for i in amount:
		lights.throw(at + _upwards(180.0) * 0.7 * randf(), Vector3.ZERO, 1.1, 0.42 * _some(), color, 3.2, 0.0, 0.0, GLINT, 0.0, 0.55 * randf())


## Where a foot comes down it raises a little dust, and now and then a leaf that lay there.
func step(at: Vector3) -> void:
	dust.throw(at, Vector3(0, 0.1, 0), 0.8, 1.2 * _some(), Color(DUST, 0.4), 0.3, 0.0, randf_range(-0.6, 0.6), PUFF)
	if randf() < 0.3:
		var way := _upwards(50.0) * randf_range(1.2, 2.2)
		lights.throw(at, way, 1.2, 0.26 * _some(), LEAF if at.x < 0.0 else AUTUMN, -2.6, 0.5, TAU * randf(), FOLIAGE)


static func _some() -> float:
	return randf_range(0.5, 1.0)


## Any way that is not more than `spread` degrees from straight up.
static func _upwards(spread: float) -> Vector3:
	return Vector3.UP.rotated(Vector3.RIGHT, deg_to_rad(spread) * randf()).rotated(Vector3.UP, TAU * randf())


## Particles of one shape. `size` is that of the largest.
static func _cloud(shape: int, color: Color, amount: int, life: float, size: float) -> CPUParticles3D:
	var cloud := CPUParticles3D.new()
	cloud.mesh = _quad(size, _spark(shape, color))
	cloud.amount = amount
	cloud.lifetime = life
	cloud.one_shot = true
	cloud.explosiveness = 1.0
	cloud.direction = Vector3.UP
	cloud.spread = 75.0
	cloud.angle_min = -180.0
	cloud.angle_max = 180.0 if shape != BURST else -180.0
	cloud.scale_amount_min = 0.5 if amount > 1 else 1.0
	cloud.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	cloud.emission_sphere_radius = 0.01
	cloud.gravity = Vector3.ZERO
	if shape == GLINT:
		cloud.scale_amount_curve = SHRINKING
	cloud.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return cloud


func _let_go(cloud: CPUParticles3D, at: Vector3) -> void:
	cloud.position = at
	add_child(cloud)
	cloud.emitting = true
	cloud.finished.connect(cloud.queue_free)


static func _spark(shape: int, color: Color) -> ShaderMaterial:
	var made := Shapes.paint(DUST_CLOUD, {"shape": shape, "color": color, "picture": CLOUD})
	if shape != PUFF:
		var core := color.lerp(Color.WHITE, 0.3 if shape >= FOLIAGE else 0.8)
		made = Shapes.paint(SPARK, {"shape": shape, "color": color, "core": core, "picture": NOISE})
	made.render_priority = 1  # above the soft outlines of whoever stands behind it
	return made


static func _quad(size: float, material: Material = null) -> QuadMesh:
	var key := ["quad", size, material]
	if not _shapes.has(key):
		_shapes[key] = QuadMesh.new()
		_shapes[key].size = Vector2.ONE * size
		_shapes[key].material = material
	return _shapes[key]


static func _plane(size: float) -> PlaneMesh:
	var key := ["plane", size]
	if not _shapes.has(key):
		_shapes[key] = PlaneMesh.new()
		_shapes[key].size = Vector2.ONE * size
	return _shapes[key]


## Light that stands on the ground.
static func _tube(size: float) -> CylinderMesh:
	var key := ["tube", size]
	if not _shapes.has(key):
		var tube := CylinderMesh.new()
		tube.top_radius = 0.95 * size
		tube.bottom_radius = 0.75 * size
		tube.height = 5.0 * size
		tube.radial_segments = 24
		tube.rings = 1
		tube.cap_top = false
		tube.cap_bottom = false
		_shapes[key] = tube
	return _shapes[key]


## The part of the ground that fills this much of the picture, when the camera looks at it.
static func _seen_flat(size: Vector2, up: float) -> ArrayMesh:
	var made := SurfaceTool.new()
	made.begin(Mesh.PRIMITIVE_TRIANGLES)
	for corner: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]:
		var spot := (corner - Vector2(0.5, 0.5)) * size
		made.set_uv(corner)
		made.add_vertex(World.FACING.x * spot.x + World.LOOKING * (up - spot.y) / sin(World.PITCH))
	return made.commit()


## One picture that lasts for `life` seconds. Its shader knows how old it is.
static func _sheet(shape: Mesh, shader: Shader, look: Dictionary, life: float) -> CPUParticles3D:
	var sheet := _cloud(GLINT, Color.WHITE, 1, life, 1.0)
	sheet.mesh = shape
	sheet.material_override = Shapes.paint(shader, look)
	sheet.material_override.render_priority = 0 if shader == SLASH else -1  # it lies on the ground
	sheet.angle_min = 0.0
	sheet.angle_max = 0.0
	sheet.scale_amount_curve = null
	return sheet


## `length` runs behind the node it is added to.
func _trail(color: Color, width: float, length: float) -> MeshInstance3D:
	var look := {"color": color, "core": color.lerp(Color.WHITE, 0.75), "width": width, "left": 1.0, "picture": NOISE}
	var stripe := Shapes.thing(_quad(1.0), Shapes.paint(TRAIL, look))
	stripe.custom_aabb = AABB(Vector3(-1, -1, -0.1), Vector3(2, 2, 1.2))
	stripe.scale.z = length
	return stripe


static func _curve(from: float, to: float) -> Curve:
	var curve := Curve.new()
	curve.add_point(Vector2(0, from))
	curve.add_point(Vector2(1, to))
	return curve


## Light that runs outwards over the ground.
func _wave(at: Vector3, radius: float, color: Color) -> void:
	_let_go(_sheet(_plane(2.2 * radius), WAVE, {"color": color, "picture": NOISE}, 0.6), at)


func _beam(at: Vector3, color: Color, size := 1.0, on: Node3D = self) -> void:
	var light := Shapes.thing(_tube(size), Shapes.paint(BEAM, {"color": color, "left": 1.0, "picture": NOISE}).duplicate())
	light.position = at + Vector3(0, 2.5 * size, 0)
	on.add_child(light)
	var end := light.create_tween().set_parallel()
	end.tween_property(light, "scale", Vector3(0.5, 1.2, 0.5), 0.9).set_ease(Tween.EASE_IN)
	end.tween_property(light.material_override, "shader_parameter/left", 0.0, 0.9).set_ease(Tween.EASE_IN)
	end.chain().tween_callback(light.queue_free)


## Something to read beside the bar of a unit, or `high` pixels above that. What comes at the same time
## gets a lane of its own.
func _say(id: int, text: String, color: Color, points: int, life := 0.9, high := 0) -> void:
	var taken := words.filter(func(word: Dictionary) -> bool: return word.id == id and word.age < 0.6 and word.high == high).map(func(word: Dictionary) -> int: return word.lane)
	var lane := 0
	while lane in taken:
		lane += 1
	words.append({"id": id, "text": text, "color": color, "points": points, "age": 0.0, "life": life, "lane": lane, "high": high})


## Damage. Scratches add up to one number for a moment, or a wave of soldiers would fill the picture.
func _count(id: int, amount: float, color: Color, scratch: bool) -> void:
	for word in words:
		if scratch and word.id == id and word.age < 0.4 and word.color == color and word.has("sum"):
			word.sum += amount
			word.text = "%d" % word.sum
			return
	_say(id, "%d" % amount, color, clampi(15 + int(amount) / 12, 17, 28))
	if scratch:
		words[-1].sum = amount


func _spot(unit: Dictionary, height: float) -> Vector3:
	return Vector3(unit.x, height, unit.y)
