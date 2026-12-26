extends SceneTree
## Checks which heroes the camera shows in a team match.


func _initialize() -> void:
	var world := World.new()
	root.add_child(world)
	var hero := func(id: int, x: float) -> Dictionary:
		return {"id": id, "team": id % 2, "kind": "hero", "hp": 1.0, "x": x, "y": 0.0}
	for one: Array in [[0, -30.0], [1, 30.0], [2, 0.0], [3, 4.0], [4, -31.0], [5, 60.0]]:
		world.units[one[0]] = hero.call(one[0], one[1])
	var ok: bool = world._scene(0.1) == [Vector2(0, 0), Vector2(4, 0)]  # the only fight
	world.units[5].x = -28.0  # a larger one begins elsewhere
	ok = ok and world._scene(1.0).size() == 2  # but the camera has only just arrived
	ok = ok and world._scene(World.STAYS).size() == 3
	world.units[0].hp = 0.0
	world.units[4].hp = 0.0
	ok = ok and world._scene(World.STAYS) == [Vector2(0, 0), Vector2(4, 0)]
	for id: int in [2, 3, 5]:
		world.units[id].hp = 0.0
	ok = ok and world._scene(0.1) == [Vector2(30, 0)]  # the last one alive
	world.units[1].hp = 0.0
	ok = ok and world._scene(0.1).is_empty()
	for id: int in [2, 3, 4, 5]:
		world.units.erase(id)
	world.units[0].hp = 1.0
	world.units[1].hp = 1.0
	ok = ok and world._scene(0.1).size() == 2  # a duel: always both
	print("director works" if ok else "director fails")
	quit()
