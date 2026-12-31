class_name Aim
extends Node3D
## Where an ability would go, while a player holds its key: a path, a place, or everything around.
## Whatever touches the mark is hit. The numbers come from the server.

const PATH := preload("res://shaders/aim.gdshader")

var _reach: float
var _path: MeshInstance3D
var _spot: MeshInstance3D


func _init(how: Dictionary, color: Color) -> void:
	_reach = how.reach
	if how.shape == "line":
		var strip := PlaneMesh.new()
		strip.size = Vector2(2.0 * how.radius, _reach)
		strip.center_offset.z = 0.5 * _reach
		_path = Shapes.thing(strip, Shapes.paint(PATH, {"color": color, "size": strip.size}))
		add_child(_path)
		return
	_spot = Shapes.ring(how.radius, color, 0.07, 0.7)
	add_child(_spot)
	if _reach > 0.0:
		add_child(Shapes.ring(_reach, Color(color, 0.45), 0.05, 0.0, 40.0))


func point(from: Vector2, to: Vector2) -> void:
	position = Vector3(from.x, 0.08, from.y)
	var way := to - from
	if _path:
		_path.rotation.y = atan2(way.x, way.y)
	else:
		way = way.limit_length(_reach)
		_spot.position = Vector3(way.x, 0.0, way.y)
