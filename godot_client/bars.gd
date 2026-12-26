extends Control
## Health above every unit, and the numbers that float up from them. Drawn over the 3D world, so
## they stay sharp and equally large at every distance.

var world: Node3D
var _tags := {}  ## id of a unit -> what hangs above it. It moves in every frame, but is drawn rarely
var _spoke := false


func _process(_delta: float) -> void:
	var gone := _tags.duplicate()
	for unit: Dictionary in world.living():
		var id := int(unit.id)
		var figure: Figure = world.figures.get(id)
		if figure == null:
			continue
		gone.erase(id)
		if not _tags.has(id):
			_tags[id] = Tag.new()
			add_child(_tags[id])
		_tags[id].visible = figure.seen
		if figure.seen:
			_tags[id].position = world.camera.unproject_position(figure.position + Vector3(0, figure.height, 0))
			_tags[id].show_unit(unit)
	for id: int in gone:
		_tags[id].queue_free()
		_tags.erase(id)
	if world.effects.words or _spoke:
		queue_redraw()


func _draw() -> void:
	_spoke = not world.effects.words.is_empty()
	for word: Dictionary in world.effects.words:
		var done: float = word.age / word.life
		var spot: Vector2 = world.camera.unproject_position(word.at) - Vector2(0, 44 * sqrt(done))
		var pop := 1.0 + 0.7 * maxf(1.0 - word.age / 0.14, 0.0)
		Kit.text(self, word.text, spot, int(word.points * pop), Color(word.color, 1.0 - done * done * done), Kit.MIDDLE)
