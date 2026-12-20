extends RefCounted

const WorldMapData := preload("res://scripts/world_map_data.gd")
const TrapScript := preload("res://scripts/trap_hazard.gd")
const CreatureScript := preload("res://scripts/creature_ai.gd")
const InteractScript := preload("res://scripts/tunnel_interactable.gd")

const CUSTOM_ENV := "res://assets_generated/custom/map_environment/"
const CUSTOM_PROPS := "res://assets_generated/custom/props_tools/"
const CUSTOM_TUNNELS := "res://assets_generated/custom/tunnels_maze/"
const PLACEHOLDERS := "res://assets_generated/placeholders/"


static func build_network(parent: Node3D) -> Dictionary:
	var spawns: Dictionary = {}
	var o: Vector3 = WorldMapData.UG_ORIGIN

	var mat_conc: StandardMaterial3D = _pbr("concrete_tunnel", 0.05, 0.78, 3.0)
	var mat_brick: StandardMaterial3D = _pbr("brick_tunnel", 0.0, 0.85, 3.0)
	var mat_rock: StandardMaterial3D = _pbr("cavern_rock", 0.0, 0.88, 3.0)
	var mat_root: StandardMaterial3D = _pbr("wood_plank", 0.0, 0.92, 2.0)
	mat_root.albedo_color = Color(0.45, 0.31, 0.19)
	var mat_sand: StandardMaterial3D = _pbr("sandstone_ruins", 0.0, 0.88, 2.5)
	var mat_subway: StandardMaterial3D = _pbr("subway_tiles", 0.05, 0.56, 2.5)
	var mat_sludge: StandardMaterial3D = _pbr("toxic_sludge", 0.04, 0.52, 2.5)
	var mat_bunker: StandardMaterial3D = _pbr("concrete_tunnel", 0.10, 0.75, 2.5)
	mat_bunker.albedo_color = Color(0.42, 0.47, 0.50)

	var mush_mat := ShaderMaterial.new()
	mush_mat.shader = load("res://shaders/glow_mushroom.gdshader")
	var water_mat := ShaderMaterial.new()
	water_mat.shader = load("res://shaders/water_flooded.gdshader")

	# Z2: Central Mega Subway Hub (34x34)
	_build_room(parent, o, Vector3(34.0, 7.2, 34.0), mat_subway, mat_brick, mat_conc, {
		"S": [Vector2(-2.0, 7.4)],
		"N": [Vector2(-6.0, 5.8), Vector2(6.0, 6.8)],
		"E": [Vector2(-8.0, 7.0), Vector2(8.0, 7.6)],
		"W": [Vector2(-8.0, 6.8), Vector2(8.0, 7.2)],
	})
	_spawn_rails_line(parent, o + Vector3(-16.0, 0.03, 0.0), o + Vector3(16.0, 0.03, 0.0))
	_spawn_rails_line(parent, o + Vector3(0.0, 0.03, -16.0), o + Vector3(0.0, 0.03, 16.0))
	for px: float in [-8.5, 8.5]:
		for pz: float in [-8.5, 8.5]:
			_box(parent, o + Vector3(px, 3.6, pz), Vector3(1.6, 7.2, 1.6), mat_conc, true)
	_light(parent, o + Vector3(-6.0, 5.4, -6.0), Color(1.0, 0.72, 0.32), 26.0, 2.4)
	_light(parent, o + Vector3(6.0, 5.4, 6.0), Color(1.0, 0.72, 0.32), 26.0, 2.4)
	_spawn_glb(parent, PLACEHOLDERS + "subway_tile_arch.glb", o + Vector3(-2.0, 0.0, 14.5), 0.0)
	_spawn_glb(parent, CUSTOM_ENV + "mining_locomotive.glb", o + Vector3(-9.0, 0.0, 0.0), 90.0)
	_spawn_glb(parent, CUSTOM_PROPS + "ore_cart.glb", o + Vector3(-1.5, 0.0, 0.0), 90.0)
	_spawn_glb(parent, CUSTOM_PROPS + "rail_handcar.glb", o + Vector3(0.0, 0.0, -9.5), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "subway_turnstile.glb", o + Vector3(-12.5, 0.0, -6.5), 90.0)
	_spawn_glb(parent, PLACEHOLDERS + "subway_bench.glb", o + Vector3(12.0, 0.0, 5.0), -90.0)
	_spawn_glb(parent, CUSTOM_ENV + "catwalk_stairs.glb", o + Vector3(13.0, 0.0, -12.0), 180.0)
	_spawn_glb(parent, CUSTOM_TUNNELS + "vent_duct.glb", o + Vector3(-13.5, 0.0, 12.0), 0.0)
	_spawn_glb(parent, CUSTOM_PROPS + "exhaust_fan.glb", o + Vector3(13.0, 1.2, 12.0), -90.0)
	_label(parent, o + Vector3(0.0, 5.2, -14.0), "Z2: CENTRAL MEGA SUBWAY HUB\nS: Z1 | E: Z5 / Z6 | W: Z3 / Z4 | N: Z7 Sewer & Z9 Root", Color(1.0, 0.86, 0.34))
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_EXIT, o + Vector3(-12.0, 0.0, -15.2), "Z2", "EXIT -> Z2 SURFACE")
	spawns["Z2"] = o + Vector3(-12.0, 0.9, -10.0)
	_spawn_interactable(parent, InteractScript.ItemKind.MEDKIT, o + Vector3(13.0, 0.0, -11.0), "", "Hub Medkit")

	# Z1: Collapsed Start Tunnel (Story Cavern Arrival Feel!)
	var z1: Vector3 = WorldMapData.get_zone_ug_pos("Z1")
	_build_room(parent, z1, Vector3(12.0, 5.2, 14.0), mat_rock, mat_brick, mat_rock, {"N": [Vector2(0.0, 7.4)]})
	_build_corridor(parent, z1 + Vector3(0.0, 0.0, -6.8), o + Vector3(-2.0, 0.0, 16.8), 6.2, 4.8, mat_brick, mat_conc, true, true)
	_spawn_glb(parent, CUSTOM_TUNNELS + "ribbed_tunnel_segment.glb", z1 + Vector3(0.0, 0.0, -16.0), 0.0, 0.72)
	_spawn_glb(parent, CUSTOM_PROPS + "airdrop_crate.glb", z1 + Vector3(-3.2, 0.0, 2.5), 25.0)
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_EXIT, z1 + Vector3(0.0, 0.0, 5.5), "Z1", "EXIT -> Z1 SURFACE")
	spawns["Z1"] = z1 + Vector3(0.0, 0.9, 0.5)
	_label(parent, z1 + Vector3(0.0, 3.8, -5.0), "NORTH -> Z2 MEGA SUBWAY HUB", Color(1.0, 0.80, 0.35))
	_spawn_mushrooms(parent, z1 + Vector3(-2.2, 0.0, -14.0), mush_mat)
	_spawn_trap(parent, TrapScript.TrapKind.BEAR_TRAP, z1 + Vector3(0.8, 0.0, -18.0))
	_spawn_creature(parent, CreatureScript.CreatureType.TUNNEL_RAT, z1 + Vector3(-1.0, 0.0, -26.0))
	_light(parent, z1 + Vector3(0.0, 3.8, 0.0), Color(1.0, 0.65, 0.25), 16.0, 2.2)

	# Z6: Deep Mining Shaft & Fuse #1
	var z6: Vector3 = WorldMapData.get_zone_ug_pos("Z6")
	_build_room(parent, z6, Vector3(18.0, 6.2, 18.0), mat_rock, mat_rock, mat_rock, {"W": [Vector2(-4.0, 7.6)]})
	_build_corridor(parent, o + Vector3(16.8, 0.0, 8.0), z6 + Vector3(-8.8, 0.0, -4.0), 6.4, 5.0, mat_rock, mat_conc, true, true)
	_spawn_glb(parent, CUSTOM_PROPS + "ore_cart.glb", z6 + Vector3(-3.0, 0.0, 4.5), 40.0)
	_spawn_glb(parent, CUSTOM_ENV + "caged_ladder.glb", z6 + Vector3(7.0, 0.0, -5.5), -90.0)
	_spawn_glb(parent, CUSTOM_PROPS + "padlock_keys.glb", z6 + Vector3(-2.0, 0.9, -4.5), 0.0)
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_EXIT, z6 + Vector3(7.5, 0.0, 5.0), "Z6", "EXIT -> Z6 QUARRY")
	spawns["Z6"] = z6 + Vector3(3.0, 0.9, 2.5)
	_label(parent, z6 + Vector3(0.0, 4.4, -7.0), "Z6: MINING SHAFT — FUSE #1", Color(1.0, 0.72, 0.28))
	_spawn_interactable(parent, InteractScript.ItemKind.FUSE_ITEM, z6 + Vector3(-2.0, 0.0, -5.5), "fuse_z6", "Fuse #1 (Mining Shaft)")
	_spawn_trap(parent, TrapScript.TrapKind.HANGING_ROCK, (o + Vector3(16.8, 0.0, 8.0)).lerp(z6 + Vector3(-8.8, 0.0, -4.0), 0.45))
	_spawn_trap(parent, TrapScript.TrapKind.TRIPWIRE, (o + Vector3(16.8, 0.0, 8.0)).lerp(z6 + Vector3(-8.8, 0.0, -4.0), 0.72))
	_spawn_creature(parent, CreatureScript.CreatureType.GIANT_SPIDER, z6 + Vector3(1.5, 0.0, -3.5))
	_light(parent, z6 + Vector3(0.0, 4.6, 0.0), Color(1.0, 0.68, 0.22), 18.0, 2.4)

	# Z5: Military Bunker & Bio-Lab & Fuse #2
	var z5: Vector3 = WorldMapData.get_zone_ug_pos("Z5")
	_build_room(parent, z5, Vector3(22.0, 6.0, 20.0), mat_bunker, mat_bunker, mat_bunker, {"W": [Vector2(4.0, 7.0)]})
	_build_corridor(parent, o + Vector3(16.8, 0.0, -8.0), z5 + Vector3(-10.8, 0.0, 4.0), 5.8, 4.6, mat_bunker, mat_bunker, false, true)
	for pz_off: float in [-5.5, 0.0, 5.5]:
		_spawn_glb(parent, PLACEHOLDERS + "bio_specimen_pod.glb", z5 + Vector3(6.5, 0.0, pz_off), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "server_rack.glb", z5 + Vector3(-2.0, 0.0, -7.8), 0.0)
	_spawn_glb(parent, CUSTOM_ENV + "industrial_steel_gate.glb", z5 + Vector3(-8.5, 0.0, 4.0), 90.0)
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_EXIT, z5 + Vector3(9.5, 0.0, -7.5), "Z5", "EXIT -> Z5 BUNKER")
	spawns["Z5"] = z5 + Vector3(4.5, 0.9, -5.5)
	_label(parent, z5 + Vector3(0.0, 4.4, -8.0), "Z5: BIO-LAB — FUSE #2", Color(0.45, 0.92, 1.0))
	var door: Node3D = _spawn_interactable(parent, InteractScript.ItemKind.BUNKER_DOOR, z5 + Vector3(3.0, 0.0, 0.0), "", "Blast Door")
	door.rotation_degrees = Vector3(0.0, 90.0, 0.0)
	var sw: Node3D = _spawn_interactable(parent, InteractScript.ItemKind.SWITCH_BOX, z5 + Vector3(-1.5, 0.0, 2.2), "", "Power Switch")
	if sw and door:
		sw.linked_door = door
	_spawn_interactable(parent, InteractScript.ItemKind.FUSE_ITEM, z5 + Vector3(2.5, 0.0, 6.0), "fuse_z5", "Fuse #2 (Bio-Lab)")
	_spawn_trap(parent, TrapScript.TrapKind.ELECTRIC_WIRES, z5 + Vector3(-3.0, 0.0, -2.5))
	_spawn_creature(parent, CreatureScript.CreatureType.SHADOW_CREATURE, z5 + Vector3(1.0, 0.0, -2.0))
	_light(parent, z5 + Vector3(2.0, 4.4, 0.0), Color(0.42, 0.88, 1.0), 20.0, 2.5)

	# Z3: Flooded Cavern & Sunken River
	var z3: Vector3 = WorldMapData.get_zone_ug_pos("Z3")
	_build_room(parent, z3, Vector3(22.0, 6.8, 18.0), mat_rock, mat_rock, mat_rock, {"E": [Vector2(-3.0, 7.2)]})
	_build_corridor(parent, o + Vector3(-16.8, 0.0, 8.0), z3 + Vector3(10.8, 0.0, -3.0), 6.0, 4.8, mat_brick, mat_rock, false, true)
	var pool := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(20.0, 16.0)
	pool.mesh = pm
	pool.position = z3 + Vector3(0.0, 0.14, 0.0)
	pool.material_override = water_mat
	parent.add_child(pool)
	_spawn_glb(parent, PLACEHOLDERS + "wooden_rowboat.glb", z3 + Vector3(-4.5, 0.20, -4.0), 42.0)
	_spawn_glb(parent, CUSTOM_ENV + "inflatable_raft.glb", z3 + Vector3(2.5, 0.2, 4.0), -25.0)
	_spawn_mushrooms(parent, z3 + Vector3(-8.5, 0.0, -6.5), mush_mat)
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_EXIT, z3 + Vector3(-9.5, 0.0, 0.0), "Z3", "EXIT -> Z3 CAVERN")
	spawns["Z3"] = z3 + Vector3(-4.5, 0.9, 0.0)
	_spawn_interactable(parent, InteractScript.ItemKind.BATTERY, z3 + Vector3(0.0, 0.0, 6.0), "", "Cavern Battery")
	_spawn_creature(parent, CreatureScript.CreatureType.CAVE_BAT, z3 + Vector3(1.0, 0.6, -2.0))
	_spawn_creature(parent, CreatureScript.CreatureType.JUNGLE_VIPER, z3 + Vector3(-4.0, 0.0, 5.0))
	_light(parent, z3 + Vector3(0.0, 4.2, 0.0), Color(0.28, 0.88, 1.0), 20.0, 2.3)

	# Z4: Ancient Catacombs
	var z4: Vector3 = WorldMapData.get_zone_ug_pos("Z4")
	_build_room(parent, z4, Vector3(22.0, 6.4, 20.0), mat_sand, mat_sand, mat_sand, {"E": [Vector2(4.0, 6.8)]})
	_build_corridor(parent, o + Vector3(-16.8, 0.0, -8.0), z4 + Vector3(10.8, 0.0, 4.0), 5.6, 4.8, mat_sand, mat_sand, false, true)
	for cx: float in [-5.5, 5.5]:
		for cz: float in [-5.0, 5.0]:
			_spawn_glb(parent, PLACEHOLDERS + "fluted_pillar.glb", z4 + Vector3(cx, 0.0, cz), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "stone_sarcophagus.glb", z4 + Vector3(-3.0, 0.0, 0.0), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "fire_brazier.glb", z4 + Vector3(0.0, 0.0, -6.5), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "stone_obelisk.glb", z4 + Vector3(-7.0, 0.0, 5.5), 0.0)
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_EXIT, z4 + Vector3(-9.5, 0.0, 0.0), "Z4", "EXIT -> Z4 TEMPLE RUINS")
	spawns["Z4"] = z4 + Vector3(-4.5, 0.9, 0.0)
	_spawn_interactable(parent, InteractScript.ItemKind.MEDKIT, z4 + Vector3(0.0, 0.0, -7.0), "", "Crypt Medkit")
	_spawn_trap(parent, TrapScript.TrapKind.SPIKED_PIT, z4 + Vector3(0.0, 0.0, 2.5))
	_spawn_creature(parent, CreatureScript.CreatureType.GIANT_SPIDER, z4 + Vector3(2.5, 0.0, -3.5))
	_light(parent, z4 + Vector3(0.0, 4.4, 0.0), Color(1.0, 0.76, 0.42), 18.0, 2.2)

	# Z7: Toxic Sewer & Chemical Vault
	var z7: Vector3 = WorldMapData.get_zone_ug_pos("Z7")
	_build_room(parent, z7, Vector3(18.0, 5.8, 18.0), mat_conc, mat_conc, mat_sludge, {"S": [Vector2(-3.0, 6.8)]})
	_build_corridor(parent, o + Vector3(6.0, 0.0, -16.8), z7 + Vector3(-3.0, 0.0, 8.8), 5.6, 4.6, mat_conc, mat_sludge, false, true)
	_spawn_glb(parent, PLACEHOLDERS + "toxic_sludge_pool.glb", z7 + Vector3(-0.5, 0.02, 2.0), 0.0, 0.75)
	_spawn_glb(parent, PLACEHOLDERS + "chemical_vat.glb", z7 + Vector3(-4.5, 0.0, -4.5), 0.0, 0.85)
	_spawn_glb(parent, PLACEHOLDERS + "chemical_vat.glb", z7 + Vector3(3.5, 0.0, -4.5), 180.0, 0.85)
	_spawn_glb(parent, CUSTOM_TUNNELS + "vent_duct.glb", z7 + Vector3(5.8, 0.0, 2.0), 90.0)
	_spawn_trap(parent, TrapScript.TrapKind.TOXIC_GAS, z7 + Vector3(0.0, 0.0, 1.5))
	_spawn_interactable(parent, InteractScript.ItemKind.BATTERY, z7 + Vector3(6.0, 0.0, 4.0), "", "Vault Battery")
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_EXIT, z7 + Vector3(0.0, 0.0, -7.8), "Z7", "EXIT -> Z7 CHEMICAL VAULT")
	spawns["Z7"] = z7 + Vector3(0.0, 0.9, -2.5)
	_light(parent, z7 + Vector3(0.0, 4.0, -3.5), Color(0.35, 1.0, 0.28), 19.0, 2.5)

	# Z8: Crystal Cave + Z9: Secret Root Maze + Hidden Root Conduit -> Z2
	var z8: Vector3 = WorldMapData.get_zone_ug_pos("Z8")
	var z9: Vector3 = WorldMapData.get_zone_ug_pos("Z9")
	_build_room(parent, z8, Vector3(20.0, 7.2, 20.0), mat_rock, mat_rock, mat_rock, {"E": [Vector2(0.0, 6.2)]})
	for ci in range(8):
		var a: float = (float(ci) / 8.0) * TAU
		var cp: String = PLACEHOLDERS + ("crystal_cluster_cyan.glb" if ci % 2 == 0 else "crystal_cluster_mag.glb")
		_spawn_glb(parent, cp, z8 + Vector3(cos(a) * 6.8, 0.0, sin(a) * 6.8), rad_to_deg(a), 0.92)
	var z8_pool := MeshInstance3D.new()
	var z8_pm := PlaneMesh.new()
	z8_pm.size = Vector2(12.0, 10.0)
	z8_pool.mesh = z8_pm
	z8_pool.position = z8 + Vector3(-1.5, 0.14, 0.0)
	z8_pool.material_override = water_mat
	parent.add_child(z8_pool)
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_EXIT, z8 + Vector3(-8.5, 0.0, 0.0), "Z8", "EXIT -> Z8 CRYSTAL CAVE")
	spawns["Z8"] = z8 + Vector3(-3.5, 0.9, 0.0)
	_light(parent, z8 + Vector3(0.0, 4.8, 0.0), Color(0.45, 0.85, 1.0), 22.0, 2.8)

	_build_corridor(parent, z8 + Vector3(9.8, 0.0, 0.0), z9 + Vector3(-13.8, 0.0, 0.0), 5.2, 4.6, mat_root, mat_rock, false, true)
	_spawn_glb(parent, PLACEHOLDERS + "root_arch.glb", z8.lerp(z9, 0.5), 90.0)
	_label(parent, z8.lerp(z9, 0.5) + Vector3(0.0, 3.3, 0.0), "SECRET ROOT PASSAGE", Color(0.75, 0.95, 1.0))

	_build_room(parent, z9, Vector3(28.0, 5.8, 28.0), mat_root, mat_rock, mat_root, {"W": [Vector2(0.0, 6.2)], "S": [Vector2(8.0, 5.8)]})
	_build_corridor(parent, z9 + Vector3(8.0, 0.0, 13.8), o + Vector3(-6.0, 0.0, -16.8), 5.2, 4.6, mat_root, mat_rock, false, true)
	_spawn_glb(parent, PLACEHOLDERS + "root_maze_wall.glb", z9 + Vector3(-5.0, 0.0, -4.0), 90.0, 1.2)
	_spawn_glb(parent, PLACEHOLDERS + "root_maze_wall.glb", z9 + Vector3(2.5, 0.0, 4.0), 90.0, 1.2)
	_spawn_glb(parent, PLACEHOLDERS + "root_maze_wall.glb", z9 + Vector3(6.0, 0.0, -5.5), 0.0, 1.2)
	_spawn_glb(parent, PLACEHOLDERS + "spore_pod.glb", z9 + Vector3(-2.0, 0.0, -8.0), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "spore_pod.glb", z9 + Vector3(8.0, 0.0, 4.0), 0.0)
	_spawn_trap(parent, TrapScript.TrapKind.FRAGILE_FLOOR, z9 + Vector3(0.0, 0.0, 0.0))
	_spawn_creature(parent, CreatureScript.CreatureType.SHADOW_CREATURE, z9 + Vector3(8.5, 0.0, -1.0))
	_spawn_interactable(parent, InteractScript.ItemKind.FUSE_ITEM, z9 + Vector3(9.5, 0.0, -9.5), "fuse_z9", "Fuse #3 (Secret Root Maze)")
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_EXIT, z9 + Vector3(-6.5, 0.0, 12.2), "Z9", "EXIT -> Z9 ROOT MAZE")
	spawns["Z9"] = z9 + Vector3(-6.5, 0.9, 7.5)
	_label(parent, z9 + Vector3(0.0, 4.2, -11.5), "Z9: SECRET ROOT MAZE — FUSE #3\n(Use CHALK Button to Mark Your Way!)", Color(1.0, 0.78, 0.42))
	_light(parent, z9 + Vector3(0.0, 4.2, 0.0), Color(0.95, 0.65, 0.30), 20.0, 2.2)

	return {"spawns": spawns}


static func _build_room(parent: Node3D, center: Vector3, sz: Vector3, mat_wall: Material, mat_ceil: Material, mat_floor: Material, openings: Dictionary = {}) -> void:
	_box(parent, center + Vector3(0.0, -0.25, 0.0), Vector3(sz.x + 1.0, 0.5, sz.z + 1.0), mat_floor, true)
	_box(parent, center + Vector3(0.0, sz.y + 0.25, 0.0), Vector3(sz.x + 1.0, 0.5, sz.z + 1.0), mat_ceil, true)
	_build_wall_x(parent, center + Vector3(0.0, sz.y * 0.5, -sz.z * 0.5), sz.x, sz.y, mat_wall, openings.get("N", []))
	_build_wall_x(parent, center + Vector3(0.0, sz.y * 0.5, sz.z * 0.5), sz.x, sz.y, mat_wall, openings.get("S", []))
	_build_wall_z(parent, center + Vector3(-sz.x * 0.5, sz.y * 0.5, 0.0), sz.z, sz.y, mat_wall, openings.get("W", []))
	_build_wall_z(parent, center + Vector3(sz.x * 0.5, sz.y * 0.5, 0.0), sz.z, sz.y, mat_wall, openings.get("E", []))


static func _build_wall_x(parent: Node3D, wall_center: Vector3, span: float, height: float, mat: Material, gaps: Array) -> void:
	for seg_var in _slice_intervals(-span * 0.5, span * 0.5, gaps):
		var seg: Vector2 = seg_var
		var w: float = seg.y - seg.x
		if w > 0.2:
			_box(parent, wall_center + Vector3((seg.x + seg.y) * 0.5, 0.0, 0.0), Vector3(w, height, 0.6), mat, true)


static func _build_wall_z(parent: Node3D, wall_center: Vector3, span: float, height: float, mat: Material, gaps: Array) -> void:
	for seg_var in _slice_intervals(-span * 0.5, span * 0.5, gaps):
		var seg: Vector2 = seg_var
		var d: float = seg.y - seg.x
		if d > 0.2:
			_box(parent, wall_center + Vector3(0.0, 0.0, (seg.x + seg.y) * 0.5), Vector3(0.6, height, d), mat, true)


static func _slice_intervals(lo: float, hi: float, gaps: Array) -> Array:
	var sorted_gaps: Array[Vector2] = []
	for g_var in gaps:
		var g: Vector2 = g_var
		sorted_gaps.append(Vector2(g.x - g.y * 0.5, g.x + g.y * 0.5))
	sorted_gaps.sort_custom(func(a: Vector2, b: Vector2) -> bool: return a.x < b.x)
	var out: Array = []
	var cursor: float = lo
	for gp: Vector2 in sorted_gaps:
		var gl: float = clampf(gp.x, lo, hi)
		var gr: float = clampf(gp.y, lo, hi)
		if gl > cursor + 0.15:
			out.append(Vector2(cursor, gl))
		cursor = maxf(cursor, gr)
	if hi > cursor + 0.15:
		out.append(Vector2(cursor, hi))
	return out


static func _build_corridor(parent: Node3D, a: Vector3, b: Vector3, width_m: float, height_m: float, mat_wall: Material, mat_floor: Material, with_rails: bool, with_lights: bool) -> void:
	var mid: Vector3 = (a + b) * 0.5
	var diff: Vector3 = b - a
	diff.y = 0.0
	var length_m: float = diff.length() + 1.8
	var yaw: float = atan2(diff.x, diff.z)
	var root := Node3D.new()
	root.position = mid
	root.rotation = Vector3(0.0, yaw, 0.0)
	parent.add_child(root)

	_box(root, Vector3(0.0, -0.27, 0.0), Vector3(width_m + 0.8, 0.5, length_m), mat_floor, true)
	_box(root, Vector3(0.0, height_m + 0.29, 0.0), Vector3(width_m + 0.8, 0.5, length_m), mat_wall, true)
	_box(root, Vector3(-width_m * 0.5, height_m * 0.5, 0.0), Vector3(0.55, height_m, length_m), mat_wall, true)
	_box(root, Vector3(width_m * 0.5, height_m * 0.5, 0.0), Vector3(0.55, height_m, length_m), mat_wall, true)

	if with_rails:
		_spawn_rails_line(root, Vector3(0.0, 0.03, -length_m * 0.45), Vector3(0.0, 0.03, length_m * 0.45))
	if with_lights:
		var steps: int = maxi(1, int(floor(length_m / 22.0)))
		for k in range(steps):
			var lz: float = -length_m * 0.35 + (float(k) / float(maxi(1, steps))) * (length_m * 0.7)
			_light(root, Vector3(-width_m * 0.3, height_m * 0.78, lz), Color(1.0, 0.68, 0.28), 15.0, 1.9)


static func _spawn_rails_line(parent: Node3D, a: Vector3, b: Vector3) -> void:
	var rail_path := "res://assets_generated/starter/rail_track_8m.glb"
	var has_glb: bool = ResourceLoader.exists(rail_path)
	var diff: Vector3 = b - a
	var length_m: float = diff.length()
	var yaw_deg: float = rad_to_deg(atan2(diff.x, diff.z))
	var steps: int = maxi(1, int(ceil(length_m / 8.0)))
	for i in range(steps):
		var p: Vector3 = a.lerp(b, (float(i) + 0.5) / float(steps))
		if has_glb:
			_spawn_glb(parent, rail_path, p, yaw_deg)


static func _spawn_mushrooms(parent: Node3D, pos: Vector3, mat: Material) -> void:
	for k in range(3):
		var cap := MeshInstance3D.new()
		var sm := SphereMesh.new()
		sm.radius = 0.18 + float(k) * 0.05
		sm.height = 0.15
		cap.mesh = sm
		cap.position = pos + Vector3(float(k - 1) * 0.32, 0.22, float(k % 2) * 0.24)
		cap.material_override = mat
		parent.add_child(cap)
	_light(parent, pos + Vector3(0.0, 0.85, 0.0), Color(0.28, 0.90, 1.0), 8.0, 1.6)


static func _box(parent: Node3D, pos: Vector3, sz: Vector3, mat: Material, with_col: bool, rot: Vector3 = Vector3.ZERO) -> Node3D:
	if with_col:
		var sb := StaticBody3D.new()
		sb.position = pos
		sb.rotation = rot
		var cs := CollisionShape3D.new()
		var bx := BoxShape3D.new()
		bx.size = sz
		cs.shape = bx
		sb.add_child(cs)
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = sz
		mi.mesh = bm
		mi.material_override = mat
		sb.add_child(mi)
		parent.add_child(sb)
		return sb
	var m := MeshInstance3D.new()
	m.position = pos
	m.rotation = rot
	var b := BoxMesh.new()
	b.size = sz
	m.mesh = b
	m.material_override = mat
	parent.add_child(m)
	return m


static func _light(parent: Node3D, pos: Vector3, col: Color, rng_m: float, energy: float) -> void:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = col
	l.omni_range = rng_m
	l.light_energy = energy
	l.shadow_enabled = false
	l.distance_fade_enabled = true
	l.distance_fade_begin = 55.0
	l.distance_fade_length = 24.0
	parent.add_child(l)


static func _label(parent: Node3D, pos: Vector3, txt: String, col: Color) -> void:
	var lbl := Label3D.new()
	lbl.text = txt
	lbl.position = pos
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.font_size = 42
	lbl.pixel_size = 0.032
	lbl.modulate = col
	lbl.outline_modulate = Color(0.0, 0.0, 0.0, 0.92)
	lbl.outline_size = 8
	lbl.visibility_range_end = 75.0
	parent.add_child(lbl)


static func _spawn_glb(parent: Node3D, path: String, pos: Vector3, yaw_deg: float, sc: float = 1.0) -> Node3D:
	if not ResourceLoader.exists(path):
		return null
	var ps: PackedScene = load(path) as PackedScene
	if not ps:
		return null
	var inst: Node3D = ps.instantiate() as Node3D
	if not inst:
		return null
	inst.position = pos
	inst.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	if sc != 1.0:
		inst.scale = Vector3.ONE * sc
	parent.add_child(inst)
	return inst


static func _spawn_trap(parent: Node3D, kind: int, pos: Vector3) -> void:
	var t := Node3D.new()
	t.set_script(TrapScript)
	t.trap_kind = kind
	t.position = pos
	parent.add_child(t)


static func _spawn_creature(parent: Node3D, kind: int, pos: Vector3) -> void:
	var c := Node3D.new()
	c.set_script(CreatureScript)
	c.kind = kind
	c.position = pos
	parent.add_child(c)


static func _spawn_interactable(parent: Node3D, kind: int, pos: Vector3, zone_id: String, label: String) -> Node3D:
	var item := StaticBody3D.new()
	item.set_script(InteractScript)
	item.kind = kind
	item.target_zone_id = zone_id
	item.item_id = zone_id
	item.label_text = label
	item.position = pos
	parent.add_child(item)
	return item


static func _pbr(stem: String, metallic: float, rough: float, uv_scale: float) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.metallic = metallic
	mat.roughness = rough
	mat.uv1_scale = Vector3(uv_scale, uv_scale, uv_scale)
	var base: String = "res://assets_generated/textures/" + stem
	if ResourceLoader.exists(base + "_albedo.png"):
		mat.albedo_texture = load(base + "_albedo.png")
	if ResourceLoader.exists(base + "_normal.png"):
		mat.normal_enabled = true
		mat.normal_texture = load(base + "_normal.png")
	if ResourceLoader.exists(base + "_roughness.png"):
		mat.roughness_texture = load(base + "_roughness.png")
	return mat
