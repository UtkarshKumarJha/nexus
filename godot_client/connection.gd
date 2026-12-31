extends Node
## Keeps a WebSocket to the server open and hands over its messages.
##
## Another server: godot --path godot_client -- --server=ws://host:port/match

signal message_received(message: Dictionary)
signal status_changed(text: String)  ## empty when all is well

const PROTOCOL := 14
const RETRY_SECONDS := 2.0

var server := "ws://127.0.0.1:8765/match"
var _socket: WebSocketPeer
var _retry_in := 0.0
var _refused := false


func _ready() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--server="):
			server = argument.trim_prefix("--server=")
	_open()


func _process(delta: float) -> void:
	if _refused:
		return
	if _socket == null:
		_retry_in -= delta
		if _retry_in <= 0.0:
			_open()
		return
	_socket.poll()
	while _socket.get_available_packet_count() > 0 and not _refused:
		_read(_socket.get_packet().get_string_from_utf8())
	if _socket.get_ready_state() == WebSocketPeer.STATE_CLOSED:
		_socket = null
		_retry_in = RETRY_SECONDS
		status_changed.emit("No match at %s\nStart one with: uv run python -m backend" % server)


func send(message: Dictionary) -> void:
	if _socket != null and _socket.get_ready_state() == WebSocketPeer.STATE_OPEN:
		_socket.send_text(JSON.stringify(message))


func _open() -> void:
	_socket = WebSocketPeer.new()
	_socket.inbound_buffer_size = 1 << 20
	if _socket.connect_to_url(server) != OK:
		_refused = true
		status_changed.emit("%s is not a server address" % server)


func _read(text: String) -> void:
	var message: Variant = JSON.parse_string(text)
	if message is not Dictionary:
		push_warning("ignored a message that is not a JSON object")
		return
	if message.get("type") == "welcome":
		if int(message.get("protocol", -1)) != PROTOCOL:
			_refused = true
			_socket.close()
			status_changed.emit(
				"The server speaks protocol %s, this client %s.\nUpdate the older one."
				% [message.get("protocol"), PROTOCOL]
			)
			return
		status_changed.emit("")
	message_received.emit(message)
