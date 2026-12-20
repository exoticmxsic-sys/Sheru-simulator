extends Node

const WorldMapData := preload("res://scripts/world_map_data.gd")

signal stats_changed
signal status_message(msg: String)
signal zone_changed(zone_name: String)
signal biome_changed(biome_idx: int)
signal weather_changed(weather_idx: int)
signal ui_sfx(sfx_key: String)
signal footstep_triggered(sprinting: bool)
signal map_toggled(is_open: bool)
signal waypoint_changed(xz: Vector2, label: String)
signal zone_discovered(zone_id: String, zone_name: String)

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
var fuse_required: int = 3
var bunker_powered: bool = false
var mission_complete: bool = false
var current_zone: String = "Z1: Collapsed Start Tunnel"
var current_zone_id: String = "Z1"
var current_grid_cell: String = "E10"
var chalk_marks_count: int = 0
var player_world_pos: Vector3 = Vector3.ZERO
var player_yaw: float = 0.0

var discovered_zones: Dictionary = {"Z1": true}
var discovered_campfires: Dictionary = {"camp_start": true}
var active_waypoint_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z2")
var active_waypoint_name: String = "Z2: Central Mega Subway Hub"
var last_campfire_name: String = "Crash Site Campfire"
var last_campfire_pos: Vector3 = Vector3.ZERO

var current_biome: int = 0
var current_weather: int = 0
var wind_angle: float = 0.65
var inside_tunnel: bool = false
var map_open: bool = false

var virtual_move: Vector2 = Vector2.ZERO
var look_delta: Vector2 = Vector2.ZERO
var sprint_held: bool = false

var _player_ref: Node = null
var _world_ref: Node = null


func register_player(p: Node) -> void:
	_player_ref = p


func register_world(w: Node) -> void:
	_world_ref = w


func set_zone(zname: String, zone_id: String = "") -> void:
	if zone_id != "":
		current_zone_id = zone_id
		if not discovered_zones.has(zone_id):
			discovered_zones[zone_id] = true
			emit_signal("zone_discovered", zone_id, zname)
			emit_signal("ui_sfx", "success")
			emit_signal("status_message", "Discovered: " + zname)
	if current_zone != zname:
		current_zone = zname
		emit_signal("zone_changed", zname)
		emit_signal("stats_changed")


func set_grid_cell(cell: String) -> void:
	if current_grid_cell != cell:
		current_grid_cell = cell
		emit_signal("stats_changed")


func set_waypoint(xz: Vector2, label: String) -> void:
	active_waypoint_xz = xz
	active_waypoint_name = label
	emit_signal("ui_sfx", "beep")
	emit_signal("waypoint_changed", xz, label)
	emit_signal("status_message", "Waypoint Set: " + label)


func toggle_map(force_state: int = -1) -> void:
	if force_state == -1:
		map_open = not map_open
	else:
		map_open = (force_state == 1)
	if map_open:
		virtual_move = Vector2.ZERO
		look_delta = Vector2.ZERO
	emit_signal("ui_sfx", "swoosh")
	emit_signal("map_toggled", map_open)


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
	if inside_tunnel:
		exit_to_surface(current_zone_id)
	elif _world_ref and _world_ref.has_method("move_player_to_zone_surface"):
		emit_signal("ui_sfx", "swoosh")
		_world_ref.move_player_to_zone_surface("Z2")


func enter_underground(zone_id: String) -> void:
	if _world_ref and _world_ref.has_method("enter_underground_zone"):
		emit_signal("ui_sfx", "swoosh")
		_world_ref.enter_underground_zone(zone_id)


func exit_to_surface(zone_id: String) -> void:
	if _world_ref and _world_ref.has_method("exit_underground_to_surface"):
		emit_signal("ui_sfx", "swoosh")
		_world_ref.exit_underground_to_surface(zone_id)


func fast_travel_to_zone(zone_id: String) -> void:
	if _world_ref and _world_ref.has_method("move_player_to_zone_surface"):
		emit_signal("ui_sfx", "swoosh")
		toggle_map(0)
		_world_ref.move_player_to_zone_surface(zone_id)


func save_campfire(camp_id: String, camp_name: String, pos: Vector3) -> void:
	discovered_campfires[camp_id] = true
	last_campfire_name = camp_name
	last_campfire_pos = pos
	health = max_health
	stamina = max_stamina
	battery = minf(max_battery, battery + 35.0)
	if _player_ref:
		_player_ref.checkpoint_pos = pos
	emit_signal("ui_sfx", "success")
	emit_signal("status_message", "Saved at %s! (+HP / +BAT)" % camp_name)
	emit_signal("stats_changed")


func complete_extraction() -> void:
	if fuse_collected < fuse_required:
		emit_signal("ui_sfx", "error")
		emit_signal("status_message", "Rescue Radio Needs %d/%d Fuses!" % [fuse_collected, fuse_required])
		return
	mission_complete = true
	bunker_powered = true
	emit_signal("ui_sfx", "success")
	emit_signal("status_message", "RESCUE CHOPPER DISPATCHED! All 3 Fuses Online — You Escaped The Endless Tunnels!")
	emit_signal("stats_changed")


func play_ui_sfx(key: String) -> void:
	emit_signal("ui_sfx", key)


func damage_player(amount: float, reason: String) -> void:
	health = maxf(0.0, health - amount)
	emit_signal("ui_sfx", "error")
	emit_signal("status_message", reason + " (-%d HP)" % int(round(amount)))
	emit_signal("stats_changed")
	if health <= 0.0:
		respawn_player()


func heal_player(amount: float, label: String = "Medkit Applied") -> void:
	health = minf(max_health, health + amount)
	emit_signal("ui_sfx", "success")
	emit_signal("status_message", label + " (+%d HP)" % int(round(amount)))
	emit_signal("stats_changed")


func recharge_battery(amount: float) -> void:
	battery = minf(max_battery, battery + amount)
	emit_signal("ui_sfx", "success")
	emit_signal("status_message", "Battery Pack (+%d%%)" % int(round(amount)))
	emit_signal("stats_changed")


func collect_fuse(label: String = "") -> void:
	fuse_collected += 1
	emit_signal("ui_sfx", "success")
	if fuse_collected >= fuse_required:
		emit_signal("status_message", "ALL FUSES FOUND (%d/%d)! Head to Z10 Rescue Hill Helipad!" % [fuse_collected, fuse_required])
		set_waypoint(WorldMapData.get_zone_surface_xz("Z10"), "Z10: Rescue Hill Helipad")
	else:
		var extra: String = (" — " + label) if label != "" else ""
		emit_signal("status_message", "Fuse Found (%d/%d)%s" % [fuse_collected, fuse_required, extra])
	emit_signal("stats_changed")


func respawn_player() -> void:
	health = max_health
	stamina = max_stamina
	battery = maxf(battery, 60.0)
	if inside_tunnel:
		exit_to_surface(current_zone_id)
	if _player_ref and _player_ref.has_method("teleport_to_checkpoint"):
		_player_ref.teleport_to_checkpoint()
	emit_signal("status_message", "Respawned at " + last_campfire_name)
	emit_signal("stats_changed")
