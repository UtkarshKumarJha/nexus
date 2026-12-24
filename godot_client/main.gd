extends Node2D
## Passes what the server says on to the world and the heads-up display.

@onready var connection: Node = $Connection
@onready var world: Node2D = $World
@onready var hud: Control = $Screen/Hud


func _ready() -> void:
	connection.message_received.connect(receive)
	connection.status_changed.connect(hud.show_status)


func receive(message: Dictionary) -> void:
	match message.get("type"):
		"welcome":
			world.start(message)
			hud.start(message)
		"snapshot":
			world.show_snapshot(message)
			hud.show_snapshot(message)
