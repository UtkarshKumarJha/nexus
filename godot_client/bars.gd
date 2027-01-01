extends Control
## Health above every unit, and the numbers that float away from beside and behind the bars. Drawn over the 3D world, so
## they stay sharp and equally large at every distance.

const ROOM := Vector2(122, 27)  ## that the bar of a hero needs, with its level and a gap
const BESIDE := 66.0  ## from the middle of a bar to where its numbers begin

static var scaled := 1.0  ## bars are smaller when more than two heroes play, so that they hide less of a fight

var world: Node3D
var _tags := {}  ## id of a unit -> what hangs above it. It moves in every frame, but is drawn rarely
var _learnt := false
var _spoke := false


func _process(delta: float) -> void:
	var heroes: Array[Tag] = []
	var gone := _tags.duplicate()
	for unit: Dictionary in world.living():
		var id := int(unit.id)
		var figure: Figure = world.figures.get(id)
		if figure == null:
			continue
		gone.erase(id)
		if not _tags.has(id):
			_tags[id] = Tag.new()
			_tags[id].show_behind_parent = true  # nothing covers the numbers
			_tags[id].scale = Vector2.ONE * scaled
			add_child(_tags[id])
			if unit.kind != "hero":
				move_child(_tags[id], 0)  # under those of heroes
		_tags[id].visible = figure.seen
		if figure.seen:
			_tags[id].position = world.camera.unproject_position(figure.position + Vector3(0, figure.height, 0))
			_tags[id].show_unit(unit)
			if unit.kind == "hero":
				heroes.append(_tags[id])
	part(heroes, delta)
	for word: Dictionary in world.effects.words:
		if _tags.has(word.id) and _tags[word.id].visible:
			word.spot = _tags[word.id].position  # and stays where it was when the unit is gone
	for id: int in gone:
		_tags[id].queue_free()
		_tags.erase(id)
	if world.effects.words or _spoke:
		queue_redraw()


## Moves bars that would cover each other apart: whoever stands further back has the higher one. A bar
## that is already raised stays so until its hero is clearly in front, so that two never swap to and fro.
static func part(tags: Array[Tag], delta: float) -> void:
	tags.sort_custom(func(a: Tag, b: Tag) -> bool: return a.position.y - 0.5 * a.raised > b.position.y - 0.5 * b.raised)
	var taken: Array[Vector2] = []
	for tag in tags:
		var spot := tag.position
		for other in taken:
			if absf(spot.x - other.x) < ROOM.x * scaled and absf(spot.y - other.y) < ROOM.y * scaled:
				spot.y = other.y - ROOM.y * scaled
		taken.append(spot)
		tag.raised = lerpf(tag.raised, tag.position.y - spot.y, 1.0 - exp(-14.0 * delta))
		tag.position.y -= tag.raised


func _draw() -> void:
	if not _learnt:
		_learnt = true
		Kit.learn(self)
	_spoke = not world.effects.words.is_empty()
	for word: Dictionary in world.effects.words:
		if not word.has("spot"):  # out of the picture
			continue
		var done: float = word.age / word.life
		var side := 1 - 2 * (int(word.lane) % 2)  # to the right and the left in turn, then further out
		var spot: Vector2 = word.spot + Vector2(side * (BESIDE + 44 * (int(word.lane) / 2) + 22 * sqrt(done)), 5 - word.high - 8 * sqrt(done))
		var pop := 1.0 + 0.7 * maxf(1.0 - word.age / 0.14, 0.0)
		draw_set_transform(spot, 0.0, Vector2.ONE * pop)  # a larger font would have to be painted first
		Kit.text(self, word.text, Vector2.ZERO, word.points, Color(word.color, 1.0 - done * done * done), Kit.LEFT if side > 0 else Kit.RIGHT)
