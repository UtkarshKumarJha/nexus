class_name Sound
extends Node
## Everything one hears. Each event has its sound, which comes from where it happens in the picture:
## further left or right, and quieter when it is far outside. Music follows how hot a fight is.
##
## Keys: M for all sound, N for the music alone. Both are remembered.
##
## At a high speed of the match only what matters is heard, or it would be one long noise.

const FOLDER := "res://assets/sounds/"
const SETTINGS := "user://sound.cfg"
const VOICES := 14  ## that play at the same time
const SAME := 3  ## and so many of them with one sound
const GAPS: Array[int] = [110, 45, 45, 45]  ## milliseconds between two of the same sound, by weight
const WHOLE := 1.0  ## decibels for all of it. A limiter catches what is too loud together
const SIDES: Array[float] = [-0.65, -0.3, 0.0, 0.3, 0.65]  ## where a sound can come from
const NORMAL := 19.3  ## height of the picture in world units when it shows a fight
const OUTSIDE := 14.0  ## decibels that a sound loses for each half picture that it is outside
const FAINT := -30.0  ## quieter than that is not worth playing
const MUSIC := -7.0  ## decibels, below what the files have
const COOLS := 0.12  ## of the heat of a fight, in each second
const HEAT := {"attack": 0.10, "ability": 0.28}  ## of a hero who hurts another one
enum { SMALL, USUAL, STRONG, GREAT }  ## how much a sound matters. A GREAT one is heard everywhere
const FASTEST: Array[float] = [2.0, 4.0, 12.0, 1000.0]  ## speeds of the match up to which each is heard
const CASTS := {  ## of each hero, by the number of the action
	"kestrel": {2: "lance", 3: "slipstep", 4: "lancefall"},
	"bastion": {2: "quake", 3: "bulwark", 4: "avalanche"},
	"willow": {2: "snare", 3: "mend", 4: "wildbloom"},
}
const LANDS := {"Lance": "lance_hit", "Snare": "snare_hit"}  ## what flies is heard once more
const BLOWS := {"kestrel": ["bow", "arrow_hit"], "bastion": ["hammer", ""], "willow": ["staff", "leaf_hit"]}

var world: Node3D
var on := true
var music := true
var played := {}  ## name -> how often, for tests
var deaf := DisplayServer.get_name() == "headless"  ## nobody listens, so it only counts
var _library := {}  ## name -> its variants
var _voices: Array[AudioStreamPlayer] = []
var _busy: Array[Dictionary] = []  ## of each voice: name, weight, since
var _last := {}  ## name -> when it began last, in milliseconds
var _calm := AudioStreamPlayer.new()
var _battle := AudioStreamPlayer.new()
var _forest := AudioStreamPlayer.new()
var _heat := 0.0  ## of the fight in the picture, 0 to 1
var _home := {}  ## hero -> the voice that hums while it is on the way home


func _ready() -> void:
	var settings := ConfigFile.new()
	if settings.load(SETTINGS) == OK:
		on = settings.get_value("sound", "on", true)
		music = settings.get_value("sound", "music", true)
	for side in SIDES:
		var bus := AudioServer.bus_count
		AudioServer.add_bus()
		AudioServer.set_bus_name(bus, "side %.2f" % side)
		if side != 0.0:
			var turned := AudioEffectPanner.new()
			turned.pan = side
			AudioServer.add_bus_effect(bus, turned)
	for i in VOICES:
		_voices.append(AudioStreamPlayer.new())
		_busy.append({"name": "", "weight": SMALL, "since": 0})
		add_child(_voices[i])
	for file in ResourceLoader.list_directory(FOLDER):
		if file.ends_with(".wav"):
			var title := file.get_basename().rsplit("_", true, 1)[0]
			_library.get_or_add(title, []).append(load(FOLDER + file))
	for part: Array in [[_calm, "calm", MUSIC], [_battle, "battle", -60.0], [_forest, "forest", 0.0]]:
		part[0].stream = load(FOLDER + part[1] + ".ogg")
		part[0].stream.loop = true
		part[0].volume_db = part[2]
		add_child(part[0])
	var limiter := AudioEffectHardLimiter.new()
	limiter.pre_gain_db = WHOLE
	limiter.ceiling_db = -0.5
	AudioServer.add_bus_effect(0, limiter)
	AudioServer.set_bus_mute(0, not on)


func _unhandled_key_input(event: InputEvent) -> void:
	if not event.is_pressed() or event.is_echo() or event.keycode not in [KEY_M, KEY_N]:
		return
	if event.keycode == KEY_M:
		on = not on
		AudioServer.set_bus_mute(0, not on)
	else:
		music = not music
	_start_loops()
	var settings := ConfigFile.new()
	settings.set_value("sound", "on", on)
	settings.set_value("sound", "music", music)
	settings.save(SETTINGS)


## A match begins.
func start() -> void:
	for voice in _voices:
		voice.stop()
	_home = {}
	_heat = 0.0
	_start_loops()


## The server is gone, so nothing happens any more.
func stop() -> void:
	for player: AudioStreamPlayer in [_calm, _battle, _forest]:
		player.stop()


## Nobody hears a loop that is switched off, so nobody has to unpack it either.
func _start_loops() -> void:
	for part: Array in [[_forest, on], [_calm, on and music]]:
		if deaf:
			continue
		if part[1] and not part[0].playing:
			part[0].play()
		elif not part[1]:
			part[0].stop()
	if not (on and music):
		_battle.stop()


func _process(delta: float) -> void:
	_heat = maxf(_heat - COOLS * delta, 0.0)
	var wanted := MUSIC if _heat > 0.35 or (_heat > 0.12 and _battle.playing) else -60.0
	if wanted > -60.0 and _calm.playing and not _battle.playing:
		_battle.volume_db = -30.0
		_battle.play(fmod(_calm.get_playback_position() + AudioServer.get_time_since_last_mix(), _battle.stream.get_length()))
	if _battle.playing:
		_battle.volume_db = move_toward(_battle.volume_db, wanted, (30.0 if wanted > -60.0 else 9.0) * delta)
		if _battle.volume_db < -45.0:
			_battle.stop()
	for id: int in _home.keys():
		var hero: Dictionary = world.known(id)
		if hero.get("recall", 0.0) <= 0.0:  # it has arrived, or somebody hit it
			_fade(_home[id])
			_home.erase(id)


func _fade(voice: AudioStreamPlayer) -> void:
	var end := create_tween()
	end.tween_property(voice, "volume_db", -40.0, 0.12)
	end.tween_callback(voice.stop)


## What just happened in the picture.
func tell(event: Dictionary, source: Dictionary, target: Dictionary) -> void:
	match event.kind:
		"damage": _tell_blow(event, source, target)
		"cast": _tell_cast(int(event.amount), source)
		"death": _tell_death(target)
		"fracture": play("crack", target, STRONG)
		"recall": play("home", target, USUAL)
		"respawn": play("home", target, USUAL, -8.0)
		"level_up": play("level", target, USUAL, 0.0 if _is_mine(target) else -9.0)
		"gold":
			if _is_mine(target):
				play("coin", target, USUAL)
		"buy": play("buy", target, USUAL, 0.0 if _is_mine(target) else -9.0)


func _tell_blow(event: Dictionary, source: Dictionary, target: Dictionary) -> void:
	if source.is_empty() or target.is_empty():
		return
	var small := -7.0 if target.kind == "minion" else 0.0
	var ability: bool = event.get("action", "attack") != "attack"
	if source.kind == "hero" and target.kind == "hero":
		_heat = minf(_heat + HEAT["ability" if ability else "attack"], 1.0)
	if ability:
		if event.action in LANDS:
			play(LANDS[event.action], target, STRONG, small)
		return
	match source.kind:
		"hero":
			var pair: Array = BLOWS[source.hero]
			play(pair[0], source, USUAL, small)
			if pair[1]:
				_later(world.speed * Effects.flight(event, source), play.bind(pair[1], target, USUAL, small))
		"tower", "base":
			play("tower", source, USUAL, small, 1.0 if source.kind == "tower" else 0.8)
			_later(world.speed * Effects.flight(event, source), play.bind("tower_hit", target, USUAL, small))
		"minion": play("spark" if source.reach > 1.0 else "steel", source, SMALL)
		"camp": play("hammer", source, SMALL, -4.0, 0.85)
		"warden": play("hammer", source, USUAL, 0.0, 0.65)
	if target.kind in ["tower", "base"]:
		play("wall", target, SMALL, 0.0 if source.kind == "hero" else -7.0)


func _tell_cast(action: int, source: Dictionary) -> void:
	if source.is_empty():
		return
	match action:
		5: play("renew", source, USUAL)
		6: play("wellspring", source, USUAL)
		7:
			var hum := play("recall", source, USUAL, 0.0 if _is_mine(source) else -8.0)
			if hum:
				_home[int(source.id)] = hum
		_:
			var title: String = CASTS[source.hero].get(action, "")
			play(title, source, STRONG)
			if title == "avalanche":
				_later(world.effects.sizes.bastion.time, func() -> void: play("avalanche_land", world.known(int(source.id)), STRONG))


func _tell_death(target: Dictionary) -> void:
	match target.get("kind"):
		"hero": play("hero_down", target, GREAT, -3.0)
		"tower": play("tower_down", target, GREAT)
		"base": _later(maxf(World.FLIGHT - 0.46, 0.0), play.bind("nexus_down", target, GREAT))
		"minion": play("soldier_down", target, SMALL)
		"camp": play("beast_down", target, USUAL)
		"warden": play("beast_down", target, GREAT, 2.0, 0.72)


## What the herald calls out. `side` is the team that it is good for, or 2.
func announce(title: String, side: int, special: bool) -> void:
	if title == "THE SIEGE BEGINS":
		play("siege", {}, GREAT)
	elif world.mine >= 0 and side < 2:
		play("fanfare" if side == world.mine % 2 else "dirge", {}, GREAT)
	elif special:
		play("fanfare", {}, GREAT)


## The end, for whoever watches or plays. The winner is -1 after a draw.
func finish(winner: int) -> void:
	_heat = 0.0
	play("defeat" if winner < 0 or (world.mine >= 0 and world.mine % 2 != winner) else "victory", {}, GREAT)


## `seconds` of the match, however fast it is played.
func _later(seconds: float, what: Callable) -> void:
	get_tree().create_timer(seconds / maxf(world.speed, 0.1)).timeout.connect(what)


func _is_mine(unit: Dictionary) -> bool:
	return not unit.is_empty() and int(unit.id) == world.effects.purse


## Play a sound from where `unit` is, or from everywhere. Returns the voice, if one is free for it.
func play(title: String, unit: Dictionary, weight: int, louder := 0.0, pitch := 1.0) -> AudioStreamPlayer:
	if not on or not _library.has(title) or world.speed > FASTEST[weight]:
		return null
	var now := Time.get_ticks_msec()
	if now - _last.get(title, -1000) < GAPS[weight]:
		return null
	var side := 0.0
	if not unit.is_empty():
		var picture: Vector2 = world.get_viewport().get_visible_rect().size
		var spot: Vector2 = (world.on_screen(Vector2(unit.x, unit.y)) / picture - Vector2(0.5, 0.5)) * 2.0
		side = clampf(spot.x, -1.0, 1.0)
		var beyond := maxf(maxf(absf(spot.x), absf(spot.y)) - 1.0, 0.0)
		var lost := OUTSIDE * beyond + 6.0 * maxf(log(world.camera.size / NORMAL) / log(2.0), 0.0)
		louder -= minf(lost, 9.0) if weight == GREAT else lost
	if louder < FAINT:
		return null
	var free := _voice_for(title, weight)
	if free < 0:
		return null
	_last[title] = now
	played[title] = played.get(title, 0) + 1
	if deaf:
		return null
	_busy[free] = {"name": title, "weight": weight, "since": now}
	var voice := _voices[free]
	voice.stream = _library[title].pick_random()
	voice.volume_db = louder
	voice.pitch_scale = pitch * randf_range(0.95, 1.05) if weight < GREAT else pitch
	voice.bus = "side %.2f" % SIDES[roundi((side + 1.0) / 2.0 * (SIDES.size() - 1))]
	voice.play()
	return voice


## A silent voice, or else the oldest one of those that matter less. -1 if there is none.
func _voice_for(title: String, weight: int) -> int:
	var best := -1
	var same := 0
	for i in VOICES:
		if not _voices[i].playing:
			if best < 0 or _voices[best].playing:
				best = i
			continue
		same += int(_busy[i].name == title)
		if _busy[i].weight < weight and (best < 0 or (_voices[best].playing and _busy[i].since < _busy[best].since)):
			best = i
	return best if same < SAME else -1
