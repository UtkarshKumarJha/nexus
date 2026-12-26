extends SceneTree
## The automatic quality takes polish away only when that helps, and gives it back.


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var quality := Quality.new()
	quality.sun = DirectionalLight3D.new()
	root.add_child(quality)
	quality.set_process(false)
	# [share of the frames that arrive, milliseconds of drawing, the level after that]
	for step: Array in [
		[0.5, 5.0, 2],  # something else holds it up
		[0.5, 30.0, 1], [0.5, 0.0, 0], [0.5, 30.0, 0],
		[1.0, 9.0, 0], [1.0, 0.0, 0], [1.0, 3.0, 1], [1.0, 3.0, 2], [1.0, 3.0, 2],
	]:
		quality.choose(step[0], step[1])
		if quality.level != step[2]:
			printerr("after %s the level is %d" % [step, quality.level])
			return quit(1)
	for wide: Array in [[Vector2i(1920, 1200), 1.0], [Vector2i(3840, 2160), 0.538]]:  # a large screen
		root.size = wide[0]
		if absf(root.scaling_3d_scale - wide[1]) > 0.01:
			printerr("%s is drawn at %.2f of its size" % [wide[0], root.scaling_3d_scale])
			return quit(1)
	quality.sun.free()
	print("quality works")
	quit()
