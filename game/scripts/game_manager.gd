extends Node

signal stats_changed
signal status_message(msg: String)
signal zone_changed(zone_name: String)
signal biome_changed(biome_idx: int)
signal weather_changed(weather_idx: int)
signal ui_sfx(sfx_key: String)
signal footstep_triggered(sprinting: bool)

const BIOME_NAMES: PackedStringArray = [
	"Colorado Forest",
	"Alaska Snow",
	"Arizona Canyon",
]

const WEATHER_NAMES: PackedStringArray = [
	"Clear Sky",
	"Rain Storm",
	"Snowfall",
	"Sunset Fog",
]

var health: float = 100.0
var max_health: float = 100.0
var stamina: float = 100.0
var max_stamina: float = 100.0
var battery: float = 100.0
var max_battery: float = 100.0
var fuse_collected: int = 0
var fuse_required: int = 1
var bunker_powered: bool = false
var current_zone: String = "Open World Valley"
var chalk_marks_count: int = 0
var player_world_pos: Vector3 = Vector3.ZERO
var player_yaw: float = 0.0

var current_biome: int = 0
var current_weather: int = 0
var wind_angle: float = 0.65
var inside_tunnel: bool = false

var virtual_move: Vector2 = Vector2.ZERO
var look_delta: Vector2 = Vector2.ZERO
var sprint_held: bool = false

var _player_ref: Node = null
var _world_ref: Node = null


func register_player(p: Node) -> void:
	_player_ref = p


func register_world(w: Node) -> void:
	_world_ref = w


func set_zone(zname: String) -> void:
	if current_zone != zname:
		current_zone = zname
		emit_signal("zone_changed", zname)
		emit_signal("stats_changed")


func cycle_biome() -> void:
	current_biome = (current_biome + 1) % BIOME_NAMES.size()
	emit_signal("ui_sfx", "swoosh")
	emit_signal("biome_changed", current_biome)
	emit_signal("status_message", "Biome: " + BIOME_NAMES[current_biome])
	emit_signal("stats_changed")


func cycle_weather() -> void:
	current_weather = (current_weather + 1) % WEATHER_NAMES.size()
	wind_angle = fmod(wind_angle + 1.1, TAU)
	emit_signal("ui_sfx", "beep")
	emit_signal("weather_changed", current_weather)
	emit_signal("status_message", "Weather: " + WEATHER_NAMES[current_weather])
	emit_signal("stats_changed")


func teleport_to_tunnel_portal() -> void:
	if _world_ref and _world_ref.has_method("move_player_to_tunnel_portal"):
		emit_signal("ui_sfx", "swoosh")
		_world_ref.move_player_to_tunnel_portal()


func play_ui_sfx(key: String) -> void:
	emit_signal("ui_sfx", key)


func damage_player(amount: float, reason: String) -> void:
	health = max(0.0, health - amount)
	emit_signal("ui_sfx", "error")
	emit_signal("status_message", reason + " (-%d HP)" % int(round(amount)))
	emit_signal("stats_changed")
	if health <= 0.0:
		respawn_player()


func heal_player(amount: float, label: String = "Medkit Applied") -> void:
	health = min(max_health, health + amount)
	emit_signal("ui_sfx", "success")
	emit_signal("status_message", label + " (+%d HP)" % int(round(amount)))
	emit_signal("stats_changed")


func recharge_battery(amount: float) -> void:
	battery = min(max_battery, battery + amount)
	emit_signal("ui_sfx", "success")
	emit_signal("status_message", "Battery Pack (+%d%%)" % int(round(amount)))
	emit_signal("stats_changed")


func collect_fuse() -> void:
	fuse_collected += 1
	emit_signal("ui_sfx", "success")
	emit_signal("status_message", "Fuse Found (%d/%d) — Power Bunker Switch!" % [fuse_collected, fuse_required])
	emit_signal("stats_changed")


func respawn_player() -> void:
	health = max_health
	stamina = max_stamina
	battery = max(battery, 60.0)
	if _player_ref and _player_ref.has_method("teleport_to_checkpoint"):
		_player_ref.teleport_to_checkpoint()
	emit_signal("status_message", "Respawned at Checkpoint")
	emit_signal("stats_changed")
