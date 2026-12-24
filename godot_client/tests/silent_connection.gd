extends Node
## Stands in for the real connection, and never says anything.

signal message_received(message: Dictionary)
signal status_changed(text: String)


func send(_message: Dictionary) -> void:
	pass
