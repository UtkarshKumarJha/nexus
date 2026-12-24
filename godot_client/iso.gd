class_name Iso
## From world units to pixels. Blue's base is at the lower left, red's at the upper right.

const UNIT := 17.0  ## pixels per world unit
const GROUND := Transform2D(Vector2(0.866, -0.5) * UNIT, Vector2(0.866, 0.5) * UNIT, Vector2.ZERO)


static func at(x: float, y: float) -> Vector2:
	return GROUND * Vector2(x, y)


static func of(thing: Dictionary) -> Vector2:
	return at(thing.x, thing.y)
