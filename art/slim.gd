extends SceneTree
## Called by slim.py: takes a body as plain numbers and gives back fewer triangles for the same corners.

## How far the surface may move, as a share of the size of the body. Cloth and plates are thin: with
## 0.004 their dark inside already comes through. Look at the result from close up, from both sides.
const ERROR := 0.002
const FEWEST := 0.4  ## share of the triangles to stop at


func _initialize() -> void:
	var names := OS.get_cmdline_user_args()
	var body := FileAccess.open(names[0], FileAccess.READ)
	var count := body.get_32()
	var corners := body.get_32()
	var points := body.get_buffer(12 * count).to_vector3_array()
	var normals := body.get_buffer(12 * count).to_vector3_array()
	var spots := body.get_buffer(8 * count).to_vector2_array()
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in count:
		tool.set_normal(normals[i])
		tool.set_uv(spots[i])
		tool.add_vertex(points[i])
	for i in body.get_buffer(4 * corners).to_int32_array():
		tool.add_index(i)
	var fewer := tool.generate_lod(ERROR, int(FEWEST * corners))
	FileAccess.open(names[1], FileAccess.WRITE).store_buffer(fewer.to_byte_array())
	quit()
