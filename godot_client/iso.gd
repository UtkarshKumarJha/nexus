class_name Iso
## From world units to the minimap's plane, which is turned like the camera: blue's base is at the
## lower left, red's at the upper right.

const GROUND := Transform2D(Vector2(0.866, -0.5), Vector2(0.866, 0.5), Vector2.ZERO)


static func at(x: float, y: float) -> Vector2:
	return GROUND * Vector2(x, y)
