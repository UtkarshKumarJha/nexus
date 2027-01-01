extends SceneTree
## Checks that all soldiers of a kind are drawn in one go, without those whom nobody sees, and that each
## is told a moment that belongs to the clip it plays.


func _initialize() -> void:
	var world := Node3D.new()
	root.add_child(world)
	var ranks := Ranks.new()
	world.add_child(ranks)
	var figures: Array[Figure] = []
	for i in 12:
		var unit := {"id": 3 * i, "team": i % 2, "kind": "minion", "reach": 1.0, "hp": 50.0, "max_hp": 100.0}
		figures.append(Figure.new(unit))
		world.add_child(figures[-1])
		figures[-1].show_state(unit, Vector2(i, 0), Vector2.RIGHT, 2.0, false, 0.02)
	figures[0].seen = false
	await process_frame
	await process_frame
	var model := figures[0].march.model
	var counts := func() -> Array: return ranks._drawn[model].map(func(part: MultiMesh) -> int: return part.visible_instance_count)
	var ok: bool = ranks._drawn.size() == 1 and counts.call() == [11, 11]
	ok = ok and ranks._sheets.visible_instance_count == 11 and ranks._rings[0].visible_instance_count == 5
	figures[1].attack(Vector2.RIGHT)
	figures[2].fall(4.0)
	await create_timer(0.1).timeout
	ok = ok and ranks._rings[0].visible_instance_count == 4 and counts.call() == [11, 11]
	for pair: Array in [[1, figures[1].march._arms, 3], [2, "death", 0], [3, "run", 0]]:
		var march := figures[pair[0]].march
		var known: Array = March.drill(model).clips[pair[1]]
		var row: float = march.numbers()[pair[2]]
		ok = ok and row >= known[0] and row <= known[0] + known[1]
	await create_timer(1.0).timeout
	ok = ok and counts.call() == [10, 10] and figures[1].march.numbers()[4] >= 0.0
	print("ranks work" if ok else "ranks fail")
	world.queue_free()
	await process_frame
	quit()
