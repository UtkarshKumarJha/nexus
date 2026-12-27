extends TextureRect
## The picture at the start. The engine shows it from the first moment, see project.godot, and here it
## stays until the first match has been loaded. Then it gives way to the match and leaves the memory.

const FADE := 0.8  ## seconds


func leave() -> void:
	var panels := get_parent().get_children()
	panels.erase(self)
	for panel: CanvasItem in panels:
		panel.modulate = Color(0, 0, 0, 0)  # black: the sheet has its colours multiplied already
	for i in 3:  # loading takes so long that the first pictures would skip the fade
		await get_tree().process_frame
	var end := create_tween().set_parallel()
	end.tween_property(self, "modulate:a", 0.0, FADE)
	for panel: CanvasItem in panels:
		end.tween_property(panel, "modulate", Color.WHITE, FADE)
	end.chain().tween_callback(queue_free)
