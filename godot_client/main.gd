extends Node
## Passes what the server says on to the world and the heads-up display, and orders back.

@onready var connection: Node = $Connection
@onready var orders: Node = $Orders
@onready var world: Node3D = $World
@onready var bars: Control = $Screen/Bars
@onready var hud: Control = $Screen/Sheet/View/Hud
@onready var herald: Node2D = $Screen/Herald
@onready var speeds: HBoxContainer = $Screen/Speeds
@onready var title: TextureRect = $Screen/Title
@onready var sound: Sound = $Sound

var _strangers := true  ## nobody has a costume yet


func _ready() -> void:
	orders.world = world
	orders.hud = hud
	hud.world = world
	bars.world = world
	$Screen/Hurt.world = world
	world.happened.connect(hud.tell)
	herald.hud = hud
	world.happened.connect(herald.tell)
	sound.world = world
	world.happened.connect(sound.tell)
	herald.called.connect(sound.announce)
	hud.ended.connect(sound.finish)
	orders.ordered.connect(connection.send)
	orders.useless.connect(hud.refuse)
	orders.useless.connect(func(_ability: int) -> void: sound.play("no", {}, Sound.STRONG))
	speeds.chosen.connect(connection.send)
	connection.message_received.connect(receive)
	connection.status_changed.connect(_on_status_changed)


func receive(message: Dictionary) -> void:
	match message.get("type"):
		"welcome":
			_strangers = true
			bars.scaled = 1.0 if message.names.size() <= 2 else 0.78
			world.start(message)
			hud.start(message)
			herald.start()
			sound.start()
			if title:
				title.leave()
				title = null  # it is only for the first match
		"snapshot":
			if _strangers:
				_strangers = false
				Figure.hand_out_costumes(message.units + message.hidden)
			world.show_snapshot(message)
			hud.show_snapshot(message)
			herald.show_siege(message.siege)
		"stats":
			hud.show_stats(message.heroes)
		"speed":
			world.speed = message.speed
			hud.speed = message.speed
			speeds.show_speed(message.speed, message.choices)
		"seats":
			orders.open_seats = message.free
			hud.show_seats(message.free)
		"seat":
			_play(int(message.seat))
		"refused":
			push_warning("the server refused: %s" % message.reason)


func _on_status_changed(text: String) -> void:
	if text != "":
		_play(-1)  # whoever reconnects has to take the seat again
		speeds.hide()
		sound.stop()
	hud.show_status(text)


func _play(hero: int) -> void:
	orders.hero = hero
	world.mine = hero
	world.follow = hero
	hud.show_mine(hero)
