extends RefCounted

# Single source of truth for the 2km x 2km "THE ENDLESS TUNNELS" Tactical Map Blueprint.
# Synced with docs/blueprint_layout.json.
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
			"grid": Vector2(3.85, 9.08),
			"portal_grid": Vector2(4.08, 9.02),
			"portal_yaw": -72.0,
			"surface_y": 8.5,
			"clear_r": 42.0,
			"color": Color(0.95, 0.72, 0.25),
			"has_portal": true,
			"ug_off": Vector3(-8.0, 0.0, 66.0),
			"desc": "South rocky pit beside crashed rescue helicopter. Arched brick tunnel plunges north into Central Subway Hub.",
		},
		{
			"id": "Z2",
			"num": 2,
			"short": "Subway Hub",
			"name": "Z2: Central Mega Subway Hub",
			"grid": Vector2(5.02, 5.55),
			"portal_grid": Vector2(5.02, 5.55),
			"portal_yaw": 38.0,
			"surface_y": 14.2,
			"clear_r": 68.0,
			"color": Color(0.98, 0.85, 0.32),
			"has_portal": true,
			"ug_off": Vector3(0.0, 0.0, 0.0),
			"desc": "Giant X-shaped cutaway subway hub linking South Start, Flooded Cavern, Catacombs, Mining Quarry, Bunker & Chemical Vault.",
		},
		{
			"id": "Z3",
			"num": 3,
			"short": "Flooded Cavern",
			"name": "Z3: Flooded Cavern & Sunken River",
			"grid": Vector2(1.22, 7.22),
			"portal_grid": Vector2(1.66, 7.04),
			"portal_yaw": 72.0,
			"surface_y": 3.0,
			"clear_r": 54.0,
			"color": Color(0.26, 0.78, 0.92),
			"has_portal": true,
			"ug_off": Vector3(-58.0, 0.0, 22.0),
			"desc": "U-shaped sunken turquoise cavern above the SW Swamp Marsh with a damp railway tunnel toward South Bridge & Z2.",
		},
		{
			"id": "Z4",
			"num": 4,
			"short": "Catacombs",
			"name": "Z4: Ancient Catacombs & Temple Ruins",
			"grid": Vector2(1.22, 4.92),
			"portal_grid": Vector2(1.56, 5.15),
			"portal_yaw": 60.0,
			"surface_y": 18.0,
			"clear_r": 56.0,
			"color": Color(0.82, 0.70, 0.48),
			"has_portal": true,
			"ug_off": Vector3(-58.0, 0.0, -26.0),
			"desc": "Stepped ancient sandstone temple ruins hiding spider-infested catacombs beneath.",
		},
		{
			"id": "Z5",
			"num": 5,
			"short": "Military Bunker",
			"name": "Z5: Military Bunker & Bio-Lab",
			"grid": Vector2(8.68, 5.45),
			"portal_grid": Vector2(8.14, 5.20),
			"portal_yaw": -108.0,
			"surface_y": 20.0,
			"clear_r": 62.0,
			"color": Color(0.58, 0.72, 0.80),
			"has_portal": true,
			"ug_off": Vector3(58.0, 0.0, -24.0),
			"desc": "Multi-room reinforced bunker compound housing Bio-Lab pods, blast door & Fuse #2.",
		},
		{
			"id": "Z6",
			"num": 6,
			"short": "Mining Shaft",
			"name": "Z6: Deep Mining Shaft & Drill Quarry",
			"grid": Vector2(7.48, 7.98),
			"portal_grid": Vector2(6.76, 7.36),
			"portal_yaw": -52.0,
			"surface_y": 2.5,
			"clear_r": 68.0,
			"color": Color(0.86, 0.56, 0.28),
			"has_portal": true,
			"ug_off": Vector3(58.0, 0.0, 24.0),
			"desc": "Deep -14m excavated open-pit quarry with headframe tower, boring drill, rail loop & Fuse #1.",
		},
		{
			"id": "Z7",
			"num": 7,
			"short": "Chemical Vault",
			"name": "Z7: Toxic Sewer & Chemical Vault",
			"grid": Vector2(8.05, 3.38),
			"portal_grid": Vector2(7.62, 3.72),
			"portal_yaw": -135.0,
			"surface_y": 13.0,
			"clear_r": 54.0,
			"color": Color(0.42, 0.92, 0.30),
			"has_portal": true,
			"ug_off": Vector3(18.0, 0.0, -62.0),
			"desc": "Recessed concrete chemical vault with glowing green storage tanks and sewer corridor to Z2.",
		},
		{
			"id": "Z8",
			"num": 8,
			"short": "Crystal Cave",
			"name": "Z8: Underground Crystal Cave",
			"grid": Vector2(2.28, 2.28),
			"portal_grid": Vector2(2.72, 2.55),
			"portal_yaw": 115.0,
			"surface_y": 18.0,
			"clear_r": 48.0,
			"color": Color(0.48, 0.88, 1.0),
			"has_portal": true,
			"ug_off": Vector3(-62.0, 0.0, -86.0),
			"desc": "Glowing cyan & magenta crystal cavern east of the waterfall, connected by root tunnel to Zone 9.",
		},
		{
			"id": "Z9",
			"num": 9,
			"short": "Root Maze",
			"name": "Z9: Secret Root Maze",
			"grid": Vector2(3.72, 3.08),
			"portal_grid": Vector2(4.26, 3.92),
			"portal_yaw": 152.0,
			"surface_y": 14.0,
			"clear_r": 56.0,
			"color": Color(0.72, 0.50, 0.32),
			"has_portal": true,
			"ug_off": Vector3(-14.0, 0.0, -86.0),
			"desc": "Giant ancient tree root labyrinth hiding Fuse #3. Drop chalk arrows so you can find your way out!",
		},
		{
			"id": "Z10",
			"num": 10,
			"short": "Rescue Hill",
			"name": "Z10: Grand Exit Archway & Rescue Hill",
			"grid": Vector2(6.25, 1.88),
			"portal_grid": Vector2(5.88, 2.48),
			"portal_yaw": 150.0,
			"surface_y": 42.0,
			"clear_r": 58.0,
			"color": Color(0.32, 0.96, 0.58),
			"has_portal": false,
			"ug_off": Vector3.ZERO,
			"desc": "High rocky extraction mesa with stone stair archway, fenced Helipad, Barracks, Radio Tower & Extraction Radio.",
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
		return grid_to_xz(3.85, 9.08)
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
		{"id": "waterfall", "name": "Waterfall", "grid": Vector2(1.30, 3.05), "surface_y": 11.5, "clear_r": 32.0, "kind": "water"},
		{"id": "swamp", "name": "Swamp Marsh", "grid": Vector2(1.35, 8.88), "surface_y": 1.6, "clear_r": 76.0, "kind": "swamp"},
		{"id": "logging_village", "name": "Abandoned Logging Village", "grid": Vector2(2.56, 6.26), "surface_y": 12.5, "clear_r": 56.0, "kind": "village"},
		{"id": "crashed_heli", "name": "Crashed Rescue Helicopter", "grid": Vector2(3.48, 7.98), "surface_y": 11.8, "clear_r": 30.0, "kind": "wreck"},
		{"id": "ruined_rail_bridge", "name": "Ruined Rail Bridge", "grid": Vector2(3.16, 4.65), "surface_y": 12.0, "clear_r": 22.0, "kind": "bridge"},
		{"id": "south_rail_bridge", "name": "South Rail Bridge", "grid": Vector2(4.12, 6.72), "surface_y": 11.2, "clear_r": 22.0, "kind": "bridge"},
		{"id": "ranger_outpost", "name": "Ranger Outpost", "grid": Vector2(5.16, 3.35), "surface_y": 16.0, "clear_r": 42.0, "kind": "outpost"},
		{"id": "ranger_pond", "name": "Outpost Pond", "grid": Vector2(5.56, 3.88), "surface_y": 13.6, "clear_r": 28.0, "kind": "pond"},
		{"id": "watchtower", "name": "Watchtower", "grid": Vector2(6.48, 4.28), "surface_y": 26.5, "clear_r": 26.0, "kind": "tower"},
	]


static func get_campfires() -> Array:
	return [
		{"id": "camp_start", "name": "Crash Site Campfire", "grid": Vector2(3.62, 8.68)},
		{"id": "camp_village", "name": "Logging Village Campfire", "grid": Vector2(2.45, 5.95)},
		{"id": "camp_outpost", "name": "Ranger Outpost Campfire", "grid": Vector2(5.22, 3.66)},
		{"id": "camp_rescue", "name": "Rescue Hill Signal Fire", "grid": Vector2(5.68, 2.75)},
	]


static func get_fuse_markers() -> Array:
	return [
		{"id": "fuse_z6", "label": "Fuse #1 (Z6 Quarry Tunnel)", "zone_id": "Z6", "grid": Vector2(7.35, 7.82)},
		{"id": "fuse_z5", "label": "Fuse #2 (Z5 Military Bio-Lab)", "zone_id": "Z5", "grid": Vector2(8.75, 5.45)},
		{"id": "fuse_z9", "label": "Fuse #3 (Z9 Secret Root Maze)", "zone_id": "Z9", "grid": Vector2(3.72, 3.08)},
	]


static func get_upper_stream_points() -> PackedVector2Array:
	return PackedVector2Array([
		Vector2(0.55, 1.38),
		Vector2(0.95, 1.82),
		Vector2(1.22, 2.22),
	])


static func get_river_grid_points() -> PackedVector2Array:
	return PackedVector2Array([
		Vector2(1.30, 3.05),
		Vector2(1.88, 3.68),
		Vector2(2.56, 4.18),
		Vector2(3.16, 4.65),
		Vector2(3.50, 5.28),
		Vector2(3.62, 6.05),
		Vector2(4.12, 6.72),
		Vector2(4.80, 7.45),
		Vector2(5.38, 8.20),
		Vector2(5.48, 9.08),
		Vector2(5.15, 10.00),
	])


static func get_dirt_roads() -> Array:
	return [
		PackedVector2Array([
			Vector2(3.65, 8.95),
			Vector2(3.35, 8.50),
			Vector2(3.22, 7.85),
			Vector2(2.80, 7.12),
			Vector2(2.48, 6.42),
			Vector2(2.15, 5.95),
			Vector2(1.75, 5.38),
		]),
		PackedVector2Array([
			Vector2(2.25, 6.50),
			Vector2(1.95, 6.82),
			Vector2(1.66, 7.04),
		]),
		PackedVector2Array([
			Vector2(2.48, 6.42),
			Vector2(2.62, 5.65),
			Vector2(2.88, 4.92),
		]),
		PackedVector2Array([
			Vector2(5.02, 5.05),
			Vector2(5.12, 4.28),
			Vector2(5.52, 4.28),
			Vector2(5.72, 3.45),
			Vector2(5.28, 3.12),
			Vector2(5.78, 2.58),
		]),
		PackedVector2Array([
			Vector2(5.55, 4.78),
			Vector2(6.08, 4.48),
			Vector2(6.48, 4.28),
			Vector2(7.05, 3.92),
			Vector2(7.62, 3.72),
		]),
		PackedVector2Array([
			Vector2(6.58, 4.35),
			Vector2(7.35, 4.82),
			Vector2(8.14, 5.20),
		]),
		PackedVector2Array([
			Vector2(7.45, 4.88),
			Vector2(7.88, 5.75),
			Vector2(7.15, 6.58),
			Vector2(6.22, 6.75),
		]),
	]


static func get_rail_lines() -> Array:
	return [
		PackedVector2Array([
			Vector2(3.25, 7.25),
			Vector2(4.12, 6.72),
			Vector2(5.02, 5.55),
			Vector2(5.95, 6.32),
			Vector2(6.76, 7.36),
		]),
		PackedVector2Array([
			Vector2(2.62, 4.98),
			Vector2(3.16, 4.65),
			Vector2(4.08, 4.98),
			Vector2(5.02, 5.55),
			Vector2(5.68, 5.08),
		]),
		PackedVector2Array([
			Vector2(6.76, 7.36),
			Vector2(6.75, 8.15),
			Vector2(7.22, 8.75),
			Vector2(7.92, 8.65),
			Vector2(8.25, 8.12),
		]),
	]


static func get_underground_links() -> Array:
	return [
		{
			"from": "Z1", "to": "Z2", "label": "South Brick Tunnel", "style": "brick",
			"waypoints": PackedVector2Array([Vector2(4.08, 9.02), Vector2(4.85, 8.20), Vector2(5.02, 7.05), Vector2(5.02, 5.55)]),
		},
		{
			"from": "Z3", "to": "Z2", "label": "Sunken Cavern Line", "style": "wet_brick",
			"waypoints": PackedVector2Array([Vector2(1.66, 7.04), Vector2(2.98, 7.22), Vector2(4.12, 6.72), Vector2(5.02, 5.55)]),
		},
		{
			"from": "Z6", "to": "Z2", "label": "Quarry Rail Tunnel", "style": "rock",
			"waypoints": PackedVector2Array([Vector2(6.76, 7.36), Vector2(5.92, 6.45), Vector2(5.02, 5.55)]),
		},
		{
			"from": "Z4", "to": "Z2", "label": "Ancient Catacomb Tunnel", "style": "sandstone",
			"waypoints": PackedVector2Array([Vector2(1.56, 5.15), Vector2(2.65, 5.05), Vector2(3.95, 5.35), Vector2(5.02, 5.55)]),
		},
		{
			"from": "Z5", "to": "Z2", "label": "Bunker Service Corridor", "style": "bunker",
			"waypoints": PackedVector2Array([Vector2(8.14, 5.20), Vector2(7.02, 4.65), Vector2(5.85, 4.88), Vector2(5.02, 5.55)]),
		},
		{
			"from": "Z7", "to": "Z2", "label": "Toxic Sewer Main", "style": "sewer",
			"waypoints": PackedVector2Array([Vector2(7.62, 3.72), Vector2(6.88, 4.45), Vector2(5.85, 4.88), Vector2(5.02, 5.55)]),
		},
		{
			"from": "Z8", "to": "Z9", "label": "Crystal Root Passage", "style": "root",
			"waypoints": PackedVector2Array([Vector2(2.72, 2.55), Vector2(3.22, 2.95), Vector2(3.72, 3.08)]),
		},
		{
			"from": "Z9", "to": "Z2", "label": "Hidden Root Conduit", "style": "root",
			"waypoints": PackedVector2Array([Vector2(4.26, 3.92), Vector2(4.62, 4.72), Vector2(5.02, 5.55)]),
		},
	]


static func is_clear_for_tree(pos_xz: Vector2) -> bool:
	for z_var in get_zones():
		var z: Dictionary = z_var
		var zg: Vector2 = z["grid"]
		var zxz: Vector2 = grid_to_xz(zg.x, zg.y)
		if pos_xz.distance_to(zxz) < float(z["clear_r"]):
			return false
		var pg: Vector2 = z.get("portal_grid", zg)
		if pos_xz.distance_to(grid_to_xz(pg.x, pg.y)) < 20.0:
			return false
	for lm_var in get_landmarks():
		var lm: Dictionary = lm_var
		var lg: Vector2 = lm["grid"]
		var lxz: Vector2 = grid_to_xz(lg.x, lg.y)
		if pos_xz.distance_to(lxz) < float(lm["clear_r"]):
			return false
	var rpts: PackedVector2Array = get_river_grid_points()
	for i in range(rpts.size() - 1):
		if dist_to_segment(pos_xz, rpts[i] * CELL_SIZE, rpts[i + 1] * CELL_SIZE) < 28.0:
			return false
	var upts: PackedVector2Array = get_upper_stream_points()
	for i in range(upts.size() - 1):
		if dist_to_segment(pos_xz, upts[i] * CELL_SIZE, upts[i + 1] * CELL_SIZE) < 18.0:
			return false
	for road_var in get_dirt_roads():
		var road: PackedVector2Array = road_var
		for i in range(road.size() - 1):
			if dist_to_segment(pos_xz, road[i] * CELL_SIZE, road[i + 1] * CELL_SIZE) < 12.0:
				return false
	for rail_var in get_rail_lines():
		var rail: PackedVector2Array = rail_var
		for i in range(rail.size() - 1):
			if dist_to_segment(pos_xz, rail[i] * CELL_SIZE, rail[i + 1] * CELL_SIZE) < 10.0:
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
