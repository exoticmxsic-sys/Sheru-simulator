extends RefCounted

const WorldMapData := preload("res://scripts/world_map_data.gd")
const InteractScript := preload("res://scripts/tunnel_interactable.gd")
const TrapScript := preload("res://scripts/trap_hazard.gd")
const CreatureScript := preload("res://scripts/creature_ai.gd")

const CUSTOM_ENV := "res://assets_generated/custom/map_environment/"
const CUSTOM_PROPS := "res://assets_generated/custom/props_tools/"
const CUSTOM_TUNNELS := "res://assets_generated/custom/tunnels_maze/"
const PLACEHOLDERS := "res://assets_generated/placeholders/"


static func build_surface_blueprint(parent: Node3D, height_fn: Callable) -> Dictionary:
	var result: Dictionary = {"portals": {}, "beacon_nodes": [], "drill_node": null, "fan_nodes": []}
	var beacons: Array = result["beacon_nodes"]
	var fans: Array = result["fan_nodes"]

	var mat_conc: StandardMaterial3D = _pbr("concrete_tunnel", 0.05, 0.82, 2.5)
	var mat_brick: StandardMaterial3D = _pbr("brick_tunnel", 0.0, 0.86, 2.5)
	var mat_rock: StandardMaterial3D = _pbr("cavern_rock", 0.0, 0.90, 2.5)
	var mat_wood: StandardMaterial3D = _pbr("wood_plank", 0.0, 0.86, 2.0)
	var mat_rust: StandardMaterial3D = _pbr("rust_metal", 0.78, 0.56, 1.5)
	var mat_root: StandardMaterial3D = _pbr("wood_plank", 0.0, 0.92, 2.0)
	mat_root.albedo_color = Color(0.50, 0.36, 0.24)
	var mat_dark_steel: StandardMaterial3D = _solid(Color(0.18, 0.21, 0.24), 0.82, 0.44)
	var mat_sandstone: StandardMaterial3D = _pbr("sandstone_ruins", 0.0, 0.88, 2.2)
	var mat_subway: StandardMaterial3D = _pbr("subway_tiles", 0.05, 0.58, 2.2)
	var mat_sludge: StandardMaterial3D = _pbr("toxic_sludge", 0.04, 0.52, 2.4)
	var mat_bunker: StandardMaterial3D = _pbr("concrete_tunnel", 0.08, 0.78, 2.0)
	mat_bunker.albedo_color = Color(0.46, 0.50, 0.52)

	var mat_water := ShaderMaterial.new()
	mat_water.shader = load("res://shaders/water_flooded.gdshader")
	var mat_swamp := ShaderMaterial.new()
	mat_swamp.shader = load("res://shaders/water_flooded.gdshader")
	mat_swamp.set_shader_parameter("shallow_color", Color(0.12, 0.16, 0.10, 0.88))
	mat_swamp.set_shader_parameter("deep_color", Color(0.05, 0.07, 0.04, 0.95))

	# 1. Winding River Canyon & NW Upper Waterfall Stream (water sits recessed inside cut trench!)
	var river_group := Node3D.new()
	river_group.name = "WindingRiver"
	parent.add_child(river_group)
	_build_terrain_ribbon(river_group, WorldMapData.get_river_grid_points(), 22.0, 0.95, mat_water, height_fn, true)
	_build_terrain_ribbon(river_group, WorldMapData.get_upper_stream_points(), 11.0, 0.75, mat_water, height_fn, true)

	# 2. Surface Railway Tracks matching blueprint rail branches
	var rail_group := Node3D.new()
	rail_group.name = "SurfaceRails"
	parent.add_child(rail_group)
	for line_var in WorldMapData.get_rail_lines():
		var lpts: PackedVector2Array = line_var
		_build_rail_polyline(rail_group, lpts, height_fn)

	var portals: Dictionary = result["portals"]

	# === Z1: Detailed Starter Valley & Collapsed Start Tunnel ===
	var z1_data: Dictionary = WorldMapData.get_zone("Z1")
	var z1_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z1")
	var z1_pos := Vector3(z1_xz.x, float(height_fn.call(z1_xz.x, z1_xz.y)), z1_xz.y)
	var z1_pg: Vector2 = z1_data["portal_grid"]
	var z1_pxz: Vector2 = WorldMapData.grid_to_xz(z1_pg.x, z1_pg.y)
	var z1_ppos := Vector3(z1_pxz.x, float(height_fn.call(z1_pxz.x, z1_pxz.y)), z1_pxz.y)
	var z1_pyaw: float = float(z1_data["portal_yaw"])

	_spawn_or_box(parent, CUSTOM_TUNNELS + "tunnel_portal_overgrown.glb", z1_ppos, z1_pyaw, Vector3(9.0, 7.0, 6.0), mat_brick)
	_spawn_glb(parent, CUSTOM_ENV + "industrial_steel_gate.glb", z1_ppos + _rot_off(z1_pyaw, Vector3(0.0, 0.0, 3.2)), z1_pyaw, 0.92)
	_spawn_glb(parent, CUSTOM_PROPS + "padlock_keys.glb", z1_ppos + _rot_off(z1_pyaw, Vector3(0.6, 1.2, 3.4)), z1_pyaw)
	_spawn_portal_trigger(parent, z1_ppos + _rot_off(z1_pyaw, Vector3(0.0, 0.0, 2.2)), "Z1", "Z1: START TUNNEL\n(Enter Subway Network)")
	portals["Z1"] = z1_pos + Vector3(-3.0, 0.9, -4.5)

	# Starter Camp Town Cluster in Z1 South Pit (detailed boulders, cabins/sheds, crates, barrels, campfire trail)
	_spawn_glb(parent, CUSTOM_PROPS + "camping_tent_lantern.glb", z1_pos + Vector3(-7.5, 0.0, 4.5), 38.0)
	_spawn_glb(parent, PLACEHOLDERS + "tool_shed.glb", z1_pos + Vector3(-13.0, 0.0, -4.5), 25.0)
	_spawn_glb(parent, PLACEHOLDERS + "water_well.glb", z1_pos + Vector3(-10.5, 0.0, -11.0), 12.0)
	_spawn_glb(parent, CUSTOM_PROPS + "airdrop_crate.glb", z1_pos + Vector3(5.2, 0.0, 4.8), -18.0)
	_spawn_glb(parent, CUSTOM_PROPS + "parachute.glb", z1_pos + Vector3(9.2, 0.0, 8.8), 42.0)
	_spawn_glb(parent, CUSTOM_PROPS + "wooden_signpost.glb", z1_pos + Vector3(-2.5, 0.0, -8.5), 14.0)
	_spawn_glb(parent, CUSTOM_PROPS + "flare_gun_set.glb", z1_pos + Vector3(5.6, 1.48, 4.8), 25.0)
	_spawn_glb(parent, PLACEHOLDERS + "sandbag_wall.glb", z1_pos + Vector3(7.0, 0.0, -11.5), -15.0)
	_spawn_glb(parent, PLACEHOLDERS + "sandbag_wall.glb", z1_pos + Vector3(-11.0, 0.0, 10.5), 32.0)
	_spawn_glb(parent, CUSTOM_ENV + "cliff_rock_slab.glb", z1_pos + Vector3(-17.0, -0.5, 11.0), 28.0, 1.25)
	_spawn_glb(parent, CUSTOM_ENV + "cliff_rock_slab.glb", z1_pos + Vector3(14.5, -0.5, 11.5), -35.0, 1.15)
	_spawn_glb(parent, "res://assets_generated/starter/rusty_barrel.glb", z1_pos + Vector3(-4.2, 0.0, 6.2), 0.0)
	_spawn_glb(parent, "res://assets_generated/starter/wood_crate.glb", z1_pos + Vector3(-2.2, 0.0, 7.2), 20.0)
	_spawn_trap(parent, TrapScript.TrapKind.BEAR_TRAP, z1_pos + Vector3(6.5, 0.0, -2.5))
	_spawn_interactable(parent, InteractScript.ItemKind.BATTERY, z1_pos + Vector3(-11.5, 0.0, -4.5), "", "Starter Camp Battery")
	_spawn_beacon_light(parent, z1_pos + Vector3(-6.8, 2.5, 4.2), Color(1.0, 0.68, 0.24), 22.0, 2.4)

	# === Z2: Central Mega Subway Hub ===
	var z2_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z2")
	var z2_pos := Vector3(z2_xz.x, float(height_fn.call(z2_xz.x, z2_xz.y)), z2_xz.y)
	_add_pad(parent, z2_pos, Vector3(54.0, 14.0, 54.0), mat_conc)
	_spawn_glb(parent, PLACEHOLDERS + "subway_tile_arch.glb", z2_pos + Vector3(0.0, 0.0, 15.0), 0.0, 1.15)
	_spawn_glb(parent, PLACEHOLDERS + "subway_tile_arch.glb", z2_pos + Vector3(0.0, 0.0, -15.0), 180.0, 1.15)
	_spawn_or_box(parent, CUSTOM_TUNNELS + "ribbed_tunnel_segment.glb", z2_pos + Vector3(0.0, 0.0, 20.0), 0.0, Vector3(9.0, 6.0, 12.0), mat_subway)
	_spawn_glb(parent, CUSTOM_ENV + "mining_locomotive.glb", z2_pos + Vector3(-11.5, 0.0, 3.5), 90.0)
	_spawn_glb(parent, CUSTOM_PROPS + "ore_cart.glb", z2_pos + Vector3(-2.8, 0.0, 3.5), 90.0)
	_spawn_glb(parent, CUSTOM_PROPS + "rail_handcar.glb", z2_pos + Vector3(8.5, 0.0, 9.5), -35.0)
	_spawn_glb(parent, CUSTOM_ENV + "catwalk_stairs.glb", z2_pos + Vector3(13.0, 0.0, -10.0), 180.0)
	_spawn_glb(parent, CUSTOM_ENV + "caged_ladder.glb", z2_pos + Vector3(18.0, 0.0, -10.0), 90.0)
	_spawn_glb(parent, CUSTOM_TUNNELS + "vent_duct.glb", z2_pos + Vector3(-16.0, 0.0, -11.0), 22.0)
	var fan_z2: Node3D = _spawn_glb(parent, CUSTOM_PROPS + "exhaust_fan.glb", z2_pos + Vector3(-12.0, 0.8, -11.0), 0.0)
	if fan_z2:
		fans.append(fan_z2)
	_spawn_glb(parent, CUSTOM_ENV + "industrial_steel_gate.glb", z2_pos + Vector3(0.0, 0.0, 11.0), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "subway_turnstile.glb", z2_pos + Vector3(-6.0, 0.0, 16.5), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "subway_bench.glb", z2_pos + Vector3(6.5, 0.0, 15.5), 180.0)
	_spawn_glb(parent, CUSTOM_PROPS + "wooden_signpost.glb", z2_pos + Vector3(5.5, 0.0, 22.0), -25.0)
	_spawn_portal_trigger(parent, z2_pos + Vector3(0.0, 0.0, 23.0), "Z2", "Z2: MEGA SUBWAY HUB\n(Enter Central X-Station)")
	portals["Z2"] = z2_pos + Vector3(0.0, 0.9, 29.0)
	_spawn_beacon_light(parent, z2_pos + Vector3(0.0, 6.2, 0.0), Color(1.0, 0.80, 0.28), 30.0, 2.6)
	_spawn_interactable(parent, InteractScript.ItemKind.MEDKIT, z2_pos + Vector3(-11.0, 0.0, 14.0), "", "Hub Medkit")
	_spawn_interactable(parent, InteractScript.ItemKind.BATTERY, z2_pos + Vector3(11.0, 0.0, 14.0), "", "Hub Battery")

	# === Z3: Flooded Cavern & Sunken River ===
	var z3_data: Dictionary = WorldMapData.get_zone("Z3")
	var z3_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z3")
	var z3_pos := Vector3(z3_xz.x, float(height_fn.call(z3_xz.x, z3_xz.y)), z3_xz.y)
	var z3_pg: Vector2 = z3_data["portal_grid"]
	var z3_pxz: Vector2 = WorldMapData.grid_to_xz(z3_pg.x, z3_pg.y)
	var z3_ppos := Vector3(z3_pxz.x, float(height_fn.call(z3_pxz.x, z3_pxz.y)), z3_pxz.y)
	var z3_pyaw: float = float(z3_data["portal_yaw"])

	_add_pad(parent, z3_pos + Vector3(0.0, -0.5, 0.0), Vector3(38.0, 10.0, 36.0), mat_rock)
	_spawn_plane(parent, z3_pos + Vector3(0.0, 0.30, 0.0), Vector2(34.0, 30.0), mat_water)
	_spawn_glb(parent, PLACEHOLDERS + "wooden_dock.glb", z3_pos + Vector3(-6.0, 0.0, 10.5), 15.0)
	_spawn_glb(parent, PLACEHOLDERS + "wooden_rowboat.glb", z3_pos + Vector3(-1.5, 0.25, 11.0), 40.0)
	_spawn_glb(parent, CUSTOM_ENV + "inflatable_raft.glb", z3_pos + Vector3(5.0, 0.25, 5.0), 32.0)
	_spawn_glb(parent, CUSTOM_ENV + "cliff_rock_slab.glb", z3_pos + Vector3(-12.0, -0.4, -10.0), 12.0, 1.4)
	_spawn_glb(parent, CUSTOM_ENV + "cliff_rock_slab.glb", z3_pos + Vector3(0.0, -0.4, -14.0), -25.0, 1.35)
	_spawn_glb(parent, CUSTOM_TUNNELS + "tunnel_portal_overgrown.glb", z3_ppos, z3_pyaw)
	_spawn_portal_trigger(parent, z3_ppos + _rot_off(z3_pyaw, Vector3(0.0, 0.0, 2.5)), "Z3", "Z3: FLOODED CAVERN\n(Sunken River Mouth)")
	portals["Z3"] = z3_ppos + _rot_off(z3_pyaw, Vector3(0.0, 0.9, 6.5))
	_spawn_creature(parent, CreatureScript.CreatureType.JUNGLE_VIPER, z3_pos + Vector3(4.0, 0.1, 14.0))

	# === Z4: Ancient Catacombs & Sandstone Temple Ruins ===
	var z4_data: Dictionary = WorldMapData.get_zone("Z4")
	var z4_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z4")
	var z4_pos := Vector3(z4_xz.x, float(height_fn.call(z4_xz.x, z4_xz.y)), z4_xz.y)
	var z4_pg: Vector2 = z4_data["portal_grid"]
	var z4_pxz: Vector2 = WorldMapData.grid_to_xz(z4_pg.x, z4_pg.y)
	var z4_ppos := Vector3(z4_pxz.x, float(height_fn.call(z4_pxz.x, z4_pxz.y)), z4_pxz.y)
	var z4_pyaw: float = float(z4_data["portal_yaw"])

	_add_pad(parent, z4_pos, Vector3(48.0, 12.0, 44.0), mat_sandstone)
	_spawn_or_box(parent, CUSTOM_ENV + "stone_arch_gate.glb", z4_ppos, z4_pyaw, Vector3(4.0, 7.0, 10.0), mat_sandstone)
	for cx_i in range(-2, 3):
		for cz_i in range(-2, 3):
			if absi(cx_i) == 1 and absi(cz_i) == 1:
				continue
			if (cx_i + cz_i) % 2 == 0:
				_spawn_glb(parent, PLACEHOLDERS + "fluted_pillar.glb", z4_pos + Vector3(float(cx_i) * 7.2, 0.0, float(cz_i) * 6.2), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "stone_sarcophagus.glb", z4_pos + Vector3(-4.0, 0.0, 0.0), 15.0)
	_spawn_glb(parent, PLACEHOLDERS + "stone_obelisk.glb", z4_pos + Vector3(-12.0, 0.0, -8.0), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "fire_brazier.glb", z4_pos + Vector3(9.0, 0.0, -5.0), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "fire_brazier.glb", z4_pos + Vector3(9.0, 0.0, 5.0), 0.0)
	_spawn_portal_trigger(parent, z4_ppos + _rot_off(z4_pyaw, Vector3(0.0, 0.0, 2.5)), "Z4", "Z4: ANCIENT CATACOMBS\n(Temple Crypt Descent)")
	portals["Z4"] = z4_ppos + _rot_off(z4_pyaw, Vector3(0.0, 0.9, 6.5))
	_spawn_creature(parent, CreatureScript.CreatureType.SHADOW_CREATURE, z4_pos + Vector3(-4.0, 0.0, 8.0))

	# === Z5: Military Bunker & Bio-Lab ===
	var z5_data: Dictionary = WorldMapData.get_zone("Z5")
	var z5_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z5")
	var z5_pos := Vector3(z5_xz.x, float(height_fn.call(z5_xz.x, z5_xz.y)), z5_xz.y)
	var z5_pg: Vector2 = z5_data["portal_grid"]
	var z5_pxz: Vector2 = WorldMapData.grid_to_xz(z5_pg.x, z5_pg.y)
	var z5_ppos := Vector3(z5_pxz.x, float(height_fn.call(z5_pxz.x, z5_pxz.y)), z5_pxz.y)
	var z5_pyaw: float = float(z5_data["portal_yaw"])

	_add_pad(parent, z5_pos, Vector3(50.0, 12.0, 46.0), mat_bunker)
	_add_box(parent, z5_pos + Vector3(0.0, 2.8, -14.0), Vector3(36.0, 5.6, 1.8), mat_bunker, true)
	_add_box(parent, z5_pos + Vector3(17.0, 2.8, 0.0), Vector3(1.8, 5.6, 28.0), mat_bunker, true)
	_add_box(parent, z5_pos + Vector3(0.0, 2.8, 14.0), Vector3(36.0, 5.6, 1.8), mat_bunker, true)
	_spawn_glb(parent, PLACEHOLDERS + "z10_barracks_shed.glb", z5_pos + Vector3(-6.0, 0.0, -9.0), 0.0)
	_spawn_glb(parent, CUSTOM_ENV + "industrial_steel_gate.glb", z5_ppos, z5_pyaw, 1.15)
	_spawn_glb(parent, CUSTOM_PROPS + "padlock_keys.glb", z5_ppos + Vector3(0.5, 1.25, 1.5), z5_pyaw)
	for pz_off: float in [-8.0, -2.5, 3.0, 8.5]:
		_spawn_glb(parent, PLACEHOLDERS + "bio_specimen_pod.glb", z5_pos + Vector3(10.5, 0.0, pz_off), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "server_rack.glb", z5_pos + Vector3(3.0, 0.0, -9.0), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "server_rack.glb", z5_pos + Vector3(4.5, 0.0, -9.0), 0.0)
	_spawn_glb(parent, CUSTOM_ENV + "rescue_jeep.glb", z5_pos + Vector3(-24.0, 0.0, 10.0), 22.0)
	_spawn_glb(parent, CUSTOM_ENV + "catwalk_stairs.glb", z5_pos + Vector3(-6.0, 0.0, 10.0), 90.0)
	_spawn_glb(parent, CUSTOM_TUNNELS + "vent_duct.glb", z5_pos + Vector3(0.0, 0.0, -18.0), 0.0)
	_spawn_portal_trigger(parent, z5_ppos + _rot_off(z5_pyaw, Vector3(0.0, 0.0, 2.5)), "Z5", "Z5: MILITARY BUNKER\n(Bio-Lab & Fuse #2 Inside)")
	portals["Z5"] = z5_ppos + _rot_off(z5_pyaw, Vector3(0.0, 0.9, 6.5))
	_spawn_trap(parent, TrapScript.TrapKind.ELECTRIC_WIRES, z5_pos + Vector3(-9.0, 0.0, 0.0))

	# === Z6: Deep Mining Shaft & Drill Quarry ===
	var z6_data: Dictionary = WorldMapData.get_zone("Z6")
	var z6_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z6")
	var z6_pos := Vector3(z6_xz.x, float(height_fn.call(z6_xz.x, z6_xz.y)), z6_xz.y)
	var z6_pg: Vector2 = z6_data["portal_grid"]
	var z6_pxz: Vector2 = WorldMapData.grid_to_xz(z6_pg.x, z6_pg.y)
	var z6_ppos := Vector3(z6_pxz.x, float(height_fn.call(z6_pxz.x, z6_pxz.y)), z6_pxz.y)
	var z6_pyaw: float = float(z6_data["portal_yaw"])

	_spawn_glb(parent, PLACEHOLDERS + "quarry_headframe.glb", z6_pos + Vector3(0.0, 0.0, -4.0), 15.0)
	var tbm_node: Node3D = _spawn_glb(parent, PLACEHOLDERS + "tunnel_drill_tbm.glb", z6_pos + Vector3(14.0, 0.0, 8.0), -135.0, 1.15)
	if tbm_node:
		result["drill_node"] = tbm_node
	_spawn_glb(parent, CUSTOM_ENV + "tunnel_excavator.glb", z6_pos + Vector3(-11.0, 0.0, -8.5), -35.0, 1.35)
	_spawn_glb(parent, CUSTOM_ENV + "mining_locomotive.glb", z6_pos + Vector3(-12.0, 0.0, 9.0), 25.0)
	_spawn_glb(parent, CUSTOM_PROPS + "ore_cart.glb", z6_pos + Vector3(-5.0, 0.0, 12.0), 25.0)
	_spawn_glb(parent, CUSTOM_PROPS + "rail_handcar.glb", z6_pos + Vector3(2.0, 0.0, 14.5), -10.0)
	_spawn_glb(parent, CUSTOM_ENV + "catwalk_stairs.glb", z6_pos + Vector3(10.0, 0.0, -10.0), 0.0)
	_spawn_glb(parent, CUSTOM_ENV + "caged_ladder.glb", z6_pos + Vector3(14.5, 0.0, -10.0), 0.0)
	_spawn_glb(parent, CUSTOM_TUNNELS + "tunnel_portal_overgrown.glb", z6_ppos, z6_pyaw)
	_spawn_glb(parent, CUSTOM_ENV + "industrial_steel_gate.glb", z6_ppos + _rot_off(z6_pyaw, Vector3(0.0, 0.0, 3.0)), z6_pyaw)
	_spawn_glb(parent, CUSTOM_ENV + "cliff_rock_slab.glb", z6_pos + Vector3(21.0, -0.5, -16.0), 42.0, 1.55)
	_spawn_glb(parent, CUSTOM_ENV + "cliff_rock_slab.glb", z6_pos + Vector3(-22.0, -0.5, 16.0), -60.0, 1.45)
	_spawn_portal_trigger(parent, z6_ppos + _rot_off(z6_pyaw, Vector3(0.0, 0.0, 2.5)), "Z6", "Z6: MINING SHAFT\n(Quarry Tunnel & Fuse #1)")
	portals["Z6"] = z6_ppos + _rot_off(z6_pyaw, Vector3(0.0, 0.9, 6.5))
	_spawn_glb(parent, "res://assets_generated/starter/rusty_barrel.glb", z6_pos + Vector3(-7.0, 0.0, 5.0), 0.0)
	_spawn_glb(parent, "res://assets_generated/starter/wood_crate.glb", z6_pos + Vector3(-5.0, 0.0, 7.0), 15.0)
	_spawn_beacon_light(parent, z6_pos + Vector3(0.0, 8.5, 0.0), Color(1.0, 0.65, 0.22), 28.0, 2.4)

	# === Z7: Toxic Sewer & Chemical Vault ===
	var z7_data: Dictionary = WorldMapData.get_zone("Z7")
	var z7_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z7")
	var z7_pos := Vector3(z7_xz.x, float(height_fn.call(z7_xz.x, z7_xz.y)), z7_xz.y)
	var z7_pg: Vector2 = z7_data["portal_grid"]
	var z7_pxz: Vector2 = WorldMapData.grid_to_xz(z7_pg.x, z7_pg.y)
	var z7_ppos := Vector3(z7_pxz.x, float(height_fn.call(z7_pxz.x, z7_pxz.y)), z7_pxz.y)
	var z7_pyaw: float = float(z7_data["portal_yaw"])

	_add_pad(parent, z7_pos, Vector3(44.0, 12.0, 40.0), mat_sludge)
	_spawn_glb(parent, PLACEHOLDERS + "toxic_sludge_pool.glb", z7_pos + Vector3(2.0, 0.02, 2.0), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "chemical_vat.glb", z7_pos + Vector3(9.5, 0.0, -7.5), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "chemical_vat.glb", z7_pos + Vector3(-4.5, 0.0, -7.5), 180.0)
	_spawn_glb(parent, PLACEHOLDERS + "chemical_vat.glb", z7_pos + Vector3(9.5, 0.0, 8.5), 90.0)
	_spawn_glb(parent, CUSTOM_TUNNELS + "vent_duct.glb", z7_pos + Vector3(-11.0, 0.0, 6.0), 90.0)
	var fan_z7: Node3D = _spawn_glb(parent, CUSTOM_PROPS + "exhaust_fan.glb", z7_pos + Vector3(-7.0, 0.8, 6.0), 90.0)
	if fan_z7:
		fans.append(fan_z7)
	_spawn_glb(parent, CUSTOM_ENV + "industrial_steel_gate.glb", z7_ppos, z7_pyaw)
	_spawn_beacon_light(parent, z7_pos + Vector3(2.0, 6.2, -2.0), Color(0.32, 1.0, 0.25), 24.0, 2.5)
	_spawn_trap(parent, TrapScript.TrapKind.TOXIC_GAS, z7_pos + Vector3(-4.0, 0.0, 4.0))
	_spawn_portal_trigger(parent, z7_ppos + _rot_off(z7_pyaw, Vector3(0.0, 0.0, 2.5)), "Z7", "Z7: TOXIC CHEMICAL VAULT\n(Enter Sewer Line)")
	portals["Z7"] = z7_ppos + _rot_off(z7_pyaw, Vector3(0.0, 0.9, 6.5))

	# === Z8: Underground Crystal Cave ===
	var z8_data: Dictionary = WorldMapData.get_zone("Z8")
	var z8_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z8")
	var z8_pos := Vector3(z8_xz.x, float(height_fn.call(z8_xz.x, z8_xz.y)), z8_xz.y)
	var z8_pg: Vector2 = z8_data["portal_grid"]
	var z8_pxz: Vector2 = WorldMapData.grid_to_xz(z8_pg.x, z8_pg.y)
	var z8_ppos := Vector3(z8_pxz.x, float(height_fn.call(z8_pxz.x, z8_pxz.y)), z8_pxz.y)
	var z8_pyaw: float = float(z8_data["portal_yaw"])

	_add_pad(parent, z8_pos, Vector3(36.0, 12.0, 32.0), mat_rock)
	for ci in range(8):
		var ca: float = (float(ci) / 8.0) * TAU
		var cp: String = PLACEHOLDERS + ("crystal_cluster_cyan.glb" if ci % 2 == 0 else "crystal_cluster_mag.glb")
		_spawn_glb(parent, cp, z8_pos + Vector3(cos(ca) * 9.5, 0.0, sin(ca) * 8.5), rad_to_deg(ca), 1.1 + float(ci % 3) * 0.25)
	_spawn_glb(parent, CUSTOM_ENV + "cliff_rock_slab.glb", z8_pos + Vector3(-11.0, -0.5, -9.0), 25.0, 1.35)
	_spawn_beacon_light(parent, z8_pos + Vector3(0.0, 4.5, 0.0), Color(0.45, 0.88, 1.0), 26.0, 2.8)
	_spawn_portal_trigger(parent, z8_ppos, "Z8", "Z8: CRYSTAL CAVE\n(Secret Root Passage East)")
	portals["Z8"] = z8_ppos + _rot_off(z8_pyaw, Vector3(0.0, 0.9, 5.5))

	# === Z9: Secret Root Maze ===
	var z9_data: Dictionary = WorldMapData.get_zone("Z9")
	var z9_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z9")
	var z9_pos := Vector3(z9_xz.x, float(height_fn.call(z9_xz.x, z9_xz.y)), z9_xz.y)
	var z9_pg: Vector2 = z9_data["portal_grid"]
	var z9_pxz: Vector2 = WorldMapData.grid_to_xz(z9_pg.x, z9_pg.y)
	var z9_ppos := Vector3(z9_pxz.x, float(height_fn.call(z9_pxz.x, z9_pxz.y)), z9_pxz.y)
	var z9_pyaw: float = float(z9_data["portal_yaw"])

	for ri in range(12):
		if ri == 3 or ri == 9:
			continue
		var ra: float = (float(ri) / 12.0) * TAU
		_spawn_glb(parent, PLACEHOLDERS + "root_maze_wall.glb", z9_pos + Vector3(cos(ra) * 16.0, 0.0, sin(ra) * 16.0), rad_to_deg(-ra) + 90.0, 1.3)
	_spawn_glb(parent, PLACEHOLDERS + "root_arch.glb", z9_ppos, z9_pyaw, 1.35)
	for si in range(5):
		var sa: float = (float(si) / 5.0) * TAU
		_spawn_glb(parent, PLACEHOLDERS + "spore_pod.glb", z9_pos + Vector3(cos(sa) * 9.0, 0.0, sin(sa) * 9.0), 0.0)
	_spawn_portal_trigger(parent, z9_ppos, "Z9", "Z9: SECRET ROOT MAZE\n(Enter Labyrinth & Fuse #3)")
	portals["Z9"] = z9_ppos + _rot_off(z9_pyaw, Vector3(0.0, 0.9, 5.5))
	_spawn_creature(parent, CreatureScript.CreatureType.SHADOW_CREATURE, z9_pos + Vector3(-5.0, 0.0, 3.0))

	# === Z10: Grand Exit Archway & Rescue Hill Mesa ===
	var z10_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z10")
	var z10_pos := Vector3(z10_xz.x, float(height_fn.call(z10_xz.x, z10_xz.y)), z10_xz.y)
	_add_pad(parent, z10_pos, Vector3(54.0, 18.0, 54.0), mat_conc)
	_spawn_or_box(parent, CUSTOM_ENV + "helipad_pad.glb", z10_pos + Vector3(0.0, 0.08, 0.0), 0.0, Vector3(18.0, 0.5, 18.0), mat_conc)
	_spawn_or_box(parent, CUSTOM_ENV + "stone_arch_gate.glb", z10_pos + Vector3(-8.0, 0.0, 21.0), -25.0, Vector3(14.0, 9.0, 2.5), mat_sandstone)
	# Perimeter chainlink fence enclosing Rescue Hill extraction pad (open South archway entrance)
	for side_x: float in [-21.0, 21.0]:
		for fz_i in range(-4, 5):
			_spawn_glb(parent, PLACEHOLDERS + "chainlink_fence.glb", z10_pos + Vector3(side_x, 0.0, float(fz_i) * 4.2), 90.0)
	for fx_i in range(-4, 5):
		_spawn_glb(parent, PLACEHOLDERS + "chainlink_fence.glb", z10_pos + Vector3(float(fx_i) * 4.2, 0.0, -21.0), 0.0)
		if absi(fx_i) > 1:
			_spawn_glb(parent, PLACEHOLDERS + "chainlink_fence.glb", z10_pos + Vector3(float(fx_i) * 4.2, 0.0, 21.0), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "z10_barracks_shed.glb", z10_pos + Vector3(-13.5, 0.0, -11.5), 18.0)
	_spawn_glb(parent, CUSTOM_ENV + "radio_tower.glb", z10_pos + Vector3(16.0, 0.0, -12.0), 15.0)
	_spawn_glb(parent, CUSTOM_ENV + "rescue_jeep.glb", z10_pos + Vector3(-15.0, 0.0, 11.0), 42.0)
	_spawn_glb(parent, CUSTOM_ENV + "industrial_steel_gate.glb", z10_pos + Vector3(-8.0, 0.0, 16.5), -25.0, 1.1)
	_spawn_glb(parent, CUSTOM_PROPS + "airdrop_crate.glb", z10_pos + Vector3(-12.5, 0.0, -4.0), 12.0)
	_spawn_glb(parent, CUSTOM_PROPS + "flare_gun_set.glb", z10_pos + Vector3(-12.5, 1.48, -4.0), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "windsock_pole.glb", z10_pos + Vector3(14.5, 0.0, 10.5), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "floodlight_tower.glb", z10_pos + Vector3(-16.5, 0.0, -16.5), 45.0)
	_spawn_glb(parent, PLACEHOLDERS + "floodlight_tower.glb", z10_pos + Vector3(16.5, 0.0, 16.5), -135.0)
	_spawn_glb(parent, PLACEHOLDERS + "sandbag_wall.glb", z10_pos + Vector3(-5.0, 0.0, 13.5), 10.0)
	_spawn_glb(parent, PLACEHOLDERS + "sandbag_wall.glb", z10_pos + Vector3(6.5, 0.0, 13.5), -10.0)
	var beacon_orb: Node3D = _add_cyl(parent, z10_pos + Vector3(16.0, 22.6, -12.0), 0.72, 1.1, _solid(Color(1.0, 0.16, 0.12), 0.0, 0.2, Color(1.0, 0.16, 0.12), 5.5))
	beacons.append(beacon_orb)
	_spawn_beacon_light(parent, z10_pos + Vector3(0.0, 5.5, 0.0), Color(1.0, 0.80, 0.36), 34.0, 2.8)
	_spawn_interactable(parent, InteractScript.ItemKind.RESCUE_RADIO, z10_pos + Vector3(-10.5, 0.0, 6.0), "rescue_radio", "Rescue Extraction Radio")
	_add_label_3d(parent, z10_pos + Vector3(0.0, 13.5, 20.0), "Z10: RESCUE HILL & HELIPAD\n(Bring 3 Fuses to Extract!)", Color(0.35, 1.0, 0.62))

	# === Secondary Surface Landmarks & Detailed Towns ===
	_build_waterfall(parent, height_fn, mat_water)
	_build_swamp_marsh(parent, height_fn, mat_swamp, mat_root)
	_build_logging_village(parent, height_fn)
	var heli_beacon: Node3D = _build_crashed_heli(parent, height_fn, mat_dark_steel, mat_rust)
	if heli_beacon:
		beacons.append(heli_beacon)
	_build_bridge(parent, Vector2(3.16, 4.65), 38.0, CUSTOM_ENV + "stone_rail_bridge.glb", "Ruined Rail Bridge", height_fn)
	_build_bridge(parent, Vector2(4.12, 6.72), -48.0, CUSTOM_ENV + "rope_bridge.glb", "South Rail Bridge", height_fn)
	_build_ranger_outpost(parent, height_fn, mat_water)
	_build_watchtower(parent, height_fn, mat_wood, mat_rust)

	for c_var in WorldMapData.get_campfires():
		var cf: Dictionary = c_var
		var cg: Vector2 = cf["grid"]
		var cxz: Vector2 = WorldMapData.grid_to_xz(cg.x, cg.y)
		var cy: float = float(height_fn.call(cxz.x, cxz.y))
		_spawn_interactable(parent, InteractScript.ItemKind.CAMPFIRE, Vector3(cxz.x, cy, cxz.y), str(cf["id"]), str(cf["name"]))

	return result


static func _rot_off(yaw_deg: float, local_v: Vector3) -> Vector3:
	return Basis(Vector3.UP, deg_to_rad(yaw_deg)) * local_v


static func _build_waterfall(parent: Node3D, height_fn: Callable, mat_water: Material) -> void:
	var xz: Vector2 = WorldMapData.grid_to_xz(1.30, 3.05)
	var y: float = float(height_fn.call(xz.x, xz.y))
	var pos := Vector3(xz.x, y, xz.y)
	_spawn_glb(parent, CUSTOM_ENV + "cliff_rock_slab.glb", pos + Vector3(-11.0, 4.0, -16.0), 12.0, 2.8)
	_spawn_glb(parent, CUSTOM_ENV + "cliff_rock_slab.glb", pos + Vector3(11.0, 3.5, -16.0), -18.0, 2.6)
	# Steep water chute cascading from NW plateau into splash basin
	_spawn_plane(parent, pos + Vector3(-1.5, 11.0, -12.0), Vector2(14.0, 24.0), mat_water, Vector3(72.0, 0.0, 0.0))
	_spawn_plane(parent, pos + Vector3(0.0, 0.65, 2.0), Vector2(36.0, 30.0), mat_water)
	var mist := GPUParticles3D.new()
	mist.position = pos + Vector3(0.0, 2.4, -2.0)
	mist.amount = 36
	mist.lifetime = 2.6
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(8.5, 0.8, 3.5)
	pm.gravity = Vector3(0.0, 1.2, 0.8)
	mist.process_material = pm
	var qm := QuadMesh.new()
	qm.size = Vector2(5.2, 5.2)
	var mm := StandardMaterial3D.new()
	mm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mm.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mm.albedo_color = Color(0.82, 0.90, 0.96, 0.24)
	qm.material = mm
	mist.draw_pass_1 = qm
	parent.add_child(mist)
	_add_label_3d(parent, pos + Vector3(0.0, 22.0, 0.0), "WATERFALL", Color(0.55, 0.90, 1.0))


static func _build_swamp_marsh(parent: Node3D, height_fn: Callable, mat_swamp: Material, mat_dead: Material) -> void:
	var offsets: Array[Vector2] = [Vector2(1.10, 8.65), Vector2(1.55, 8.95), Vector2(1.88, 9.10), Vector2(1.25, 9.35)]
	for ov: Vector2 in offsets:
		var xz: Vector2 = WorldMapData.grid_to_xz(ov.x, ov.y)
		var y: float = float(height_fn.call(xz.x, xz.y))
		_spawn_plane(parent, Vector3(xz.x, y + 0.24, xz.y), Vector2(50.0, 42.0), mat_swamp)
		_spawn_glb(parent, PLACEHOLDERS + "swamp_boardwalk.glb", Vector3(xz.x, y + 0.06, xz.y), 25.0)
		for ti in range(3):
			var a: float = float(ti) * 2.1
			_add_cyl(parent, Vector3(xz.x + cos(a) * 15.0, y + 3.8, xz.y + sin(a) * 13.0), 0.34, 8.0, mat_dead, Vector3(0.12, a, -0.10))
	var center_xz: Vector2 = WorldMapData.grid_to_xz(1.35, 8.88)
	var cy: float = float(height_fn.call(center_xz.x, center_xz.y))
	_spawn_glb(parent, PLACEHOLDERS + "wooden_rowboat.glb", Vector3(center_xz.x - 10.0, cy + 0.30, center_xz.y + 4.0), -25.0)
	_spawn_glb(parent, CUSTOM_ENV + "inflatable_raft.glb", Vector3(center_xz.x + 8.0, cy + 0.30, center_xz.y + 6.0), 15.0)
	_spawn_creature(parent, CreatureScript.CreatureType.JUNGLE_VIPER, Vector3(center_xz.x, cy, center_xz.y))


static func _build_logging_village(parent: Node3D, height_fn: Callable) -> void:
	# Detailed town matching Abandoned Logging Village (C6-C7): cabins + sawmill + log piles + shed + well + jeep!
	var base_xz: Vector2 = WorldMapData.grid_to_xz(2.56, 6.26)
	var cabin_specs: Array = [
		{"off": Vector3(-16.0, 0.0, -10.0), "yaw": 28.0},
		{"off": Vector3(14.0, 0.0, -11.0), "yaw": -32.0},
		{"off": Vector3(-14.0, 0.0, 12.0), "yaw": 122.0},
		{"off": Vector3(14.0, 0.0, 11.0), "yaw": -145.0},
	]
	for spec_var in cabin_specs:
		var sp: Dictionary = spec_var
		var off: Vector3 = sp["off"]
		var cx: float = base_xz.x + off.x
		var cz: float = base_xz.y + off.z
		_spawn_glb(parent, CUSTOM_ENV + "log_cabin.glb", Vector3(cx, float(height_fn.call(cx, cz)), cz), float(sp["yaw"]))
	var py: float = float(height_fn.call(base_xz.x, base_xz.y))
	_spawn_glb(parent, PLACEHOLDERS + "sawmill_table.glb", Vector3(base_xz.x - 1.5, py, base_xz.y + 2.0), 18.0)
	_spawn_glb(parent, PLACEHOLDERS + "log_pile.glb", Vector3(base_xz.x + 6.5, py, base_xz.y + 5.0), 35.0)
	_spawn_glb(parent, PLACEHOLDERS + "log_pile.glb", Vector3(base_xz.x - 8.5, py, base_xz.y - 2.0), -18.0)
	_spawn_glb(parent, PLACEHOLDERS + "chopping_block.glb", Vector3(base_xz.x - 5.0, py, base_xz.y + 4.5), 0.0)
	_spawn_glb(parent, PLACEHOLDERS + "tool_shed.glb", Vector3(base_xz.x - 2.0, py, base_xz.y + 15.0), -10.0)
	_spawn_glb(parent, PLACEHOLDERS + "water_well.glb", Vector3(base_xz.x + 2.5, py, base_xz.y - 6.0), 0.0)
	_spawn_glb(parent, CUSTOM_ENV + "rescue_jeep.glb", Vector3(base_xz.x + 11.0, py, base_xz.y + 1.5), -68.0)
	_spawn_glb(parent, CUSTOM_PROPS + "camping_tent_lantern.glb", Vector3(base_xz.x + 3.0, py, base_xz.y - 14.0), -15.0)
	_spawn_glb(parent, CUSTOM_PROPS + "wooden_signpost.glb", Vector3(base_xz.x + 16.0, py, base_xz.y + 7.5), 40.0)
	_spawn_glb(parent, "res://assets_generated/starter/rusty_barrel.glb", Vector3(base_xz.x - 7.0, py, base_xz.y + 12.0), 0.0)
	_spawn_glb(parent, "res://assets_generated/starter/wood_crate.glb", Vector3(base_xz.x - 5.5, py, base_xz.y + 12.8), 18.0)
	_add_label_3d(parent, Vector3(base_xz.x, py + 10.0, base_xz.y), "ABANDONED LOGGING VILLAGE", Color(0.96, 0.84, 0.56))
	_spawn_interactable(parent, InteractScript.ItemKind.MEDKIT, Vector3(base_xz.x + 9.0, float(height_fn.call(base_xz.x + 9.0, base_xz.y - 2.0)), base_xz.y - 2.0), "", "Village Medkit")
	_spawn_interactable(parent, InteractScript.ItemKind.BATTERY, Vector3(base_xz.x - 2.5, py, base_xz.y + 14.0), "", "Sawmill Battery")


static func _build_crashed_heli(parent: Node3D, height_fn: Callable, mat_hull: Material, mat_rust: Material) -> Node3D:
	var xz: Vector2 = WorldMapData.grid_to_xz(3.48, 7.98)
	var y: float = float(height_fn.call(xz.x, xz.y))
	var root := Node3D.new()
	root.position = Vector3(xz.x, y + 1.0, xz.y)
	root.rotation_degrees = Vector3(6.0, 28.0, -14.0)
	parent.add_child(root)
	_add_box(root, Vector3.ZERO, Vector3(2.8, 2.3, 6.4), _solid(Color(0.56, 0.58, 0.55), 0.35, 0.62), true)
	_add_box(root, Vector3(0.0, 0.3, 5.2), Vector3(0.85, 0.95, 5.4), mat_rust, true)
	_add_box(root, Vector3(0.0, 1.5, 0.0), Vector3(9.8, 0.16, 0.55), mat_hull, false, Vector3(0.0, 0.4, 0.0))
	_add_box(root, Vector3(0.0, 1.5, 0.0), Vector3(0.55, 0.16, 9.2), mat_hull, false, Vector3(0.0, 0.25, 0.0))
	var smoke := GPUParticles3D.new()
	smoke.position = Vector3(0.0, 1.4, -1.0)
	smoke.amount = 28
	smoke.lifetime = 3.8
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	pm.emission_sphere_radius = 1.2
	pm.gravity = Vector3(0.6, 2.4, 0.4)
	smoke.process_material = pm
	var qm := QuadMesh.new()
	qm.size = Vector2(3.8, 3.8)
	var sm := StandardMaterial3D.new()
	sm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	sm.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	sm.albedo_color = Color(0.14, 0.14, 0.15, 0.42)
	qm.material = sm
	smoke.draw_pass_1 = qm
	root.add_child(smoke)

	_spawn_glb(parent, CUSTOM_PROPS + "airdrop_crate.glb", Vector3(xz.x + 6.5, y, xz.y + 4.5), 22.0)
	_spawn_glb(parent, CUSTOM_PROPS + "parachute.glb", Vector3(xz.x + 11.0, y, xz.y + 6.0), -18.0)
	_spawn_glb(parent, CUSTOM_ENV + "rescue_jeep.glb", Vector3(xz.x - 8.5, y, xz.y + 6.0), -42.0)
	var beacon: Node3D = _add_cyl(root, Vector3(0.0, 1.35, 7.6), 0.22, 0.35, _solid(Color(1.0, 0.20, 0.15), 0.0, 0.2, Color(1.0, 0.18, 0.12), 4.5))
	_spawn_beacon_light(root, Vector3(0.0, 1.6, -1.6), Color(1.0, 0.45, 0.14), 18.0, 2.5)
	_add_label_3d(parent, Vector3(xz.x, y + 6.8, xz.y), "CRASHED RESCUE HELICOPTER", Color(1.0, 0.58, 0.36))
	return beacon


static func _build_bridge(parent: Node3D, grid_pt: Vector2, yaw_deg: float, glb_path: String, label: String, height_fn: Callable) -> void:
	var xz: Vector2 = WorldMapData.grid_to_xz(grid_pt.x, grid_pt.y)
	var y: float = float(height_fn.call(xz.x, xz.y)) + 2.4
	_spawn_glb(parent, glb_path, Vector3(xz.x, y, xz.y), yaw_deg)
	_add_label_3d(parent, Vector3(xz.x, y + 7.5, xz.y), label.to_upper(), Color(0.90, 0.82, 0.66))


static func _build_ranger_outpost(parent: Node3D, height_fn: Callable, mat_water: Material) -> void:
	var xz: Vector2 = WorldMapData.grid_to_xz(5.16, 3.35)
	var y: float = float(height_fn.call(xz.x, xz.y))
	_spawn_glb(parent, CUSTOM_ENV + "log_cabin.glb", Vector3(xz.x, y, xz.y), -18.0)
	_spawn_glb(parent, PLACEHOLDERS + "tool_shed.glb", Vector3(xz.x - 10.5, y, xz.y - 4.5), 14.0)
	_spawn_glb(parent, CUSTOM_PROPS + "camping_tent_lantern.glb", Vector3(xz.x + 8.5, y, xz.y - 3.5), 45.0)
	_spawn_glb(parent, PLACEHOLDERS + "water_well.glb", Vector3(xz.x - 7.5, y, xz.y + 4.5), 0.0)
	_spawn_glb(parent, CUSTOM_ENV + "rescue_jeep.glb", Vector3(xz.x + 7.0, y, xz.y + 5.5), -110.0)
	_spawn_glb(parent, CUSTOM_PROPS + "wooden_signpost.glb", Vector3(xz.x + 6.0, y, xz.y + 10.0), -35.0)
	_add_label_3d(parent, Vector3(xz.x, y + 9.2, xz.y), "RANGER OUTPOST", Color(0.96, 0.86, 0.45))

	var pxz: Vector2 = WorldMapData.grid_to_xz(5.56, 3.88)
	var py: float = float(height_fn.call(pxz.x, pxz.y))
	_spawn_plane(parent, Vector3(pxz.x, py + 0.35, pxz.y), Vector2(38.0, 32.0), mat_water)
	_spawn_glb(parent, PLACEHOLDERS + "wooden_dock.glb", Vector3(pxz.x - 9.0, py + 0.1, pxz.y - 5.5), -35.0)
	_spawn_glb(parent, PLACEHOLDERS + "wooden_rowboat.glb", Vector3(pxz.x - 4.5, py + 0.42, pxz.y + 1.5), 18.0)


static func _build_watchtower(parent: Node3D, height_fn: Callable, mat_wood: Material, mat_rust: Material) -> void:
	var xz: Vector2 = WorldMapData.grid_to_xz(6.48, 4.28)
	var y: float = float(height_fn.call(xz.x, xz.y))
	var pos := Vector3(xz.x, y, xz.y)
	_spawn_glb(parent, CUSTOM_ENV + "radio_tower.glb", pos, 0.0, 0.88)
	_spawn_glb(parent, CUSTOM_ENV + "catwalk_stairs.glb", pos + Vector3(0.0, 0.0, 4.5), 0.0)
	_add_box(parent, pos + Vector3(0.0, 11.2, 0.0), Vector3(5.8, 0.55, 5.8), mat_wood, true)
	_add_box(parent, pos + Vector3(0.0, 14.5, 0.0), Vector3(6.4, 0.5, 6.4), mat_rust, false)
	_spawn_beacon_light(parent, pos + Vector3(0.0, 13.4, 0.0), Color(1.0, 0.78, 0.36), 24.0, 2.5)
	_add_label_3d(parent, pos + Vector3(0.0, 18.5, 0.0), "WATCHTOWER", Color(1.0, 0.85, 0.42))


static func _spawn_portal_trigger(parent: Node3D, pos: Vector3, zone_id: String, label: String) -> void:
	_spawn_interactable(parent, InteractScript.ItemKind.PORTAL_ENTER, pos, zone_id, label)
	_add_label_3d(parent, pos + Vector3(0.0, 8.2, 0.0), label, Color(1.0, 0.88, 0.42))


static func _spawn_or_box(parent: Node3D, path: String, pos: Vector3, yaw_deg: float, fb_sz: Vector3, fb_mat: Material) -> void:
	var n: Node3D = _spawn_glb(parent, path, pos, yaw_deg)
	if n == null:
		_add_box(parent, pos + Vector3(0.0, fb_sz.y * 0.5, 0.0), fb_sz, fb_mat, true, Vector3(0.0, deg_to_rad(yaw_deg), 0.0))


static func _spawn_plane(parent: Node3D, pos: Vector3, sz: Vector2, mat: Material, rot_deg: Vector3 = Vector3.ZERO) -> void:
	var m := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = sz
	m.mesh = pm
	m.position = pos
	m.rotation_degrees = rot_deg
	m.material_override = mat
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(m)


static func _build_terrain_ribbon(parent: Node3D, grid_pts: PackedVector2Array, width_m: float, y_offset: float, mat: Material, height_fn: Callable, flat_water: bool) -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hw: float = width_m * 0.5
	var uv_v: float = 0.0

	for i in range(grid_pts.size() - 1):
		var p0: Vector2 = grid_pts[i] * WorldMapData.CELL_SIZE
		var p1: Vector2 = grid_pts[i + 1] * WorldMapData.CELL_SIZE
		var seg_len: float = p0.distance_to(p1)
		var steps: int = maxi(2, int(ceil(seg_len / 14.0)))
		var dir2: Vector2 = (p1 - p0).normalized()
		var perp: Vector2 = Vector2(-dir2.y, dir2.x) * hw

		for s in range(steps):
			var t0: float = float(s) / float(steps)
			var t1: float = float(s + 1) / float(steps)
			var a2: Vector2 = p0.lerp(p1, t0)
			var b2: Vector2 = p0.lerp(p1, t1)
			var al: Vector2 = a2 - perp
			var ar: Vector2 = a2 + perp
			var bl: Vector2 = b2 - perp
			var br: Vector2 = b2 + perp
			var v0 := Vector3(al.x, float(height_fn.call(al.x, al.y)) + y_offset, al.y)
			var v1 := Vector3(ar.x, float(height_fn.call(ar.x, ar.y)) + y_offset, ar.y)
			var v2 := Vector3(br.x, float(height_fn.call(br.x, br.y)) + y_offset, br.y)
			var v3 := Vector3(bl.x, float(height_fn.call(bl.x, bl.y)) + y_offset, bl.y)
			if flat_water:
				# Anchor water level directly above sculpted canyon bed centerline so water sits INSIDE cut banks!
				var cy_a: float = float(height_fn.call(a2.x, a2.y)) + y_offset
				var cy_b: float = float(height_fn.call(b2.x, b2.y)) + y_offset
				v0.y = cy_a; v1.y = cy_a; v2.y = cy_b; v3.y = cy_b
			var next_uv_v: float = uv_v + (a2.distance_to(b2) / maxf(4.0, width_m))
			st.set_uv(Vector2(0.0, uv_v)); st.add_vertex(v0)
			st.set_uv(Vector2(1.0, next_uv_v)); st.add_vertex(v2)
			st.set_uv(Vector2(1.0, uv_v)); st.add_vertex(v1)
			st.set_uv(Vector2(0.0, uv_v)); st.add_vertex(v0)
			st.set_uv(Vector2(0.0, next_uv_v)); st.add_vertex(v3)
			st.set_uv(Vector2(1.0, next_uv_v)); st.add_vertex(v2)
			uv_v = next_uv_v
	st.generate_normals()
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)


static func _build_rail_polyline(parent: Node3D, grid_pts: PackedVector2Array, height_fn: Callable) -> void:
	var rail_path := "res://assets_generated/starter/rail_track_8m.glb"
	var has_glb: bool = ResourceLoader.exists(rail_path)
	var steel_mat: StandardMaterial3D = _solid(Color(0.32, 0.26, 0.22), 0.78, 0.55)
	for i in range(grid_pts.size() - 1):
		var a: Vector2 = grid_pts[i] * WorldMapData.CELL_SIZE
		var b: Vector2 = grid_pts[i + 1] * WorldMapData.CELL_SIZE
		var seg_len: float = a.distance_to(b)
		var yaw: float = atan2(b.x - a.x, b.y - a.y)
		var n: int = maxi(1, int(floor(seg_len / 16.0)))
		for k in range(n):
			var p: Vector2 = a.lerp(b, (float(k) + 0.5) / float(n))
			var py: float = float(height_fn.call(p.x, p.y)) + 0.14
			if has_glb:
				var inst: Node3D = _spawn_glb(parent, rail_path, Vector3(p.x, py, p.y), rad_to_deg(yaw))
				if inst:
					inst.scale = Vector3(1.0, 1.0, 1.9)
			else:
				_add_box(parent, Vector3(p.x, py, p.y), Vector3(1.8, 0.16, 15.0), steel_mat, false, Vector3(0.0, yaw, 0.0))


static func _add_pad(parent: Node3D, pos: Vector3, sz: Vector3, mat: Material) -> void:
	_add_box(parent, Vector3(pos.x, pos.y - sz.y * 0.5 + 0.05, pos.z), sz, mat, true)


static func _add_box(parent: Node3D, pos: Vector3, sz: Vector3, mat: Material, with_col: bool, rot: Vector3 = Vector3.ZERO) -> Node3D:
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


static func _add_cyl(parent: Node3D, pos: Vector3, r: float, h: float, mat: Material, rot: Vector3 = Vector3.ZERO) -> Node3D:
	var m := MeshInstance3D.new()
	m.position = pos
	m.rotation = rot
	var c := CylinderMesh.new()
	c.top_radius = r
	c.bottom_radius = r
	c.height = h
	m.mesh = c
	m.material_override = mat
	parent.add_child(m)
	return m


static func _add_label_3d(parent: Node3D, pos: Vector3, txt: String, col: Color) -> void:
	var lbl := Label3D.new()
	lbl.text = txt
	lbl.position = pos
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.font_size = 44
	lbl.pixel_size = 0.036
	lbl.modulate = col
	lbl.outline_modulate = Color(0.0, 0.0, 0.0, 0.92)
	lbl.outline_size = 9
	lbl.visibility_range_end = 135.0
	parent.add_child(lbl)


static func _spawn_beacon_light(parent: Node3D, pos: Vector3, col: Color, rng_m: float, energy: float) -> void:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = col
	l.omni_range = rng_m
	l.light_energy = energy
	l.shadow_enabled = false
	l.distance_fade_enabled = true
	l.distance_fade_begin = 90.0
	l.distance_fade_length = 45.0
	parent.add_child(l)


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
	_apply_vis_range_recursive(inst, 480.0)
	parent.add_child(inst)
	return inst


static func _apply_vis_range_recursive(node: Node, max_dist: float) -> void:
	if node is GeometryInstance3D:
		var gi := node as GeometryInstance3D
		gi.visibility_range_end = max_dist
	for ch in node.get_children():
		_apply_vis_range_recursive(ch, max_dist)


static func _spawn_interactable(parent: Node3D, kind: int, pos: Vector3, item_id: String, label: String) -> Node3D:
	var item := StaticBody3D.new()
	item.set_script(InteractScript)
	item.kind = kind
	item.target_zone_id = item_id
	item.item_id = item_id
	item.label_text = label
	item.position = pos
	parent.add_child(item)
	return item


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


static func _solid(col: Color, metallic: float, rough: float, em_col: Color = Color.BLACK, em_str: float = 0.0) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.metallic = metallic
	mat.roughness = rough
	if col.a < 0.99:
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if em_str > 0.0:
		mat.emission_enabled = true
		mat.emission = em_col
		mat.emission_energy_multiplier = em_str
	return mat
