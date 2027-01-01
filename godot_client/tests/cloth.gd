extends SceneTree
## Checks that a cape trails behind a runner, swings past when they stop, comes to rest, and flies aside
## in a turn, however long a picture takes.


func _initialize() -> void:
	var ok := true
	for delta: float in [1.0 / 120.0, 1.0 / 25.0]:
		var cloth := Cloth.new()
		var at := Vector2.ZERO
		for i in int(2.0 / delta):
			at.y += 4.0 * delta
			cloth.move(at, 0.0, 1.4, delta)
		ok = ok and cloth.swing.z < -0.2 and cloth.swing.z >= -Cloth.WIDEST and absf(cloth.swing.x) < 0.01 and cloth.swing.y > 0.0
		var nearest := -1.0
		for i in int(5.0 / delta):
			cloth.move(at, 0.0, 1.4, delta)
			nearest = maxf(nearest, cloth.swing.z)
		ok = ok and nearest > 0.03 and nearest <= Cloth.FORWARD + 0.001 and cloth.swing.length() < 0.01
		cloth.move(at, PI / 2, 1.4, delta)
		ok = ok and absf(cloth.swing.x) > 0.1
		cloth.move(at + Vector2(50, 0), PI / 2, 1.4, delta)  # carried home
		ok = ok and cloth.swing.length() < 0.01
	print("cloth works" if ok else "cloth fails")
	quit()
