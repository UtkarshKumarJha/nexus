class_name Kit
## The pieces that everything on the display is drawn with, so that it all looks alike.

const FONT := preload("res://assets/fonts/engraved.tres")
const Plate := preload("res://plate.gd")
const ICONS := preload("res://assets/panels/icons.webp")
const DARK := Color(0.03, 0.045, 0.075, 0.92)
const EDGE := Color(0.02, 0.03, 0.05, 0.85)
enum { LEFT, MIDDLE, RIGHT }  ## which end of a text is at its spot
enum { BLUE, RED, GOLD, IRON }  ## the edge of a plate; the first two are the teams
const READY := Rect2(0, 104, 64, 64)  ## where things are in the sheet of plates
const WAITS := Rect2(64, 104, 64, 64)
const COIN := Rect2(128, 104, 64, 64)
const GLOSS := Rect2(204, 106, 8, 60)
const PLAIN := Rect2(228, 108, 8, 8)
const SIGNS: Array[String] = [  ## the abilities, in the order of their pictures
	"Lance", "Slipstep", "Lancefall", "Quake", "Bulwark", "Avalanche", "Snare", "Mend", "Wildbloom",
	"Renew", "Wellspring", "Recall",
]

static var _plates := {}


static func panel(on: CanvasItem, box: Rect2, kind := IRON) -> void:
	on.draw_style_box(plate(kind), box)


static func plate(kind: int, color := Color.WHITE) -> StyleBox:
	var key := [kind, color]
	if not _plates.has(key):
		_plates[key] = Plate.new()
		_plates[key].kind = kind
		_plates[key].color = color
	return _plates[key]


## A bar with a dark frame. `lost` is a share that has just gone, `extra` one that comes on top.
static func bar(on: CanvasItem, box: Rect2, share: float, color: Color, lost := 0.0, extra := 0.0) -> void:
	on.draw_texture_rect_region(Plate.SHEET, box.grow(2.0), PLAIN, DARK)
	var width := box.size.x * clampf(share, 0.0, 1.0)
	if lost > share:
		var gone := Vector2(box.size.x * minf(lost, 1.0) - width, box.size.y)
		on.draw_texture_rect_region(Plate.SHEET, Rect2(box.position + Vector2(width, 0), gone), PLAIN, Color("ffe3a8"))
	on.draw_texture_rect_region(Plate.SHEET, Rect2(box.position, Vector2(width, box.size.y)), GLOSS, color)
	if extra > 0.0:
		var above := Vector2(box.size.x * minf(extra, 1.0), box.size.y * 0.35)
		on.draw_texture_rect_region(Plate.SHEET, Rect2(box.position, above), PLAIN)


## Text becomes smaller when it is wider than `room`.
static func text(
	on: CanvasItem, words: String, at: Vector2, points: int, color := Palette.TEXT, end := LEFT,
	room := 0.0, edge := 5
) -> void:
	var width := FONT.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, points).x
	if room > 0.0 and width > room:
		points = maxi(int(points * room / width), 8)
		width = FONT.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, points).x
	var start := at - Vector2(width * [0.0, 0.5, 1.0][end], 0)
	if edge > 0:
		var around := Color(EDGE, EDGE.a * color.a)
		on.draw_string_outline(FONT, start, words, HORIZONTAL_ALIGNMENT_LEFT, -1, points, edge, around)
	on.draw_string(FONT, start, words, HORIZONTAL_ALIGNMENT_LEFT, -1, points, color)


static func badge(on: CanvasItem, middle: Vector2, radius: float, number: int) -> void:
	var half := Vector2.ONE * (radius + 2.5)
	on.draw_texture_rect_region(Plate.SHEET, Rect2(middle - half, 2.0 * half), COIN)
	text(on, str(number), middle + Vector2(0, radius * 0.45), int(radius * 1.25), Palette.TEXT, MIDDLE, 0.0, 0)


## The face of a hero, which comes with its ring. See portrait.gd.
static func portrait(on: CanvasItem, middle: Vector2, radius: float, face: Texture2D, alive: bool) -> void:
	var half := Vector2.ONE * radius * Portrait.ROOM
	on.draw_texture_rect(face, Rect2(middle - half, 2.0 * half), false, Color.WHITE if alive else Color(0.36, 0.38, 0.44))


## A square with the picture of an ability. While it waits, a shade runs around it like a clock.
## `from` is the level at which the hero will learn it, if it has not.
static func ability(on: CanvasItem, box: Rect2, name: String, wait: float, full: float, key := "", from := 0) -> void:
	var ready := wait <= 0.0 and from == 0
	var which := SIGNS.find(name)
	var side := ICONS.get_width() / 4.0
	var picture := Rect2(Vector2(which % 4, which / 4) * side, Vector2(side, side)).grow(-5.0)
	var light := Color.WHITE if ready else Color(0.60, 0.64, 0.74)
	on.draw_texture_rect_region(ICONS, box.grow(-0.06 * box.size.x), picture, light)
	var middle := box.get_center()
	if from == 0 and not ready:
		var left := clampf(wait / maxf(full, 0.01), 0.0, 1.0)
		var shade := PackedVector2Array([middle])
		var half := box.size.x * 0.43
		for i in 25:
			var way := Vector2.from_angle(-PI / 2 - TAU * left * i / 24.0)
			shade.append(middle + way * half / maxf(absf(way.x), absf(way.y)))
		if left > 0.01:
			on.draw_colored_polygon(shade, Color(0.01, 0.02, 0.04, 0.55))
	on.draw_texture_rect_region(Plate.SHEET, box.grow(0.04 * box.size.x), READY if ready else WAITS)
	if from > 0:
		if box.size.y > 30.0:
			text(on, "LV %d" % from, middle + Vector2(0, box.size.y * 0.12), int(box.size.y * 0.32), Palette.TEXT, MIDDLE)
	elif not ready:
		text(on, str(ceili(wait)), middle + Vector2(0, box.size.y * 0.18), int(box.size.y * 0.50), Palette.TEXT, MIDDLE)
	if key != "":
		text(on, key, box.position + Vector2(5, 13), 12, Palette.GOLD)


## A small tower, or a castle.
static func building(on: CanvasItem, at: Vector2, castle: bool, color: Color) -> void:
	on.draw_rect(Rect2(at + Vector2(-3.5, -3), Vector2(7, 9)), color)
	var roof := [at + Vector2(-5.5, -3), at + Vector2(0, -10), at + Vector2(5.5, -3)]
	on.draw_colored_polygon(PackedVector2Array(roof), color)
	if castle:
		on.draw_rect(Rect2(at + Vector2(-8, 0), Vector2(16, 6)), color)
