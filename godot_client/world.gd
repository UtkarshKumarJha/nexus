class_name World
extends Node3D
## Shows the match between the two newest snapshots, so it looks smooth at every speed.
##
## The camera keeps both heroes of a duel in the picture. In a team match it goes to the most exciting
## scene and stays there for a while. Keys: 1 to 9 follow a hero for spectators, 0 shows the whole
## map, Escape returns to the action. The mouse wheel goes closer or further away.

signal happened(event: Dictionary, source: Dictionary, target: Dictionary)

const BEHIND := 1.7  ## how many snapshots the picture is behind the server,
const SPARE := 0.045  ## and at least so many seconds: at high speed snapshots come more often than pictures
const LOOKING := Vector3(1, 0, -1) / sqrt(2.0)  ## from the camera, along the ground
const AT_REST := {"camp": Vector2(-1, 1), "warden": Vector2(-1, 1)}  ## creatures show their faces
const PITCH := 0.87  ## how steeply it looks down
const LENS := 30.0  ## degrees that a lens would need for the same picture: the camera has none, see D-023
const FAR := 70.0  ## where the camera is, seen from what it looks at
const FACING := Basis(
	Vector3(0.70710678, 0, 0.70710678), Vector3(0.5406, 0.64483, -0.5406), Vector3(-0.45597, 0.76433, 0.45597)
)  ## of the camera: to the right, up, and back towards it
const CLOSE_UP := 26.0  ## distance from a hero that it follows
const NEAREST := 36.0  ## and from the action
const LEAP := 3.4  ## the highest point of an Avalanche
const SCENE := 9.0  ## heroes this close to each other are in the same scene
const WATCHERS := ["hero", "camp", "warden"]
const WATCHES := 11.0  ## how far away a hero draws the eyes of others
const SUNLIGHT := 0.95
const HOLDS := 0.075  ## seconds that a heavy blow stops both heroes
const WARNING := 3.0  ## so far outside of the reach of a tower a hero sees it already
const FLIGHT := 1.0  ## seconds that the camera has to reach a nexus before it bursts
const STAYS := 4.0  ## seconds that the camera stays with a scene at least
const JUMP := 60.0  ## units per second: whoever moved faster did not walk

var map := {}
var speed := 1.0  ## of the match: 2 is twice as fast
var units := {}  ## id -> newest state
var before := {}  ## id -> state one snapshot earlier
var facing := {}  ## id -> direction in world units
var figures := {}  ## id -> Figure
var lances: Array = []
var ultimates: Array = []  ## at work
var effects := Effects.new()
var fog := Fog.new()
var camera := Camera3D.new()
var follow := -1  ## the hero in the middle of the picture, or -1
var whole := false  ## show the whole map
var mine := -1  ## the hero this client plays, or -1
var sun := DirectionalLight3D.new()
var quality := Quality.new()
var _arena: Node3D
var _ruins := Node3D.new()
var aims := {}  ## of each hero, how far its abilities go and how wide they are
var aim: Aim  ## of the ability whose key is held, or null
var _reach: Node3D  ## how far the own hero can attack
var _reaches := 0.0
var _clock := 0.0  ## the time of the match in the picture: smooth, and a little behind the server
var _coming: Array[Dictionary] = []  ## snapshots whose time has not come yet
var _newest := 0.0  ## time of the match in the last of them
var _since := 0.0  ## seconds of the match since it arrived
var _winner := -1  ## the team, once the match is over
var _lost := Vector2.INF  ## where the nexus stood whose fall ended the match
var _shown_at := 0.0  ## time of the match in `units`
var _gap := 0.05  ## seconds of the match from `before` to `units`
var _star := -1  ## the hero whose scene the camera shows
var _stayed := 0.0  ## seconds that it has shown it
var _focus := Vector3.ZERO
var _siege := 1.0  ## how much more buildings suffer by now
var _dusk := -1.0  ## the hour that is shown, see hour.gdshaderinc, or -1 before the first picture
var _distance := 0.0
var _zoom := 1.0
var _pointer := Vector2.ZERO  ## the mouse, in window coordinates


func _ready() -> void:
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.near = 1.0
	camera.far = 2.0 * FAR
	camera.basis = FACING
	_shine()
	var sky := _sky()
	for child: Node in [camera, effects, fog, _ruins, sun, sky, quality, Ranks.new()]:
		add_child(child)


## The sun only lights the units: the picture of the world and shadows have it in them already.
func _shine() -> void:
	sun.look_at_from_position(Backdrop.TO_SUN, Vector3.ZERO)
	sun.light_color = Color("ffedcb")
	sun.light_energy = SUNLIGHT


func _sky() -> WorldEnvironment:
	var air := Environment.new()
	air.background_mode = Environment.BG_COLOR
	air.background_color = Color("16293a")
	air.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED  # see shaders/daylight.gdshaderinc
	# No glow and no adjustments: either costs one more pass over the whole picture.
	air.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var node := WorldEnvironment.new()
	node.environment = air
	return node


func start(welcome: Dictionary) -> void:
	if welcome.map != map:
		map = welcome.map
		if _arena:
			_arena.queue_free()
		_arena = Backdrop.new(map)
		add_child(_arena)
		_distance = 0.0
	_dusk = -1.0
	_siege = 1.0
	_shown_at = 0.0
	_clock = 0.0
	_lost = Vector2.INF
	_coming = []
	_gap = welcome.tick_seconds
	Figure.recall_time = welcome.recall_time
	aims = welcome.aims
	take_aim(-1)
	effects.sizes = welcome.ultimates
	effects.homes = [map.lanes[0][0], map.lanes[0][-1]].map(func(end: Array) -> Vector3: return Vector3(end[0], 2.6, 0.0))
	effects.goods = welcome.shop
	units = {}
	before = {}
	facing = {}
	lances = []
	ultimates = []
	for figure: Figure in figures.values():
		figure.queue_free()
	figures = {}
	for ruin in _ruins.get_children():
		ruin.queue_free()
	effects.clear()
	fog.start(map)
	_arena.restore()


## Snapshots come 20 times a second, but never exactly on time. They wait here for their moment, or
## everything that walks would jerk whenever one is early or late.
func show_snapshot(snapshot: Dictionary) -> void:
	_newest = snapshot.time
	_since = 0.0
	_coming.append(snapshot)
	if units.is_empty():
		if snapshot.units:
			add_child(Rehearsal.new(snapshot.units, effects.sizes))
			_arena.settle(snapshot.units)
		_turn_to(_coming.pop_front())
		_clock = _shown_at


## Runs as fast as the match, and a few percent faster or slower to stay BEHIND the server.
func _move_clock(delta: float) -> void:
	_since += delta * speed
	var behind := maxf(BEHIND * _gap, SPARE * speed)
	var goal := _newest + minf(_since - behind, 0.0)
	var off := (goal - _clock) / behind
	_clock += delta * speed * (1.0 + clampf(0.2 * off, -0.15, 0.15))
	if absf(off) > 2.0:  # it has lost touch
		_clock = goal
	while _coming and _clock >= _shown_at:
		_turn_to(_coming.pop_front())
	_clock = minf(_clock, _shown_at)


## From now on, everything moves towards this snapshot.
func _turn_to(snapshot: Dictionary) -> void:
	before = units
	units = {}
	for unit: Dictionary in snapshot.units:
		units[int(unit.id)] = unit
	lances = snapshot.lances
	for lance: Dictionary in lances:
		lance.hero = known(int(lance.id)).get("hero", "kestrel")
	ultimates = snapshot.ultimates
	_siege = snapshot.siege
	_winner = {"blue_win": 0, "red_win": 1}.get(snapshot.outcome, -1)
	if snapshot.time > _shown_at:
		_gap = snapshot.time - _shown_at
	_shown_at = snapshot.time
	for id: int in units:
		if before.has(id):
			if _walks(id):
				facing[id] = Vector2(units[id].x - before[id].x, units[id].y - before[id].y).normalized()
			if units[id].hp != before[id].hp and units[id].kind in ["tower", "base"]:
				_arena.wear(Vector2(units[id].x, units[id].y), 1.0 - units[id].hp / units[id].max_hp)
	effects.purse = mine if mine >= 0 else follow
	for event: Dictionary in snapshot.events:
		_react(event)
	fog.look(snapshot.units, mine)


func _walks(id: int) -> bool:
	return units.has(id) and before.has(id) and Vector2(units[id].x - before[id].x, units[id].y - before[id].y).length() > 0.03


func _react(event: Dictionary) -> void:
	var source := known(int(event.source))
	var target := known(int(event.target))
	var actor: Figure = figures.get(int(event.source))
	var victim: Figure = figures.get(int(event.target))
	if event.kind == "death" and target.get("kind") == "base" and victim:
		happened.emit(event, source, target)
		_end(event, source, target, victim)
		return
	effects.add(event, source, target, figures)
	match event.kind:
		"damage":
			# Whoever walks looks where it goes. Its figure turns to the target by itself.
			if not source.is_empty() and not target.is_empty() and not _walks(int(event.source)):
				facing[int(event.source)] = Vector2(target.x - source.x, target.y - source.y).normalized()
			# An ability that lands hurts as well, but its hero has long shown it.
			if actor and not target.is_empty() and Effects.strikes(event):
				actor.attack(Vector2(target.x - source.x, target.y - source.y))
			if not target.is_empty():
				var wait := Effects.flight(event, source)
				if wait > 0.0 and units.get(int(target.id), {}).get("hp", 0.0) > 0.0:  # else it is gone by then
					get_tree().create_timer(wait).timeout.connect(_land.bind(event, source, target))
				else:
					_land(event, source, target)
		"cast":
			if actor:
				actor.cast(int(event.amount) - 1, _aim_of(int(event.source)))  # 1 is an attack
		"death":
			if victim:
				figures.erase(int(event.target))
				if target.kind in ["tower", "base"]:
					victim.reparent(_ruins)
					_arena.ruin(Vector2(target.x, target.y), 0.7 / maxf(speed, 1.0))
				if target.kind == "hero":
					victim.fall(speed, Palette.TEAM[int(target.team)])
					effects.go_home(target, speed)
				else:
					victim.fall(speed)
	happened.emit(event, source, target)


## The siege brings the evening: the sun is low after two waves of it and gone after six.
func _show_hour(delta: float) -> void:
	var wanted := 1.0 - exp(-1.3 * (_siege - 1.0))
	if wanted == _dusk or units.is_empty():
		return
	_dusk = wanted if _dusk < 0.0 else move_toward(_dusk, wanted, 0.03 * maxf(speed, 1.0) * delta)
	sun.light_energy = SUNLIGHT * (1.0 - 0.7 * _dusk)
	_arena.tell_hour(_dusk)


## A blow arrives.
func _land(event: Dictionary, source: Dictionary, target: Dictionary) -> void:
	effects.land(event, source, target)
	var share := clampf(event.amount / target.max_hp, 0.0, 1.0)
	var along := Vector2.ZERO
	if not source.is_empty():
		along = Vector2(target.x - source.x, target.y - source.y).normalized()
	var victim: Figure = figures.get(int(event.target))
	if victim:
		victim.hit(along, share)
	if share > Effects.HEAVY and target.kind == "hero" and speed <= 2.0:
		for id: int in [int(event.source), int(event.target)]:
			if figures.has(id):
				figures[id].hold(HOLDS)


## Everybody shall see the last nexus burst, so it waits until the camera is there.
func _end(event: Dictionary, source: Dictionary, target: Dictionary, nexus: Figure) -> void:
	var hurry := clampf(speed, 1.0, 3.0)
	_lost = Vector2(target.x, target.y)
	figures.erase(int(event.target))
	nexus.reparent(_ruins)
	await get_tree().create_timer(FLIGHT / hurry).timeout
	if is_instance_valid(nexus):  # else the next match has begun
		effects.add(event, source, target, figures)
		_arena.ruin(_lost, 0.9 / hurry)
		nexus.fall(speed)


## Where a hero aims an ability: along its missile or to the place of its ultimate, or else ahead.
func _aim_of(id: int) -> Vector2:
	for lance: Dictionary in lances:
		if int(lance.id) == id:
			return Vector2(lance.aim_x, lance.aim_y)
	for one: Dictionary in ultimates:
		var way := Vector2(one.x - known(id).x, one.y - known(id).y) if int(one.id) == id else Vector2.ZERO
		if way.length() > 0.1:
			return way.normalized()
	return facing.get(id, Vector2.RIGHT)


## Where the mouse points on the ground, in world units.
func cursor() -> Vector2:
	var from := camera.project_ray_origin(_pointer)
	var along := camera.project_ray_normal(_pointer)
	var hit := from - along * (from.y / along.y)
	return Vector2(hit.x, hit.z)


## The place in the window where a spot on the ground is.
func on_screen(spot: Vector2) -> Vector2:
	return camera.unproject_position(Vector3(spot.x, 0, spot.y))


## The enemy under the mouse, or nothing.
func enemy_at_cursor(team: int) -> Dictionary:
	var best := {}
	var nearest := INF
	for unit: Dictionary in living():
		if int(unit.team) == team:
			continue
		var spot := _position_of(unit)
		var body := camera.unproject_position(Vector3(spot.x, 0.8, spot.y))
		var edge := camera.unproject_position(Vector3(spot.x, 0.8, spot.y) + camera.basis.x * (unit.radius + 0.6))
		var distance := body.distance_to(_pointer)
		if distance < body.distance_to(edge) and distance < nearest:
			best = unit
			nearest = distance
	return best


func known(id: int) -> Dictionary:
	return units.get(id, before.get(id, {}))


func living() -> Array:
	return units.values().filter(func(unit: Dictionary) -> bool: return unit.hp > 0.0)


func _input(event: InputEvent) -> void:
	if event is InputEventMouse:
		_pointer = event.position


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		match event.button_index:
			MOUSE_BUTTON_WHEEL_UP: _zoom = maxf(_zoom / 1.1, 0.45)
			MOUSE_BUTTON_WHEEL_DOWN: _zoom = minf(_zoom * 1.1, 1.6)
	elif event is InputEventKey and event.pressed:
		if event.keycode in range(KEY_0, KEY_9 + 1) and (mine < 0 or event.keycode == KEY_0):  # players shop with them
			follow = event.keycode - KEY_1
			whole = event.keycode == KEY_0
			_zoom = 1.0
		elif event.keycode == KEY_ESCAPE:
			follow = mine
			whole = false
			_zoom = 1.0


func _process(delta: float) -> void:
	if map.is_empty():
		return
	_move_clock(delta)
	_show_hour(delta)
	_show_figures(delta)
	effects.show_missiles(lances, _clock - _shown_at)
	effects.show_places(ultimates, units)
	_show_reach()
	_move_camera(delta)
	_show_aim()


func _show_figures(delta: float) -> void:
	var guarded := [false, false, false]
	var heroes: Array[Dictionary] = []
	for unit: Dictionary in units.values():
		if unit.kind == "tower" and unit.hp > 0.0:
			guarded[int(unit.team)] = true
		elif unit.kind == "hero" and unit.hp > 0.0:
			heroes.append(unit)
	for unit: Dictionary in living():
		var id := int(unit.id)
		if not figures.has(id):
			figures[id] = Figure.new(unit)
			add_child(figures[id])
		var step := Vector2.ZERO
		if before.has(id):
			step = Vector2(unit.x - before[id].x, unit.y - before[id].y)
		var ahead: Vector2 = facing.get(id, AT_REST.get(unit.kind, Vector2.RIGHT if int(unit.team) == 0 else Vector2.LEFT))
		var spot := _position_of(unit)
		figures[id].seen = camera.is_position_in_frustum(Vector3(spot.x, 1.0, spot.y))
		figures[id].cheers = int(unit.team) == _winner
		var pace := step.length() / _gap * speed if step.length() > 0.02 else 0.0
		figures[id].lift = _height_of(id)
		if figures[id].seen and unit.kind in WATCHERS:
			figures[id].gaze = _watched_by(unit, heroes)
		if unit.kind in ["tower", "base"]:
			figures[id].threatens = heroes.any(func(hero: Dictionary) -> bool: return hero.team != unit.team and Vector2(hero.x - unit.x, hero.y - unit.y).length() < unit.reach + unit.radius + WARNING)
		figures[id].show_state(unit, spot, ahead, pace, guarded[int(unit.team)], delta)
		if figures[id].stepped and figures[id].lift == 0.0:
			effects.step(figures[id].position + figures[id].foot)
	for id: int in figures.keys():
		if not units.has(id) or units[id].hp <= 0.0:  # out of sight
			figures[id].queue_free()
			figures.erase(id)


## How high Bastion is on the way to where its Avalanche comes down.
func _height_of(id: int) -> float:
	for one: Dictionary in ultimates:
		if int(one.id) == id and one.hero == "bastion":
			var done: float = 1.0 - (one.left + _shown_at - _clock) / float(effects.sizes.bastion.time)
			return 4.0 * LEAP * maxf(done * (1.0 - done), 0.0)
	return 0.0


func _show_reach() -> void:
	var hero: Dictionary = units.get(mine, {})
	if hero.is_empty() or hero.hp <= 0.0:
		if _reach:
			_reach.queue_free()
			_reach = null
		return
	if _reach and _reaches != hero.reach:  # it has bought a longer one
		_reach.queue_free()
		_reach = null
	if _reach == null:
		_reaches = hero.reach
		_reach = Shapes.ring(hero.reach + hero.radius, Color(Palette.PALE[mine % 2], 0.4), 0.05, 0.0)
		add_child(_reach)
	_reach.show()
	_reach.position = figures[mine].position + Vector3(0, 0.07, 0)


## Show where an ability of the own hero would go, or nothing for -1. Whether there was something to show.
func take_aim(ability: int) -> bool:
	if aim:
		aim.queue_free()
		aim = null
	var hero: String = units.get(mine, {}).get("hero", "")
	if ability < 0 or hero == "" or ability >= aims[hero].size() or aims[hero][ability] == null:
		return false
	aim = Aim.new(aims[hero][ability], Palette.PALE[mine % 2])
	aim.hide()  # until the next picture knows where the hero stands
	add_child(aim)
	return true


func _show_aim() -> void:
	if aim == null:
		return
	aim.visible = units.get(mine, {}).get("hp", 0.0) > 0.0
	if aim.visible:
		_reach.hide()  # one circle at a time
		var at: Vector3 = figures[mine].position
		aim.point(Vector2(at.x, at.z), cursor())


func _move_camera(delta: float) -> void:
	var corners: Array[Vector2] = []
	var room := 1.5  # around what must be in the picture
	var nearest := 0.0
	if _lost != Vector2.INF and not whole:
		corners = [_lost]
		nearest = NEAREST
	elif units.has(follow) and not whole:
		corners = [_position_of(units[follow])]
		nearest = CLOSE_UP
	elif not whole:
		corners = _scene(delta)
		room = 5.0
		nearest = NEAREST
	if corners.is_empty():
		var half := Vector2(map.half_length, map.half_width)
		corners = [half, -half, Vector2(half.x, -half.y), Vector2(-half.x, half.y)]
	var picture := get_viewport().get_visible_rect().size
	var side := Vector3(1, 0, 1) / sqrt(2.0)
	var low := Vector2(INF, INF)
	var high := -low
	for corner in corners:
		var spot := Vector3(corner.x, 0, corner.y)
		var seen := Vector2(spot.dot(side), spot.dot(LOOKING))
		low = low.min(seen)
		high = high.max(seen)
	var middle := (low + high) / 2.0
	var need := (high - low) / 2.0 + Vector2.ONE * room
	var slope := tan(deg_to_rad(LENS) / 2.0)
	var distance := maxf(need.x * picture.y / picture.x, need.y * sin(PITCH)) / slope
	distance = maxf(distance, nearest) * _zoom
	var focus := side * middle.x + LOOKING * middle.y
	var glide := 1.0 - exp(-(3.5 if _lost != Vector2.INF else 5.0 if follow >= 0 else 2.2) * delta)
	if _distance == 0.0:
		glide = 1.0
	_focus = _focus.lerp(focus, glide)
	_distance = lerpf(_distance, distance, glide)
	camera.size = 2.0 * slope * _distance
	camera.position = _inside(_focus, picture.x / picture.y) + FACING.z * FAR
	effects.heart = _focus
	if effects.shaking > 0.0:
		var now := Time.get_ticks_msec()
		camera.position += 0.12 * effects.shaking * (FACING.y * sin(0.07 * now) + 0.6 * FACING.x * sin(0.053 * now))
	camera.position += effects.kick


## The way to the nearest hero of another team, if one is close. Creatures and heroes keep an eye on it.
func _watched_by(unit: Dictionary, heroes: Array[Dictionary]) -> Vector2:
	var way := Vector2.ZERO
	var nearest := WATCHES
	for other in heroes:
		var there := Vector2(other.x - unit.x, other.y - unit.y)
		if other.team != unit.team and there.length() < nearest:
			nearest = there.length()
			way = there
	return way


## The places of the heroes that the camera should show.
func _scene(delta: float) -> Array[Vector2]:
	var heroes := units.values().filter(func(unit: Dictionary) -> bool: return unit.kind == "hero")
	var team_match := heroes.size() > 2
	heroes = heroes.filter(func(hero: Dictionary) -> bool: return hero.hp > 0.0)
	_stayed += delta
	if team_match and heroes and (_stayed > STAYS or units.get(_star, {}).get("hp", 0.0) <= 0.0):
		_stayed = STAYS - 0.5  # look again soon
		var most := _excitement(units[_star], heroes) if units.get(_star, {}).get("hp", 0.0) > 0.0 else -1
		for hero: Dictionary in heroes:
			var here := _excitement(hero, heroes)
			if here > most:
				most = here
				_star = int(hero.id)
				_stayed = 0.0
	var places: Array[Vector2] = []
	for hero: Dictionary in heroes:
		if not team_match or _apart(hero, units[_star]) < SCENE:
			places.append(_position_of(hero))
	return places


## How much there is to see around a hero: fights first, the larger the better, and ultimates.
func _excitement(star: Dictionary, heroes: Array) -> int:
	var there := [0, 0]
	var special := 0
	for hero: Dictionary in heroes:
		if _apart(hero, star) < SCENE:
			there[int(hero.team)] += 1
			for one: Dictionary in ultimates:
				special += 2 if int(one.id) == int(hero.id) else 0
	return 3 * mini(there[0], there[1]) + there[0] + there[1] + special


static func _apart(one: Dictionary, other: Dictionary) -> float:
	return Vector2(one.x - other.x, one.y - other.y).length()


## The world has an edge. The camera stops before it.
func _inside(focus: Vector3, shape: float) -> Vector3:
	var room := Backdrop.room
	camera.size = minf(camera.size, minf(room.size.y, room.size.x / shape))
	var half := Vector2(camera.size * shape, camera.size) / 2.0
	var at := Vector2(focus.dot(FACING.x), focus.dot(LOOKING) * sin(PITCH))
	at = at.clamp(room.position + half, room.end - half)
	return FACING.x * at.x + LOOKING * at.y / sin(PITCH)


func _position_of(unit: Dictionary) -> Vector2:
	var here := Vector2(unit.x, unit.y)
	var old: Dictionary = before.get(int(unit.id), unit)
	var there := Vector2(old.x, old.y)
	if here.distance_to(there) > JUMP * _gap:
		return here
	return there.lerp(here, clampf(1.0 - (_shown_at - _clock) / _gap, 0.0, 1.0))
