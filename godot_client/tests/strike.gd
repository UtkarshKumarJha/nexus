extends SceneTree
## Checks who shoots and who strikes, and that an ability that lands does not shoot once more.


func _initialize() -> void:
	await process_frame
	var figures := {}
	var units := {}
	for id in 2:
		units[id] = {
			"id": id, "team": id, "kind": "hero", "hero": "kestrel", "x": 4.0 * id, "y": 0.0,
			"radius": 0.5, "reach": 5.0, "hp": 1000.0, "max_hp": 1000.0,
		}
		figures[id] = Figure.new(units[id])
		root.add_child(figures[id])
	var flies := func(reach: float, action: String) -> bool:
		var effects := Effects.new()
		root.add_child(effects)
		var source: Dictionary = units[0].merged({"reach": reach, "doing": {"action": action}}, true)
		effects.add({"kind": "damage", "source": 0, "target": 1, "amount": 50}, source, units[1], figures)
		var found := effects.get_children().any(func(child: Node) -> bool: return child.get_class() == "Node3D")
		effects.free()
		return found
	var ok: bool = flies.call(5.0, "attack") and not flies.call(1.3, "attack") and not flies.call(5.0, "lance")
	print("strikes work" if ok else "strikes fail")
	for figure: Figure in figures.values():
		figure.queue_free()
	await process_frame
	quit()
