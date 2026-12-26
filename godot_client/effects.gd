class_name Effects
extends Node3D
## Short-lived pictures of what the server says has just happened.

const MOST := 70  ## at high speed, more would only be noise
const SPARK := preload("res://shaders/spark.gdshader")
const TRAIL := preload("res://shaders/trail.gdshader")
const BEAM := preload("res://shaders/beam.gdshader")
const SLASH := preload("res://shaders/slash.gdshader")
const THINGS := preload("res://shaders/things.tres")
const DUST := Color("a89a80")
enum { GLINT, PUFF, BURST, ORB }  ## shapes of spark.gdshader

static var SHRINKING := _curve(1.0, 0.0)
static var GROWING := _curve(0.45, 1.0)

var words: Array[Dictionary] = []  ## numbers and names that float up; the bars draw them
var missiles := {}  ## id of the owner -> node
var _arrows := [Shapes.arrow(Palette.TEAM[0]), Shapes.arrow(Palette.TEAM[1]), Shapes.arrow(Palette.TEAM[2])]


func clear() -> void:
	words.clear()
	missiles.clear()
	for child in get_children():
		child.queue_free()


func _process(delta: float) -> void:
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
			if from and (source.get("reach", 0.0) > 1.0):
				_shot(from.hand(), chest, int(source.team), source.kind)
			else:
				_burst(chest, Color("ffd98a"), 0.75)
				if from:
					_slash(from, chest, Palette.TEAM[int(source.team)])
			if target.kind != "minion":
				var mine: bool = int(event.source) >= 0
				var beside := Vector3(randf_range(-0.7, 0.7), 0, 0)  # so that numbers do not cover each other
				var points := clampi(15 + int(event.amount) / 12, 17, 28)
				_say("%d" % event.amount, _spot(target, 2.4) + beside, Palette.GOLD if mine else Palette.TEXT, points)
		"death":
			if target.is_empty():
				return
			var team := int(target.team)
			if target.kind in ["tower", "base"]:
				_collapse(target, team)
			else:
				var big: bool = target.kind != "minion"
				_dust(_spot(target, 0.5), DUST, 9 if big else 4, 1.7 if big else 1.0, 1.6)
				_rise(_spot(target, 0.4), Palette.TEAM[team], 14 if big else 5)
				if big:
					_burst(_spot(target, 1.0), Palette.TEAM[team], 2.2)
		"heal":
			if not target.is_empty():
				_say("+%d" % event.amount, _spot(target, 2.4), Color("8ff0a0"), 17)
				_rise(_spot(target, 0.2), Color("5fe08a"), 12)
		"respawn":
			if not target.is_empty():
				_beam(_spot(target, 0.0), Palette.TEAM[int(target.team)])
				_rise(_spot(target, 0.2), Palette.TEAM[int(target.team)], 16)
		"level_up":
			if not target.is_empty():
				_beam(_spot(target, 0.0), Palette.GOLD)
				_wave(_spot(target, 0.1), 2.6, Palette.GOLD)
				_rise(_spot(target, 0.2), Palette.GOLD, 18)
				_say("LEVEL %d" % event.amount, _spot(target, 3.4), Palette.GOLD, 21, 1.5)
		"cast":
			if source.is_empty() or from == null:
				return
			var team := int(source.team)
			if source.get("hero") == "bastion" and int(event.amount) == 2:
				_wave(_spot(source, 0.1), 3.6, Palette.PALE[team])
				_dust(_spot(source, 0.2), DUST, 16, 1.5, 5.0)
			elif source.get("hero") == "kestrel" and int(event.amount) == 3:
				_dash(from, Palette.TEAM[team])
			else:
				_wave(_spot(source, 0.1), 1.7, Palette.TEAM[team])
				_burst(from.hand(), Palette.TEAM[team], 1.3)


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
			missiles[id] = _missile(int(lance.team))
			add_child(missiles[id])
		var ahead := Vector3(lance.aim_x, 0, lance.aim_y)
		missiles[id].position = Vector3(lance.x, 1.0, lance.y) + ahead * age * lance.speed
		missiles[id].look_at(missiles[id].position + ahead)
	for id: int in missiles.keys():
		if not seen.has(id):
			missiles[id].queue_free()
			missiles.erase(id)


func _missile(team: int) -> Node3D:
	var whole := Node3D.new()
	var tip := Shapes.light(Shapes.crystal(0.42), Palette.PALE[team], 0.6)
	tip.scale = Vector3(0.9, 2.1, 0.9)
	tip.rotation.x = -PI / 2
	whole.add_child(tip)
	whole.add_child(_trail(Palette.TEAM[team], 1.3, 4.6))
	var glints := _cloud(GLINT, Palette.TEAM[team], 14, 0.45, 0.32)
	glints.one_shot = false
	glints.explosiveness = 0.0
	glints.emission_sphere_radius = 0.3
	glints.local_coords = false
	whole.add_child(glints)
	return whole


func _shot(from: Vector3, to: Vector3, team: int, kind: String) -> void:
	if from.is_equal_approx(to):
		return
	var heavy := kind in ["tower", "base"]
	var bolt := Node3D.new()
	if heavy:
		bolt.add_child(Shapes.thing(_quad(1.5), _spark(ORB, Palette.TEAM[team])))
	elif kind == "minion":
		bolt.add_child(Shapes.thing(_quad(0.55), _spark(ORB, Palette.TEAM[team])))
	else:
		var arrow := Shapes.thing(_arrows[team], THINGS)
		arrow.scale = Vector3.ONE * 1.3
		bolt.add_child(arrow)
	var trail := _trail(Palette.TEAM[team], 0.8 if heavy else 0.3, 0.1)
	bolt.add_child(trail)
	add_child(bolt)
	bolt.look_at_from_position(from, to)
	var takes := 0.2 if heavy else 0.13
	var end := create_tween().set_parallel()
	end.tween_property(bolt, "position", to, takes)
	end.tween_property(trail, "scale:z", minf(from.distance_to(to) * 0.7, 3.4), takes * 0.6)
	end.chain().tween_callback(_burst.bind(to, Palette.TEAM[team], 2.4 if heavy else 0.9))
	end.tween_callback(bolt.queue_free)
	if heavy:
		end.tween_callback(_glints.bind(to, Palette.TEAM[team], 12, 6.0))


## A hero that slips away leaves a stripe and dust where it was.
func _dash(hero: Figure, color: Color) -> void:
	var start := hero.position + Vector3(0, 0.8, 0)
	var stripe := _trail(color, 1.5, 0.1)
	stripe.material_override = stripe.material_override.duplicate()  # it fades by itself
	add_child(stripe)
	stripe.position = start
	_dust(hero.position + Vector3(0, 0.3, 0), DUST, 7, 1.1, 1.6)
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
	for i in 3:
		_dust(_spot(building, 0.6 + i * 1.7), DUST, 12, 3.0 - 0.5 * i, 4.5)
	_burst(_spot(building, 2.5), Palette.TEAM[team], 5.0)
	_wave(_spot(building, 0.1), 6.0, Palette.TEAM[team])
	_glints(_spot(building, 3.0), Palette.TEAM[team], 26, 9.0)
	var stones := _cloud(GLINT, Color.WHITE, 16, 1.0, 0.45)
	stones.mesh = BoxMesh.new()
	stones.mesh.size = Vector3(1.0, 0.7, 0.8)
	stones.mesh.material = THINGS
	stones.color = Color("8b857d")
	stones.initial_velocity_min = 4.0
	stones.initial_velocity_max = 9.0
	stones.gravity = Vector3(0, -16.0, 0)
	stones.particle_flag_rotate_y = true
	_let_go(stones, _spot(building, 2.0))


func _slash(from: Figure, at: Vector3, color: Color) -> void:
	var arc := _cloud(GLINT, color, 1, 0.24, 1.0)
	var square := PlaneMesh.new()
	square.size = Vector2.ONE * 1.5 * from.height
	square.material = Shapes.paint(SLASH, {"color": color, "core": Color.WHITE})
	arc.mesh = square
	arc.angle_min = 0.0
	arc.angle_max = 0.0
	arc.scale_amount_curve = null
	_let_go(arc, from.position + Vector3(0, 0.45 * from.height, 0))
	arc.look_at(Vector3(at.x, arc.position.y, at.z))
	arc.rotate_object_local(Vector3.FORWARD, randf_range(-0.7, 0.7))


## From a chimney, for as long as the world stands.
static func smoke() -> CPUParticles3D:
	var cloud := _cloud(PUFF, Color("b9bcc4"), 8, 4.0, 1.5)
	cloud.one_shot = false
	cloud.explosiveness = 0.0
	cloud.preprocess = 4.0
	cloud.spread = 8.0
	cloud.initial_velocity_min = 0.7
	cloud.initial_velocity_max = 1.0
	cloud.gravity = Vector3(0.12, 0.05, 0.2)
	cloud.scale_amount_curve = GROWING
	return cloud


func _burst(at: Vector3, color: Color, size: float) -> void:
	_let_go(_cloud(BURST, color, 1, 0.3, size), at)


func _glints(at: Vector3, color: Color, amount: int, speed: float) -> void:
	var cloud := _cloud(GLINT, color, amount, 0.5, 0.5)
	cloud.initial_velocity_min = 0.4 * speed
	cloud.initial_velocity_max = speed
	cloud.gravity = Vector3(0, -9.0, 0)
	_let_go(cloud, at)


func _dust(at: Vector3, color: Color, amount: int, size: float, speed: float) -> void:
	var cloud := _cloud(PUFF, color, amount, 0.75, size)
	cloud.spread = 85.0
	cloud.initial_velocity_min = 0.3 * speed
	cloud.initial_velocity_max = speed
	cloud.damping_min = speed
	cloud.damping_max = speed
	cloud.emission_sphere_radius = 0.3 * size
	cloud.scale_amount_curve = GROWING
	_let_go(cloud, at)


func _rise(at: Vector3, color: Color, amount: int) -> void:
	var cloud := _cloud(GLINT, color, amount, 1.0, 0.42)
	cloud.explosiveness = 0.5
	cloud.emission_sphere_radius = 0.7
	cloud.gravity = Vector3(0, 3.2, 0)
	_let_go(cloud, at)


## Particles of one shape. `size` is that of the largest.
static func _cloud(shape: int, color: Color, amount: int, life: float, size: float) -> CPUParticles3D:
	var cloud := CPUParticles3D.new()
	cloud.mesh = _quad(size)
	cloud.mesh.material = _spark(shape, color)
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
	var core := color.lerp(Color.WHITE, 0.3 if shape == PUFF else 0.8)
	return Shapes.paint(SPARK, {"shape": shape, "color": color, "core": core})


static func _quad(size: float) -> QuadMesh:
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * size
	return quad


## `length` runs behind the node it is added to.
func _trail(color: Color, width: float, length: float) -> MeshInstance3D:
	var look := {"color": color, "core": color.lerp(Color.WHITE, 0.75), "width": width, "left": 1.0}
	var stripe := Shapes.thing(_quad(1.0), Shapes.paint(TRAIL, look))
	stripe.custom_aabb = AABB(Vector3(-1, -1, -0.1), Vector3(2, 2, 1.2))
	stripe.scale.z = length
	return stripe


static func _curve(from: float, to: float) -> Curve:
	var curve := Curve.new()
	curve.add_point(Vector2(0, from), 0.0, 2.0 * (to - from) if to > from else 0.0)
	curve.add_point(Vector2(1, to))
	return curve


## A ring that runs outwards over the ground.
func _wave(at: Vector3, radius: float, color: Color) -> void:
	var ring := Shapes.ring(radius, color, radius * 0.06, 0.35)
	ring.position = at
	ring.scale = Vector3.ONE * 0.15
	add_child(ring)
	var end := create_tween().set_parallel()
	end.tween_property(ring, "scale", Vector3.ONE, 0.45).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	end.tween_property(ring.material_override, "shader_parameter/color", Color(color, 0.0), 0.55)
	end.chain().tween_callback(ring.queue_free)


func _beam(at: Vector3, color: Color) -> void:
	var tube := CylinderMesh.new()
	tube.top_radius = 0.95
	tube.bottom_radius = 0.75
	tube.height = 5.0
	tube.cap_top = false
	tube.cap_bottom = false
	var light := Shapes.thing(tube, Shapes.paint(BEAM, {"color": color, "left": 1.0}).duplicate())
	light.position = at + Vector3(0, 2.5, 0)
	add_child(light)
	var end := create_tween().set_parallel()
	end.tween_property(light, "scale", Vector3(0.5, 1.2, 0.5), 0.9).set_ease(Tween.EASE_IN)
	end.tween_property(light.material_override, "shader_parameter/left", 0.0, 0.9).set_ease(Tween.EASE_IN)
	end.chain().tween_callback(light.queue_free)


func _say(text: String, at: Vector3, color: Color, points: int, life := 0.9) -> void:
	words.append({"text": text, "at": at, "color": color, "points": points, "age": 0.0, "life": life})


func _spot(unit: Dictionary, height: float) -> Vector3:
	return Vector3(unit.x, height, unit.y)
