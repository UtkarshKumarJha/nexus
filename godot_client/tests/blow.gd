extends SceneTree
## Checks that a blow pushes a body away, that it comes back, that the last one throws it, and that the
## body then turns into light and is gone.


func _initialize() -> void:
	var ok := await _works("camp") and await _works("minion")  # one has bones, the other is drawn by Ranks
	print("blows work" if ok else "blows fail")
	quit()


func _works(kind: String) -> bool:
	var unit := {"id": 3, "team": 1, "kind": kind, "reach": 1.0, "hp": 50.0, "max_hp": 100.0, "shield": 0.0}
	var figure := Figure.new(unit)
	root.add_child(figure)
	var show := func(delta: float) -> void:
		figure.show_state(unit, Vector2(5, 5), Vector2.RIGHT, 0.0, false, delta)
	show.call(0.01)
	var ok := figure._model.position == Vector3.ZERO
	for share: float in [0.04, 1.0]:
		figure.hit(Vector2.RIGHT, share)
		var furthest := 0.0
		for i in 100:
			show.call(0.01)
			furthest = maxf(furthest, figure._model.position.x)
			ok = ok and figure._model.position.x >= 0.0
		ok = ok and is_equal_approx(snappedf(furthest, 0.01), Figure.SHOVE * sqrt(share))
		ok = ok and figure._model.position == Vector3.ZERO
	figure.hit(Vector2.UP, 1.0)
	figure.fall(1.0)
	await create_timer(0.6).timeout
	ok = ok and figure._model.position.z < -0.5
	ok = ok and (figure.march.gone == 0.0 if figure.march else figure._skin.shader == Figure.PERSON)
	await create_timer(Figure.LIES + 0.5 * Figure.DISSOLVES - 0.6).timeout
	var gone: float = figure.march.gone if figure.march else figure._skin.get_shader_parameter("gone")
	ok = ok and (figure.march or figure._skin.shader == Figure.LEAVING) and gone > 0.1 and gone < 0.9
	await create_timer(Figure.DISSOLVES).timeout
	return ok and not is_instance_valid(figure)
