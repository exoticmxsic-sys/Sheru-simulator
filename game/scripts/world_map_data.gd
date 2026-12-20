extends RefCounted

# Single source of truth for the 2km x 2km "THE ENDLESS TUNNELS" Tactical Map Blueprint.
# Grid: Columns A..J (X = 0..2000m, West -> East), Rows 1..10 (Z = 0..2000m, North -> South).
# 1 grid cell = 200m x 200m.

const WORLD_SIZE: float = 2000.0
const GRID_CELLS: int = 10
const CELL_SIZE: float = 200.0
const UG_Y: float = -65.0
const UG_ORIGIN: Vector3 = Vector3(1000.0, UG_Y, 1000.0)

const COL_LETTERS: PackedStringArray = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]

static func grid_to_xz(col_f: float, row_f: float) -> Vector2:
	return Vector2(col_f * CELL_SIZE, row_f * CELL_SIZE)


static func xz_to_grid(pos_xz: Vector2) -> Vector2:
	return Vector2(pos_xz.x / CELL_SIZE, pos_xz.y / CELL_SIZE)


static func xz_to_grid_label(pos_xz: Vector2) -> String:
	var c_idx: int = clampi(int(floor(pos_xz.x / CELL_SIZE)), 0, GRID_CELLS - 1)
	var r_idx: int = clampi(int(floor(pos_xz.y / CELL_SIZE)) + 1, 1, GRID_CELLS)
	return "%s%d" % [COL_LETTERS[c_idx], r_idx]


static func get_zones() -> Array:
	return [
		{
			"id": "Z1",
			"num": 1,
			"short": "Start Tunnel",
			"name": "Z1: Collapsed Start Tunnel",
			"grid": Vector2(4.35, 9.20),
			"clear_r": 46.0,
			"color": Color(0.95, 0.72, 0.25),
			"has_portal": true,
			"portal_yaw": 0.0,
			"ug_off": Vector3(-8.0, 0.0, 66.0),
			"desc": "South rubble portal near crashed rescue helicopter. Underground route leads north to Central Hub.",
		},
		{
			"id": "Z2",
			"num": 2,
			"short": "Subway Hub",
			"name": "Z2: Central Mega Subway Hub",
			"grid": Vector2(5.05, 5.75),
			"clear_r": 64.0,
			"color": Color(0.98, 0.85, 0.32),
			"has_portal": true,
			"portal_yaw": 180.0,
			"ug_off": Vector3(0.0, 0.0, 0.0),
			"desc": "Massive cross-shaped underground rail junction linking South Start, Mining Shaft, Bunker & River.",
		},
		{
			"id": "Z3",
			"num": 3,
			"short": "Flooded Cavern",
			"name": "Z3: Flooded Cavern & Sunken River",
			"grid": Vector2(1.45, 7.15),
			"clear_r": 50.0,
			"color": Color(0.26, 0.78, 0.92),
			"has_portal": true,
			"portal_yaw": 90.0,
			"ug_off": Vector3(-58.0, 0.0, 22.0),
			"desc": "Sunken limestone cave pools north of the Swamp Marsh. Watch for cave bats and vipers.",
		},
		{
			"id": "Z4",
			"num": 4,
			"short": "Catacombs",
			"name": "Z4: Ancient Catacombs & Temple Ruins",
			"grid": Vector2(1.25, 4.95),
			"clear_r": 56.0,
			"color": Color(0.82, 0.70, 0.48),
			"has_portal": true,
			"portal_yaw": 90.0,
			"ug_off": Vector3(-58.0, 0.0, -26.0),
			"desc": "Weathered stone temple columns above dark spider-infested crypt passages.",
		},
		{
			"id": "Z5",
			"num": 5,
			"short": "Military Bunker",
			"name": "Z5: Military Bunker & Bio-Lab",
			"grid": Vector2(8.65, 5.20),
			"clear_r": 58.0,
			"color": Color(0.58, 0.72, 0.80),
			"has_portal": true,
			"portal_yaw": -90.0,
			"ug_off": Vector3(58.0, 0.0, -24.0),
			"desc": "Reinforced concrete compound housing Bio-Lab pods, blast door and Fuse #2.",
		},
		{
			"id": "Z6",
			"num": 6,
			"short": "Mining Shaft",
			"name": "Z6: Deep Mining Shaft & Drill Quarry",
			"grid": Vector2(7.45, 8.05),
			"clear_r": 62.0,
			"color": Color(0.86, 0.56, 0.28),
			"has_portal": true,
			"portal_yaw": -45.0,
			"ug_off": Vector3(58.0, 0.0, 24.0),
			"desc": "Excavated quarry pit with headframe tower, mine rail loop, boring drill & Fuse #1.",
		},
		{
			"id": "Z7",
			"num": 7,
			"short": "Chemical Vault",
			"name": "Z7: Toxic Sewer & Chemical Vault",
			"grid": Vector2(7.95, 3.35),
			"clear_r": 50.0,
			"color": Color(0.42, 0.92, 0.30),
			"has_portal": true,
			"portal_yaw": 180.0,
			"ug_off": Vector3(18.0, 0.0, -62.0),
			"desc": "Recessed concrete vault filled with glowing chemical tanks and toxic gas vents.",
		},
		{
			"id": "Z8",
			"num": 8,
			"short": "Crystal Cave",
			"name": "Z8: Underground Crystal Cave",
			"grid": Vector2(2.55, 2.30),
			"clear_r": 46.0,
			"color": Color(0.48, 0.88, 1.0),
			"has_portal": true,
			"portal_yaw": 120.0,
			"ug_off": Vector3(-62.0, 0.0, -86.0),
			"desc": "Bioluminescent cyan & magenta crystal cavern linked east to the Secret Root Maze.",
		},
		{
			"id": "Z9",
			"num": 9,
			"short": "Root Maze",
			"name": "Z9: Secret Root Maze",
			"grid": Vector2(3.85, 3.35),
			"clear_r": 52.0,
			"color": Color(0.72, 0.50, 0.32),
			"has_portal": true,
			"portal_yaw": 160.0,
			"ug_off": Vector3(-14.0, 0.0, -86.0),
			"desc": "Twisted ancient tree-root labyrinth hiding Fuse #3. Drop chalk arrows so you don't get lost!",
		},
		{
			"id": "Z10",
			"num": 10,
			"short": "Rescue Hill",
			"name": "Z10: Grand Exit Archway & Rescue Hill",
			"grid": Vector2(6.35, 1.95),
			"clear_r": 58.0,
			"color": Color(0.32, 0.96, 0.58),
			"has_portal": false,
			"portal_yaw": 180.0,
			"ug_off": Vector3.ZERO,
			"desc": "Final extraction ridge with fenced Helipad, Radio Tower & Grand Exit Archway. Bring 3 Fuses!",
		},
	]


static func get_zone(zone_id: String) -> Dictionary:
	for z_var in get_zones():
		var z: Dictionary = z_var
		if str(z["id"]) == zone_id:
			return z
	return {}


static func get_zone_surface_xz(zone_id: String) -> Vector2:
	var z: Dictionary = get_zone(zone_id)
	if z.is_empty():
		return grid_to_xz(4.35, 9.20)
	var g: Vector2 = z["grid"]
	return grid_to_xz(g.x, g.y)


static func get_zone_ug_pos(zone_id: String) -> Vector3:
	var z: Dictionary = get_zone(zone_id)
	if z.is_empty():
		return UG_ORIGIN
	var off: Vector3 = z["ug_off"]
	return UG_ORIGIN + off


static func get_landmarks() -> Array:
	return [
		{"id": "waterfall", "name": "Waterfall", "grid": Vector2(1.52, 2.38), "clear_r": 28.0, "kind": "water"},
		{"id": "swamp", "name": "Swamp Marsh", "grid": Vector2(1.75, 8.65), "clear_r": 58.0, "kind": "swamp"},
		{"id": "logging_village", "name": "Abandoned Logging Village", "grid": Vector2(2.68, 6.22), "clear_r": 42.0, "kind": "village"},
		{"id": "crashed_heli", "name": "Crashed Rescue Helicopter", "grid": Vector2(3.48, 8.05), "clear_r": 26.0, "kind": "wreck"},
		{"id": "ruined_rail_bridge", "name": "Ruined Rail Bridge", "grid": Vector2(3.38, 4.45), "clear_r": 18.0, "kind": "bridge"},
		{"id": "south_rail_bridge", "name": "South Rail Bridge", "grid": Vector2(4.05, 6.85), "clear_r": 18.0, "kind": "bridge"},
		{"id": "ranger_outpost", "name": "Ranger Outpost", "grid": Vector2(5.22, 3.45), "clear_r": 38.0, "kind": "outpost"},
		{"id": "ranger_pond", "name": "Outpost Pond", "grid": Vector2(5.55, 3.92), "clear_r": 24.0, "kind": "pond"},
		{"id": "watchtower", "name": "Watchtower", "grid": Vector2(6.48, 4.42), "clear_r": 22.0, "kind": "tower"},
	]


static func get_campfires() -> Array:
	return [
		{"id": "camp_start", "name": "Crash Site Campfire", "grid": Vector2(3.85, 8.38)},
		{"id": "camp_village", "name": "Logging Village Campfire", "grid": Vector2(2.58, 5.95)},
		{"id": "camp_outpost", "name": "Ranger Outpost Campfire", "grid": Vector2(5.12, 3.65)},
		{"id": "camp_rescue", "name": "Rescue Hill Signal Fire", "grid": Vector2(6.02, 2.30)},
	]


static func get_fuse_markers() -> Array:
	return [
		{"id": "fuse_z6", "label": "Fuse #1 (Z6 Quarry Tunnel)", "zone_id": "Z6", "grid": Vector2(7.30, 7.90)},
		{"id": "fuse_z5", "label": "Fuse #2 (Z5 Military Bio-Lab)", "zone_id": "Z5", "grid": Vector2(8.75, 5.15)},
		{"id": "fuse_z9", "label": "Fuse #3 (Z9 Secret Root Maze)", "zone_id": "Z9", "grid": Vector2(3.85, 3.30)},
	]


static func get_river_grid_points() -> PackedVector2Array:
	return PackedVector2Array([
		Vector2(1.48, 2.55),
		Vector2(1.85, 3.30),
		Vector2(2.45, 3.82),
		Vector2(3.12, 4.25),
		Vector2(3.48, 4.78),
		Vector2(3.26, 5.50),
		Vector2(3.58, 6.26),
		Vector2(4.06, 6.94),
		Vector2(4.72, 7.58),
		Vector2(5.22, 8.36),
		Vector2(5.28, 9.24),
		Vector2(5.12, 10.0),
	])


static func get_dirt_roads() -> Array:
	return [
		PackedVector2Array([
			Vector2(4.25, 9.05),
			Vector2(3.75, 8.45),
			Vector2(3.42, 7.95),
			Vector2(2.90, 7.15),
			Vector2(2.70, 6.30),
			Vector2(2.15, 5.65),
			Vector2(1.50, 5.10),
		]),
		PackedVector2Array([
			Vector2(2.58, 6.35),
			Vector2(2.05, 6.85),
			Vector2(1.58, 7.15),
		]),
		PackedVector2Array([
			Vector2(5.05, 5.35),
			Vector2(5.18, 4.55),
			Vector2(5.22, 3.55),
			Vector2(5.78, 2.95),
			Vector2(6.22, 2.25),
		]),
		PackedVector2Array([
			Vector2(5.45, 5.50),
			Vector2(6.05, 4.88),
			Vector2(6.48, 4.42),
			Vector2(7.15, 3.85),
			Vector2(7.85, 3.45),
		]),
		PackedVector2Array([
			Vector2(6.55, 4.52),
			Vector2(7.45, 4.85),
			Vector2(8.42, 5.15),
		]),
		PackedVector2Array([
			Vector2(8.55, 4.95),
			Vector2(8.35, 4.15),
			Vector2(8.05, 3.55),
		]),
		PackedVector2Array([
			Vector2(8.45, 5.55),
			Vector2(7.98, 6.75),
			Vector2(7.55, 7.80),
		]),
		PackedVector2Array([
			Vector2(5.08, 3.48),
			Vector2(4.42, 3.42),
			Vector2(3.92, 3.35),
		]),
		PackedVector2Array([
			Vector2(3.62, 7.85),
			Vector2(4.25, 7.15),
			Vector2(4.82, 6.08),
		]),
	]


static func get_rail_lines() -> Array:
	return [
		PackedVector2Array([
			Vector2(3.45, 7.55),
			Vector2(4.05, 6.85),
			Vector2(5.05, 5.75),
			Vector2(6.25, 6.95),
			Vector2(6.95, 7.62),
		]),
		PackedVector2Array([
			Vector2(2.75, 4.02),
			Vector2(3.38, 4.45),
			Vector2(4.15, 5.05),
			Vector2(5.05, 5.75),
			Vector2(6.05, 6.22),
		]),
		PackedVector2Array([
			Vector2(6.95, 7.75),
			Vector2(6.90, 8.28),
			Vector2(7.25, 8.68),
			Vector2(7.78, 8.68),
			Vector2(8.05, 8.32),
		]),
	]


static func get_underground_links() -> Array:
	return [
		{"from": "Z1", "to": "Z2", "label": "South Brick Tunnel"},
		{"from": "Z2", "to": "Z6", "label": "Quarry Rail Tunnel"},
		{"from": "Z2", "to": "Z5", "label": "Bunker Service Tunnel"},
		{"from": "Z2", "to": "Z3", "label": "Flooded Culvert"},
		{"from": "Z2", "to": "Z4", "label": "Catacomb Passage"},
		{"from": "Z2", "to": "Z7", "label": "Sewer Main Line"},
		{"from": "Z8", "to": "Z9", "label": "Secret Root Passage"},
	]


static func is_clear_for_tree(pos_xz: Vector2) -> bool:
	for z_var in get_zones():
		var z: Dictionary = z_var
		var zg: Vector2 = z["grid"]
		var zxz: Vector2 = grid_to_xz(zg.x, zg.y)
		if pos_xz.distance_to(zxz) < float(z["clear_r"]):
			return false
	for lm_var in get_landmarks():
		var lm: Dictionary = lm_var
		var lg: Vector2 = lm["grid"]
		var lxz: Vector2 = grid_to_xz(lg.x, lg.y)
		if pos_xz.distance_to(lxz) < float(lm["clear_r"]):
			return false
	var rpts: PackedVector2Array = get_river_grid_points()
	for i in range(rpts.size() - 1):
		var a: Vector2 = rpts[i] * CELL_SIZE
		var b: Vector2 = rpts[i + 1] * CELL_SIZE
		if dist_to_segment(pos_xz, a, b) < 28.0:
			return false
	for road_var in get_dirt_roads():
		var road: PackedVector2Array = road_var
		for i in range(road.size() - 1):
			var ra: Vector2 = road[i] * CELL_SIZE
			var rb: Vector2 = road[i + 1] * CELL_SIZE
			if dist_to_segment(pos_xz, ra, rb) < 12.0:
				return false
	return true


static func dist_to_segment(p: Vector2, a: Vector2, b: Vector2) -> float:
	var ab: Vector2 = b - a
	var lsq: float = ab.length_squared()
	if lsq < 0.001:
		return p.distance_to(a)
	var t: float = clampf((p - a).dot(ab) / lsq, 0.0, 1.0)
	return p.distance_to(a + ab * t)


static func find_nearest_zone(pos_xz: Vector2, max_radius: float = 120.0) -> Dictionary:
	var best: Dictionary = {}
	var best_d: float = max_radius
	for z_var in get_zones():
		var z: Dictionary = z_var
		var zg: Vector2 = z["grid"]
		var zxz: Vector2 = grid_to_xz(zg.x, zg.y)
		var d: float = pos_xz.distance_to(zxz)
		if d < best_d:
			best_d = d
			best = z
	return best
