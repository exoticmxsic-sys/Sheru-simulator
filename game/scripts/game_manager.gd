extends Node

const WorldMapData := preload("res://scripts/world_map_data.gd")

signal stats_changed
signal status_message(msg: String)
signal zone_changed(zone_name: String)
signal weather_changed(weather_name: String)
signal ui_sfx(sfx_key: String)
signal footstep_triggered(sprinting: bool)
signal map_toggled(is_open: bool)
signal story_requested
signal waypoint_changed(xz: Vector2, label: String)
signal zone_discovered(zone_id: String, zone_name: String)

const WEATHER_NAMES: PackedStringArray = [
	"Overcast Mist",
	"Rain Storm",
	"Clearing Fog",
	"Golden Sunset",
	"Dusk Mist",
]

# Sequential inspection tour covering all 10 Zones + major Surface Landmarks
const TOUR_SPOTS: Array = [
	{"kind": "zone", "id": "Z1", "label": "Z1 Start Tunnel"},
	{"kind": "landmark", "grid": Vector2(3.48, 8.05), "label": "Crashed Helicopter"},
	{"kind": "landmark", "grid": Vector2(1.75, 8.65), "label": "Swamp Marsh"},
	{"kind": "zone", "id": "Z3", "label": "Z3 Flooded Cavern"},
	{"kind": "landmark", "grid": Vector2(2.68, 6.22), "label": "Logging Village"},
	{"kind": "zone", "id": "Z4", "label": "Z4 Temple Ruins"},
	{"kind": "zone", "id": "Z2", "label": "Z2 Mega Subway Hub"},
	{"kind": "landmark", "grid": Vector2(3.38, 4.45), "label": "Ruined Rail Bridge"},
	{"kind": "zone", "id": "Z9", "label": "Z9 Root Maze"},
	{"kind": "zone", "id": "Z8", "label": "Z8 Crystal Cave"},
	{"kind": "landmark", "grid": Vector2(1.52, 2.38), "label": "NW Waterfall"},
	{"kind": "landmark", "grid": Vector2(5.22, 3.45), "label": "Ranger Outpost"},
	{"kind": "landmark", "grid": Vector2(6.48, 4.42), "label": "Watchtower"},
	{"kind": "zone", "id": "Z7", "label": "Z7 Chemical Vault"},
	{"kind": "zone", "id": "Z5", "label": "Z5 Military Bunker"},
	{"kind": "zone", "id": "Z6", "label": "Z6 Mining Quarry"},
	{"kind": "zone", "id": "Z10", "label": "Z10 Rescue Hill"},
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

var current_weather: int = 0
var current_weather_name: String = "Overcast Mist"
var wind_angle: float = 0.65
var inside_tunnel: bool = false
var map_open: bool = false
var story_open: bool = false
var tour_index: int = 0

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


func set_auto_weather(idx: int, label: String) -> void:
	if current_weather != idx or current_weather_name != label:
		current_weather = idx
		current_weather_name = label
		wind_angle = fmod(wind_angle + 0.85, TAU)
		emit_signal("weather_changed", label)
		emit_signal("stats_changed")


func set_waypoint(xz: Vector2, label: String) -> void:
	active_waypoint_xz = xz
	active_waypoint_name = label
	emit_signal("ui_sfx", "beep")
	emit_signal("waypoint_changed", xz, label)
	emit_signal("status_message", "Waypoint: " + label)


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


func request_story_replay() -> void:
	virtual_move = Vector2.ZERO
	look_delta = Vector2.ZERO
	emit_signal("ui_sfx", "beep")
	emit_signal("story_requested")


func cycle_next_tour_spot() -> void:
	tour_index = (tour_index + 1) % TOUR_SPOTS.size()
	var spot: Dictionary = TOUR_SPOTS[tour_index]
	emit_signal("ui_sfx", "swoosh")
	var label: String = str(spot["label"])
	if str(spot["kind"]) == "zone":
		var zid: String = str(spot["id"])
		if _world_ref and _world_ref.has_method("move_player_to_zone_surface"):
			_world_ref.move_player_to_zone_surface(zid)
	else:
		var g: Vector2 = spot["grid"]
		var xz: Vector2 = WorldMapData.grid_to_xz(g.x, g.y)
		if _world_ref and _world_ref.has_method("move_player_to_surface_xz"):
			_world_ref.move_player_to_surface_xz(xz, label)
	emit_signal("status_message", "Spot %d/%d: %s" % [tour_index + 1, TOUR_SPOTS.size(), label])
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
	emit_signal("status_message", "RESCUE CHOPPER DISPATCHED! All 3 Fuses Online — You Escaped!")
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
