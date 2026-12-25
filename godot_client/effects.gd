class_name Effects
extends Node3D
## Short-lived pictures of what the server says has just happened.

const MOST := 70  ## at high speed, more would only be noise

var words: Array[Dictionary] = []  ## numbers and names that float up; the bars draw them
var missiles := {}  ## id of the owner -> node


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
			if from and (source.get("reach", 0.0) > 1.0 or source.get("kind") == "tower"):
				_shot(from.hand(), chest, int(source.team), source.kind == "tower")
			else:
				_sparks(chest, Color("ffe9b0"), 6, 3.0)
			if target.kind != "minion":
				_say("%d" % event.amount, _spot(target, 2.4), Palette.GOLD if int(event.source) >= 0 else Palette.TEXT, 17)
		"death":
			if target.is_empty():
				return
			var team := int(target.team)
			if target.kind in ["tower", "base"]:
				for i in 4:
					_sparks(_spot(target, 1.0 + i * 1.4), Color("d9c8a8"), 26, 7.0, 0.3)
				_wave(_spot(target, 0.1), 7.0, Palette.TEAM[team])
			else:
				_sparks(_spot(target, 0.8), Palette.TEAM[team], 22 if target.kind == "hero" else 8, 4.5)
		"heal":
			if not target.is_empty():
				_say("+%d" % event.amount, _spot(target, 2.4), Color("8ff0a0"), 17)
				_rise(_spot(target, 0.2), Color("7dff9b"))
		"respawn":
			if not target.is_empty():
				_column(_spot(target, 0.0), Palette.PALE[int(target.team)])
		"level_up":
			if not target.is_empty():
				_column(_spot(target, 0.0), Palette.GOLD)
				_wave(_spot(target, 0.1), 2.6, Palette.GOLD)
				_say("LEVEL %d" % event.amount, _spot(target, 3.4), Palette.GOLD, 21, 1.5)
		"cast":
			if source.is_empty():
				return
			var team := int(source.team)
			var quake: bool = source.get("hero") == "bastion" and int(event.amount) == 2
			_wave(_spot(source, 0.1), 3.6 if quake else 1.7, Palette.PALE[team])
			if quake:
				_sparks(_spot(source, 0.2), Color("c9b48c"), 30, 6.0, 0.24)
			elif source.get("hero") == "kestrel" and int(event.amount) == 3:
				_sparks(_spot(source, 0.3), Color(Palette.PALE[team], 0.8), 14, 2.0, 0.2)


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
	var tip := Shapes.light(Shapes.crystal(0.55), Palette.PALE[team], 3.0)
	tip.rotation.x = -PI / 2
	whole.add_child(tip)
	whole.add_child(Shapes.halo(2.2, Palette.TEAM[team]))
	for i in 5:
		var tail := Shapes.light(Shapes.ball(0.2 - i * 0.03), Color(Palette.TEAM[team], 0.9 - i * 0.14), 0.7)
		tail.position.z = 0.45 + i * 0.4
		whole.add_child(tail)
	return whole


func _shot(from: Vector3, to: Vector3, team: int, heavy: bool) -> void:
	var bolt := Shapes.light(Shapes.ball(0.3 if heavy else 0.1), Palette.PALE[team], 3.0)
	if not heavy:
		bolt.scale = Vector3(0.8, 0.8, 5.0)
	add_child(bolt)
	bolt.position = from
	if not from.is_equal_approx(to):
		bolt.look_at_from_position(from, to)
	var end := create_tween()
	end.tween_property(bolt, "position", to, 0.2 if heavy else 0.13)
	end.tween_callback(_sparks.bind(to, Palette.TEAM[team], 18 if heavy else 6, 5.0 if heavy else 3.0))
	end.tween_callback(bolt.queue_free)


func _sparks(at: Vector3, color: Color, amount: int, speed: float, size := 0.11) -> void:
	var cloud := CPUParticles3D.new()
	cloud.mesh = Shapes.ball(size)
	cloud.mesh.material = Shapes.glow(color, 1.5)
	cloud.amount = amount
	cloud.lifetime = 0.55
	cloud.one_shot = true
	cloud.explosiveness = 1.0
	cloud.direction = Vector3.UP
	cloud.spread = 75.0
	cloud.initial_velocity_min = 0.4 * speed
	cloud.initial_velocity_max = speed
	cloud.gravity = Vector3(0, -9.0, 0)
	cloud.scale_amount_curve = _shrinking()
	cloud.position = at
	add_child(cloud)
	cloud.emitting = true
	cloud.finished.connect(cloud.queue_free)


func _rise(at: Vector3, color: Color) -> void:
	var cloud := CPUParticles3D.new()
	cloud.mesh = Shapes.ball(0.09)
	cloud.mesh.material = Shapes.glow(color, 2.5)
	cloud.amount = 16
	cloud.lifetime = 0.9
	cloud.one_shot = true
	cloud.explosiveness = 0.6
	cloud.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	cloud.emission_sphere_radius = 0.7
	cloud.gravity = Vector3(0, 3.5, 0)
	cloud.scale_amount_curve = _shrinking()
	cloud.position = at
	add_child(cloud)
	cloud.emitting = true
	cloud.finished.connect(cloud.queue_free)


func _shrinking() -> Curve:
	var curve := Curve.new()
	curve.add_point(Vector2(0, 1))
	curve.add_point(Vector2(1, 0))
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


func _column(at: Vector3, color: Color) -> void:
	var tube := CylinderMesh.new()
	tube.top_radius = 0.75
	tube.bottom_radius = 0.75
	tube.height = 6.0
	var light := Shapes.light(tube, Color(color, 0.45), 1.6)
	light.position = at + Vector3(0, 3.0, 0)
	add_child(light)
	var end := create_tween()
	end.tween_property(light, "scale", Vector3(0.02, 1.0, 0.02), 0.7).set_ease(Tween.EASE_IN)
	end.tween_callback(light.queue_free)


func _say(text: String, at: Vector3, color: Color, points: int, life := 0.9) -> void:
	words.append({"text": text, "at": at, "color": color, "points": points, "age": 0.0, "life": life})


func _spot(unit: Dictionary, height: float) -> Vector3:
	return Vector3(unit.x, height, unit.y)
