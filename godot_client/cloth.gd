class_name Cloth
extends RefCounted
## How a cape hangs: its hem is a weight on a spring that the still air holds back. So it trails behind
## a runner, swings past when they stop, and flies aside when they turn or are thrown.

const PULL := 6.0  ## how fast it swings, in radians a second: a heavy cape takes about a second
const AIR := 3.4  ## how much the air slows it
const LONG := 1.1  ## from the shoulder to the hem, in units of a body without its size
const WIDEST := 0.62  ## how far aside the hem comes: nobody's cape stands level
const BEHIND := 0.35  ## where it hangs, seen from the middle of the body
const FORWARD := 0.08  ## and how far it comes towards the legs: there is a body
const STEP := 1.0 / 60.0

var swing := Vector3.ZERO  ## of the hem, as the body sees it
var _hem := Vector2.INF  ## in the world
var _hung := Vector2.ZERO  ## where it hung before
var _pace := Vector2.ZERO


## The body stands at `at`, looks along `turn` and is `size` times as large as its model.
func move(at: Vector2, turn: float, size: float, delta: float) -> void:
	var back := -Vector2(sin(turn), cos(turn))
	var hangs := at + back * BEHIND * size
	if _hem.distance_to(hangs) > 4.0 * size:  # the first time, or carried home
		_hem = hangs
		_hung = hangs
		_pace = Vector2.ZERO
	var steps := ceili(delta / STEP)
	for i in steps:  # the same swing, however long a picture takes
		_pace += (PULL * PULL * (_hung.lerp(hangs, (i + 1.0) / steps) - _hem) - AIR * _pace) * delta / steps
		_hem += _pace * delta / steps
	_hung = hangs
	var aside := (_hem - hangs) / size
	var behind := aside.dot(back)
	var across := aside - behind * back
	var held := across + maxf(behind, -FORWARD) * back
	held = held.limit_length(WIDEST)
	if held != aside:  # it hit the body, or is as far as it can go
		_hem = hangs + held * size
		_pace = _pace.limit_length(6.0 * size)
	var turned := held.rotated(turn)  # x and z of the world, and +z is ahead
	swing = Vector3(turned.x, LONG - sqrt(LONG * LONG - held.length_squared()), turned.y)
