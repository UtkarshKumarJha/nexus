extends SceneTree
## Checks that the bars of heroes who stand together never stay on each other, nor do numbers.

const Bars := preload("res://bars.gd")


func _initialize() -> void:
	var tags: Array[Tag] = []
	var spots: Array[Vector2] = [Vector2(400, 300), Vector2(410, 301), Vector2(450, 290), Vector2(900, 300), Vector2(520, 270)]
	for spot in spots:
		tags.append(Tag.new())
	var ok := true
	for i in 90:
		for k in tags.size():
			tags[k].position = spots[k]
		Bars.part(tags.duplicate(), 1.0 / 60.0)
	for a in tags:
		for b in tags:
			var apart := (a.position - b.position).abs()
			ok = ok and (a == b or apart.x >= Bars.ROOM.x or apart.y >= Bars.ROOM.y - 0.5)
	ok = ok and tags[1].position == spots[1] and tags[3].position == spots[3]  # in front, and alone
	spots[0].y = 304.0  # a little in front now: nothing may jump
	var before := tags[0].position.y
	for k in tags.size():
		tags[k].position = spots[k]
	Bars.part(tags.duplicate(), 1.0 / 60.0)
	ok = ok and absf(tags[0].position.y - before) < 5.0 and tags[1].position == spots[1]
	var effects := Effects.new()
	for i in 5:
		effects._say("7", Vector3(0.1 * i, 0, 0), Color.WHITE, 17)
	effects._say("8", Vector3(9, 0, 0), Color.WHITE, 17)  # far from the others
	ok = ok and effects.words.map(func(word: Dictionary) -> int: return word.lane) == [0, 1, -1, 2, -2, 0]
	effects.free()
	print("bars work" if ok else "bars fail")
	for tag in tags:
		tag.free()
	quit()
