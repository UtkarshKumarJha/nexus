@tool
extends EditorScenePostImport
## Prepares every character while it is imported.
##
## Each gets a second, simple body: the hull. Nobody sees it. It draws the outline and the shadow, for
## which the many triangles of the real one would be wasted.
##
## Soldiers also get a drill: every moment of their clips as numbers in a picture, so that the graphics
## chip can move a whole crowd of them without bones. ranks.gdshaderinc reads it, march.gd plays it.

const SOLDIERS := ["guard", "veteran", "bulwark", "acolyte"]
const CLIPS := ["run", "idle", "attack", "attack_2", "hit", "death", "cheer"]  ## what moves all the time comes first: small numbers of rows are exact
const ONCE := ["attack", "attack_2", "hit", "death"]
const RATE := 30.0  ## moments for each second
const CELL := 0.09  ## corners in the same cell of this size become one
const FINE := 0.03  ## the same for what hands hold: blades and bows are thin
const ERROR := 0.03  ## how far the surface may then still move, as a share of the size of the body
const FEWEST := 300  ## triangles to stop at


func _post_import(scene: Node) -> Object:
	var body: MeshInstance3D = scene.find_children("*", "MeshInstance3D")[0]
	var hull := MeshInstance3D.new()
	hull.name = "Hull"
	hull.mesh = _simple(body.mesh.surface_get_arrays(0), _hands(body.skin))
	hull.skin = body.skin
	body.get_parent().add_child(hull)
	hull.owner = scene
	hull.skeleton = body.skeleton
	if get_source_file().get_file().get_basename() in SOLDIERS:
		scene.set_meta("drill", _drill(scene, body, hull.mesh))
		for part in scene.get_children():  # a soldier is never drawn in any other way
			scene.remove_child(part)
			part.free()
	return scene


## The bones of what somebody holds.
static func _hands(skin: Skin) -> Array:
	return range(skin.get_bind_count()).filter(func(i: int) -> bool: return skin.get_bind_name(i).begins_with("handslot"))


static func _simple(body: Array, hands: Array) -> ArrayMesh:
	var joined := SurfaceTool.new()
	joined.begin(Mesh.PRIMITIVE_TRIANGLES)
	var cells := {}  # cell -> corner of the hull
	var corners := PackedInt32Array()
	for i: int in body[Mesh.ARRAY_INDEX]:
		var cell: Vector3 = body[Mesh.ARRAY_VERTEX][i].snappedf(FINE if body[Mesh.ARRAY_BONES][4 * i] in hands else CELL)
		if not cells.has(cell):
			cells[cell] = cells.size()
			_add_corner(joined, body, i)
		corners.append(cells[cell])
	var known := {}  # both sides of cloth fall together
	for i in range(0, corners.size(), 3):
		var one := Array(corners.slice(i, i + 3))
		var key := one.duplicate()
		key.sort()
		if key[0] == key[1] or key[1] == key[2] or known.has(key):
			continue
		known[key] = true
		for corner: int in one:
			joined.add_index(corner)
	return _only(joined.commit_to_arrays(), joined.generate_lod(ERROR, 3 * FEWEST))


## A mesh of these triangles alone, without the corners that none of them needs any more.
static func _only(all: Array, triangles: PackedInt32Array) -> ArrayMesh:
	var small := SurfaceTool.new()
	small.begin(Mesh.PRIMITIVE_TRIANGLES)
	var moved := {}
	for i in triangles:
		if not moved.has(i):
			moved[i] = moved.size()
			_add_corner(small, all, i)
		small.add_index(moved[i])
	return small.commit()


static func _add_corner(to: SurfaceTool, all: Array, i: int) -> void:
	to.set_normal(all[Mesh.ARRAY_NORMAL][i])
	to.set_color(all[Mesh.ARRAY_COLOR][i])
	to.set_bones(all[Mesh.ARRAY_BONES].slice(4 * i, 4 * i + 4))
	to.set_weights(all[Mesh.ARRAY_WEIGHTS].slice(4 * i, 4 * i + 4))
	to.add_vertex(all[Mesh.ARRAY_VERTEX][i])


static func _drill(scene: Node, body: MeshInstance3D, hull: Mesh) -> Dictionary:
	var skeleton: Skeleton3D = body.get_parent()
	var player: AnimationPlayer = scene.find_child("AnimationPlayer")
	# The bones in the order of the picture: first all that belong to the legs.
	var binds := range(body.skin.get_bind_count())
	var bone_of := func(bind: int) -> int: return skeleton.find_bone(body.skin.get_bind_name(bind))
	var in_legs := func(bind: int) -> bool: return skeleton.get_bone_name(bone_of.call(bind)) in Motion.LEGS
	var order := binds.filter(in_legs)
	var legs := order.size()
	order.append_array(binds.filter(func(bind: int) -> bool: return not in_legs.call(bind)))

	var wide := 3 + 3 * order.size() + 2
	var numbers := PackedFloat32Array()
	var clips := {}
	for title: String in CLIPS.filter(player.has_animation):
		var clip := player.get_animation(title)
		var moments := ceili(clip.length * RATE) + 1
		clips[title] = [numbers.size() / 4 / wide, moments - 1, title in ONCE]
		for i in moments:
			_pose(skeleton, clip, clip.length * i / (moments - 1), player.get_animation("idle") if title == "hit" else null)
			var hips := _stands(skeleton, skeleton.find_bone("hips"))
			_write(numbers, hips)
			for bind: int in order:  # seen from the hips, so that arms can do one thing and legs another
				_write(numbers, hips.affine_inverse() * _stands(skeleton, bone_of.call(bind)) * body.skin.get_bind_pose(bind))
			for joint: String in ["spine", "head"]:
				var at := hips.affine_inverse() * _stands(skeleton, skeleton.find_bone(joint)).origin
				numbers.append_array([at.x, at.y, at.z, 0.0])
	var picture := Image.create_from_data(wide, numbers.size() / 4 / wide, false, Image.FORMAT_RGBAF, numbers.to_byte_array())
	picture.convert(Image.FORMAT_RGBAH)
	skeleton.reset_bone_poses()

	var shares := binds.map(func(bind: int) -> Vector2:
		return Vector2(_hangs_on(skeleton, bone_of.call(bind), "spine"), _hangs_on(skeleton, bone_of.call(bind), "head")))
	return {
		"moments": ImageTexture.create_from_image(picture), "clips": clips, "legs": legs,
		"body": _for_ranks(body.mesh.surface_get_arrays(0), order, shares),
		"hull": _for_ranks(hull.surface_get_arrays(0), order, shares),
	}


static func _hangs_on(skeleton: Skeleton3D, bone: int, title: String) -> float:
	while bone >= 0:
		if skeleton.get_bone_name(bone) == title:
			return 1.0
		bone = skeleton.get_bone_parent(bone)
	return 0.0


## A flinch only says how far it is from standing straight, so it goes on top of `below`.
static func _pose(skeleton: Skeleton3D, clip: Animation, moment: float, below: Animation) -> void:
	skeleton.reset_bone_poses()
	if below:
		_pose(skeleton, below, 0.0, null)
	for track in clip.get_track_count():
		var bone := skeleton.find_bone(clip.track_get_path(track).get_subname(0))
		var rest := skeleton.get_bone_rest(bone)
		match clip.track_get_type(track):
			Animation.TYPE_POSITION_3D:
				var at := clip.position_track_interpolate(track, moment)
				skeleton.set_bone_pose_position(bone, skeleton.get_bone_pose_position(bone) + at - rest.origin if below else at)
			Animation.TYPE_ROTATION_3D:
				var turn := clip.rotation_track_interpolate(track, moment)
				if below:
					turn = skeleton.get_bone_pose_rotation(bone) * rest.basis.get_rotation_quaternion().inverse() * turn
				skeleton.set_bone_pose_rotation(bone, turn)


## Where a bone is now. The engine only works that out once a frame.
static func _stands(skeleton: Skeleton3D, bone: int) -> Transform3D:
	var at := skeleton.get_bone_pose(bone)
	while skeleton.get_bone_parent(bone) >= 0:
		bone = skeleton.get_bone_parent(bone)
		at = skeleton.get_bone_pose(bone) * at
	return at


static func _write(numbers: PackedFloat32Array, at: Transform3D) -> void:
	for row in 3:
		numbers.append_array([at.basis.x[row], at.basis.y[row], at.basis.z[row], at.origin[row]])


## The same mesh without bones. What the shader needs to know of them is in the spare fields of each corner.
static func _for_ranks(all: Array, order: Array, shares: Array) -> ArrayMesh:
	var moved := PackedFloat32Array()  # bone and weight
	var looks := PackedFloat32Array()  # two colours each, how much it belongs to the upper body and to the head
	for i: int in all[Mesh.ARRAY_VERTEX].size():
		var part := Vector2.ZERO
		for k in range(4 * i, 4 * i + 4):
			var bind: int = all[Mesh.ARRAY_BONES][k]
			moved.append(256 * order.find(bind) + roundi(255.0 * all[Mesh.ARRAY_WEIGHTS][k]))
			part += all[Mesh.ARRAY_WEIGHTS][k] * shares[bind]
		var color: Color = all[Mesh.ARRAY_COLOR][i]
		looks.append_array([256 * color.r8 + color.g8, 256 * color.b8 + color.a8, part.x, part.y])
	var made := []
	made.resize(Mesh.ARRAY_MAX)
	for field: int in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_INDEX]:
		made[field] = all[field]
	made[Mesh.ARRAY_CUSTOM0] = moved
	made[Mesh.ARRAY_CUSTOM1] = looks
	var mesh := ImporterMesh.new()
	# In this renderer a field of bytes or halves loses some of its four numbers (Godot 4.7.2).
	mesh.add_surface(Mesh.PRIMITIVE_TRIANGLES, made, [], {}, null, "",
		Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT | Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT)
	mesh.generate_lods(60.0, 0.0, [])
	return mesh.get_mesh()
