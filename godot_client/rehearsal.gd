class_name Rehearsal
extends SubViewport
## Plays every effect and shows every kind of unit once, in a tiny picture that nobody sees.
##
## The first time a model or a shader is drawn, it has to be loaded and compiled: up to a tenth of a
## second each, which is a jerk in the middle of a fight. Here it happens while the match begins.

const LASTS := 1.0  ## seconds: the longest effect


func _init(units: Array, sizes: Dictionary) -> void:
	size = Vector2i(32, 32)
	own_world_3d = true
	render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var cast: Array[Dictionary] = []
	for unit: Dictionary in units:
		if unit.kind in ["hero", "tower"]:
			cast.append(unit)
	for reach: float in [0.4, 0.4, 0.4, 4.0]:  # a minion of each kind: numbers in a row, see Figure.FRONT
		cast.append({"kind": "minion", "team": 0, "reach": reach, "radius": 0.4})
	cast.append(cast[-1].merged({"champion": true}))
	var effects := Effects.new()
	effects.sizes = sizes
	var figures := {}
	for i in cast.size():
		cast[i] = cast[i].duplicate()
		cast[i].merge({"id": i, "x": 0.5 * i, "y": 0.0, "max_hp": 1.0}, true)  # so every blow is a heavy one
		figures[i] = Figure.new(cast[i])
		figures[i].position.x = 0.5 * i
		for part: Node3D in figures[i].get_children():
			part.show()
		add_child(figures[i])
	add_child(effects)
	add_child(Ranks.new())
	add_child(DirectionalLight3D.new())
	var camera := Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 20.0
	camera.position.z = 20.0
	add_child(camera)
	_play.call_deferred(effects, cast, figures)


func _play(effects: Effects, cast: Array[Dictionary], figures: Dictionary) -> void:
	for i in cast.size():
		var other := (i + 1) % cast.size()
		for kind: String in ["damage", "death", "heal", "respawn", "level_up", "recall", "fracture", "cast"]:
			for amount: int in [2, 3, 4, 6] if kind == "cast" else [1]:
				var event := {"kind": kind, "source": i, "target": other, "amount": amount}
				effects.add(event, cast[i], cast[other], figures)
	for who: int in [0, cast.size() - 1]:
		figures[who].fall(5.0)
	effects.go_home(cast[0], 5.0)
	var flying := {"team": 0, "x": 0.0, "y": 0.0, "aim_x": 1.0, "aim_y": 0.0, "speed": 0.0}
	effects.show_missiles([flying.merged({"id": 0, "hero": "kestrel"}), flying.merged({"id": 1, "hero": "willow"})], 0.0)
	var places: Array[Dictionary] = []
	for hero: String in effects.sizes:
		places.append({"id": places.size(), "hero": hero, "team": 0, "x": 0.0, "y": 0.0})
	effects.show_places(places, {})
	await get_tree().create_timer(LASTS).timeout
	queue_free()
