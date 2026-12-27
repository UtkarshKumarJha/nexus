extends StyleBox
## A plate of slate with a metal edge. Its picture has two pixels for each unit on the screen, which no
## box of the engine can do.

const SHEET := preload("res://assets/panels/panels.webp")
const SIDE := 96.0  ## of its picture
const SHADE := 8.0  ## pixels of shadow around it
const RIM := Vector2(28, 28)  ## pixels that are never stretched

var kind := 0  ## see Kit
var color := Color.WHITE


func _draw(on: RID, box: Rect2) -> void:
	var large := Rect2(2.0 * box.position, 2.0 * box.size).grow(SHADE)
	RenderingServer.canvas_item_add_set_transform(on, Transform2D(0.0, Vector2(0.5, 0.5), 0.0, Vector2.ZERO))
	RenderingServer.canvas_item_add_nine_patch(
		on, large, Rect2(SIDE * kind, 0, SIDE, SIDE), SHEET.get_rid(), RIM, RIM,
		RenderingServer.NINE_PATCH_STRETCH, RenderingServer.NINE_PATCH_STRETCH, true, color
	)
	RenderingServer.canvas_item_add_set_transform(on, Transform2D.IDENTITY)
