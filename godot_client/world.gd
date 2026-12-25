extends Node2D
## Draws the match between the two newest snapshots, so it looks smooth at every speed.
##
## Keys: 1 to 9 follow a hero, 0 shows the whole lane. Blue heroes have odd numbers.

signal happened(event: Dictionary, source: Dictionary, target: Dictionary)

const CLOSE_UP := 2.0
const JUMP := 60.0  ## units per second: whoever moved faster did not walk

var map := {}
var speed := 1.0  ## of the match: 2 is twice as fast
var units := {}  ## id -> newest state
var before := {}  ## id -> state one snapshot earlier
var facing := {}  ## id -> direction on the screen
var lances: Array = []
var ruins: Array[Dictionary] = []
var effects := Effects.new()
var follow := -1  ## the hero in the middle of the picture, or -1
var mine := -1  ## the hero this client plays, or -1
var fog := Fog.new()
var _age := 0.0  ## seconds of the match since the newest snapshot
var _shown_at := 0.0  ## time of the match in the newest snapshot
var _gap := 0.05  ## seconds of the match between the two newest snapshots
var _time := 0.0
var _pointer := Vector2.ZERO  ## the mouse, in window coordinates


func start(welcome: Dictionary) -> void:
	map = welcome.map
	_shown_at = 0.0
	_gap = welcome.tick_seconds
	units = {}
	before = {}
	facing = {}
	lances = []
	ruins = []
	effects.clear()
	fog.start(welcome.map)


func show_snapshot(snapshot: Dictionary) -> void:
	before = units
	units = {}
	for unit: Dictionary in snapshot.units:
		units[int(unit.id)] = unit
	lances = snapshot.lances
	_age = 0.0
	if snapshot.time > _shown_at:
		_gap = snapshot.time - _shown_at
	_shown_at = snapshot.time
	for id: int in units:
		if before.has(id):
			var step := Iso.of(units[id]) - Iso.of(before[id])
			if step.length() > 0.5:
				facing[id] = step.normalized()
	for event: Dictionary in snapshot.events:
		_react(event)
	fog.look(snapshot.units, mine)


func _react(event: Dictionary) -> void:
	var source := known(int(event.source))
	var target := known(int(event.target))
	if event.kind == "damage" and not source.is_empty() and not target.is_empty():
		facing[int(event.source)] = (Iso.of(target) - Iso.of(source)).normalized()
	if event.kind == "death" and target.get("kind") in ["tower", "base"]:
		ruins.append(target)
	effects.add(event, source, target)
	happened.emit(event, source, target)


## Where the mouse points, in world units.
func cursor() -> Vector2:
	return Iso.GROUND.affine_inverse() * _pointed_at()


func _pointed_at() -> Vector2:
	return transform.affine_inverse() * _pointer


## The enemy under the mouse, or nothing.
func enemy_at_cursor(team: int) -> Dictionary:
	var best := {}
	var nearest := INF
	for unit: Dictionary in units.values():
		if int(unit.team) == team or unit.hp <= 0.0:
			continue
		var body := _position_of(unit) - Vector2(0, 0.7 * Iso.UNIT)
		var distance := body.distance_to(_pointed_at())
		if distance < (unit.radius + 0.6) * Iso.UNIT and distance < nearest:
			best = unit
			nearest = distance
	return best


func known(id: int) -> Dictionary:
	return units.get(id, before.get(id, {}))


func _input(event: InputEvent) -> void:
	if event is InputEventMouse:
		_pointer = event.position


func _unhandled_key_input(event: InputEvent) -> void:
	if event.is_pressed() and (event.keycode in range(KEY_0, KEY_9 + 1) or event.keycode == KEY_ESCAPE):
		follow = maxi(event.keycode - KEY_1, -1) if event.keycode != KEY_ESCAPE else -1


func _process(delta: float) -> void:
	_age += delta * speed
	_time += delta
	effects.advance(delta)
	_move_camera(delta)
	queue_redraw()


func _move_camera(delta: float) -> void:
	var picture := get_viewport_rect().size
	# The whole platform, with a little space around it.
	var corner := Iso.GROUND.basis_xform(Vector2(map.get("half_length", 30.0), map.get("half_width", 8.0)))
	var other := Iso.GROUND.basis_xform(Vector2(map.get("half_length", 30.0), -map.get("half_width", 8.0)))
	var zoom := minf(1.0, minf(picture.x / (2.1 * corner.x), picture.y / (2.2 * absf(other.y))))
	var focus := Vector2.ZERO
	for unit: Dictionary in units.values():
		if unit.kind == "hero" and int(unit.id) == follow:
			zoom = CLOSE_UP
			focus = _position_of(unit)
	var middle := picture / 2.0
	var glide := 1.0 - exp(-6.0 * delta)
	scale = scale.lerp(Vector2.ONE * zoom, glide)
	position = position.lerp(middle - focus * zoom, glide) if position != Vector2.ZERO else middle


func _position_of(unit: Dictionary) -> Vector2:
	var here := Vector2(unit.x, unit.y)
	var old: Dictionary = before.get(int(unit.id), unit)
	var there := Vector2(old.x, old.y)
	if here.distance_to(there) > JUMP * _gap:
		return Iso.of(unit)
	return Iso.GROUND * there.lerp(here, clampf(_age / _gap, 0.0, 1.0))


func _draw() -> void:
	if map.is_empty():
		return
	Scenery.draw(self, map)
	fog.draw(self)
	var shown: Array = units.values().filter(
		func(unit: Dictionary) -> bool: return unit.hp > 0.0
	)
	for unit: Dictionary in shown:
		if unit.kind == "tower" or unit.kind == "hero" and int(unit.id) == mine:
			Scenery.draw_reach(self, unit, _position_of(unit))
	for ruin in ruins:
		Scenery.draw_ruin(self, ruin)
	effects.draw_below(self)
	shown.sort_custom(
		func(a: Dictionary, b: Dictionary) -> bool: return a.y - a.x < b.y - b.x
	)
	var guarded := [false, false, false]
	for unit: Dictionary in shown:
		if unit.kind == "tower":
			guarded[int(unit.team)] = true
	for unit: Dictionary in shown:
		var id := int(unit.id)
		var ahead := Vector2(0.87, -0.5) if int(unit.team) == 0 else Vector2(-0.87, 0.5)
		var walking := before.has(id) and Vector2(
			unit.x - before[id].x, unit.y - before[id].y
		).length() > 0.02
		var pose := {
			"at": _position_of(unit),
			"look": facing.get(id, ahead),
			"time": _time + id * 0.37,
			"walking": walking,
			"flash": effects.flash_of(id),
			"guarded": guarded[int(unit.team)],
		}
		UnitArt.draw(self, unit, pose)
	for lance: Dictionary in lances:
		var tip := Iso.at(
			lance.x + lance.aim_x * _age * lance.speed, lance.y + lance.aim_y * _age * lance.speed
		)
		UnitArt.draw_lance(self, tip, Iso.at(lance.aim_x, lance.aim_y).normalized(), int(lance.team))
	effects.draw_above(self)
