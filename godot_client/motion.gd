class_name Motion
extends AnimationTree
## Moves the bones of one character. The legs stand or run while the arms may be busy with something
## else, so a hero can shoot on the run. What the clips promise is in assets/characters.py.

const LEGS := [
	"root", "hips", "upperleg.l", "lowerleg.l", "foot.l", "toes.l", "upperleg.r", "lowerleg.r",
	"foot.r", "toes.r",
]
const STATES := ["idle", "run", "cheer", "death", "recall"]  ## only heroes have the last one
const FASTEST := 9.0  ## body lengths a second, more is only a blur
const FLINCH := 0.5  ## seconds from one flinch to the next

var _skeleton: Skeleton3D
var _states: Array
var _spine := 0
var _head := 0
var shield := []  ## its lower and upper end, seen from the left hand
var _joints: Array
var _left_hand := 0
var _arms := AnimationNodeAnimation.new()
var _legs := AnimationNodeAnimation.new()
var _state := ""
var _since_hit := FLINCH


func _init(model: Node3D) -> void:
	var player: AnimationPlayer = model.find_child("AnimationPlayer")
	_skeleton = model.find_children("*", "Skeleton3D")[0]
	_spine = _skeleton.find_bone("spine")
	_head = _skeleton.find_bone("head")
	_left_hand = _skeleton.find_bone("handslot.l")
	_joints = ["upperleg.l", "lowerleg.l", "foot.l", "toes.l", "upperleg.r", "lowerleg.r", "foot.r", "toes.r"].map(_skeleton.find_bone)
	_states = STATES.filter(player.has_animation)
	for title: String in _states:
		if title != "death":
			player.get_animation(title).loop_mode = Animation.LOOP_LINEAR
	add_animation_library("", player.get_animation_library(""))
	root_node = ^".."
	callback_mode_process = ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree_root = _plan(str(model.get_path_to(_skeleton)))
	player.free()
	model.add_child(self)
	be("idle")
	advance(randf())  # not all in step


## One of the states. Over it an attack, first the arms, then the legs. Over
## all that, a flinch.
func _plan(skeleton: String) -> AnimationNodeBlendTree:
	var plan := AnimationNodeBlendTree.new()
	var body := AnimationNodeTransition.new()
	body.xfade_time = 0.15
	for i in _states.size():
		body.add_input(_states[i])
		plan.add_node(_states[i], _clip(_states[i]))
	plan.add_node("body", body)
	for i in _states.size():
		plan.add_node(_states[i] + "_pace", AnimationNodeTimeScale.new())
		plan.connect_node(_states[i] + "_pace", 0, _states[i])
		plan.connect_node("body", i, _states[i] + "_pace")
	var arms := _over(0.05, 0.15)
	var legs := _over(0.05, 0.12)
	for i in _skeleton.get_bone_count():
		var bone := _skeleton.get_bone_name(i)
		(legs if bone in LEGS else arms).set_filter_path(NodePath(skeleton + ":" + bone), true)
	arms.filter_enabled = true
	legs.filter_enabled = true
	var flinch := _over(0.04, 0.2)
	flinch.mix_mode = AnimationNodeOneShot.MIX_MODE_ADD
	_arms.animation = "attack"
	_legs.animation = "attack"
	var below := "body"
	for layer: Array in [["arms", arms, _arms], ["legs", legs, _legs], ["flinch", flinch, _clip("hit")]]:
		plan.add_node(layer[0], layer[1])
		plan.add_node(layer[0] + "_clip", layer[2])
		plan.connect_node(layer[0], 0, below)
		plan.connect_node(layer[0], 1, layer[0] + "_clip")
		below = layer[0]
	plan.connect_node("output", 0, below)
	return plan


static func _clip(title: String) -> AnimationNodeAnimation:
	var clip := AnimationNodeAnimation.new()
	clip.animation = title
	return clip


static func _over(from: float, to: float) -> AnimationNodeOneShot:
	var layer := AnimationNodeOneShot.new()
	layer.fadein_time = from
	layer.fadeout_time = to
	return layer


## What the whole body does. `pace` is body lengths a second for a run, below 0 backwards.
func be(state: String, pace := 1.0) -> void:
	if state != _state:
		_state = state
		self["parameters/body/transition_request"] = state
		if state != "idle":
			_ask("legs", AnimationNodeOneShot.ONE_SHOT_REQUEST_FADE_OUT)
	self["parameters/%s_pace/scale" % state] = clampf(pace, -FASTEST, FASTEST)


func runs() -> bool:
	return _state == "run"


## `whole`: with the legs too, even on the run.
func act(title: String, whole := false) -> void:
	_arms.animation = title
	_ask("arms", AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)
	if whole or _state == "idle":
		_legs.animation = title
		_ask("legs", AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)


func flinch() -> void:
	if _since_hit >= FLINCH:
		_since_hit = 0.0
		_ask("flinch", AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)


func die(pace: float) -> void:
	for layer: String in ["arms", "legs", "flinch"]:
		_ask(layer, AnimationNodeOneShot.ONE_SHOT_REQUEST_FADE_OUT)
	be("death", pace)
	callback_mode_process = ANIMATION_CALLBACK_MODE_PROCESS_IDLE


## `twist` turns everything above the hips, to aim at what is not ahead, and `glance` only the head.
## `hang` bends somebody forward who has lost their senses, up to 1.
func move(delta: float, twist := 0.0, glance := 0.0, hang := 0.0) -> void:
	_since_hit += delta
	advance(delta)
	_turn(_spine, twist)
	_turn(_head, glance)
	_turn(_spine, 0.4 * hang, Vector3.RIGHT)
	_turn(_head, 0.5 * hang, Vector3.RIGHT)


## Around the vertical or another way, with everything that hangs on the bone.
func _turn(bone: int, angle: float, around := Vector3.UP) -> void:
	if absf(angle) > 0.01:
		var below := _skeleton.get_bone_global_pose(_skeleton.get_bone_parent(bone))
		var up := (below.basis.inverse() * around).normalized()
		_skeleton.set_bone_pose_rotation(bone, Quaternion(up, angle) * _skeleton.get_bone_pose_rotation(bone))


## Where both legs are, and a shield, for cloth that must not go through them.
func limbs() -> PackedVector3Array:
	var found := PackedVector3Array()
	for bone: int in _joints:
		found.append(_skeleton.get_bone_global_pose(bone).origin)
	for end: Vector3 in shield:
		found.append(_skeleton.get_bone_global_pose(_left_hand) * end)
	return found


## Where something in the hand of a bone is now, in the world.
func place(bone: String, spot: Vector3) -> Vector3:
	return _skeleton.global_transform * _skeleton.get_bone_global_pose(_skeleton.find_bone(bone)) * spot


func _ask(layer: String, what: AnimationNodeOneShot.OneShotRequest) -> void:
	self["parameters/%s/request" % layer] = what
