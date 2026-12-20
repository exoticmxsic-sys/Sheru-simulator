extends RefCounted

const WorldMapData := preload("res://scripts/world_map_data.gd")
const InteractScript := preload("res://scripts/tunnel_interactable.gd")
const TrapScript := preload("res://scripts/trap_hazard.gd")
const CreatureScript := preload("res://scripts/creature_ai.gd")


static func build_surface_blueprint(parent: Node3D, height_fn: Callable, biome_idx: int) -> Dictionary:
	var result: Dictionary = {"portals": {}, "beacon_nodes": [], "drill_node": null}

	var mat_conc: StandardMaterial3D = _pbr("concrete_tunnel", 0.05, 0.80, 2.5)
	var mat_brick: StandardMaterial3D = _pbr("brick_tunnel", 0.0, 0.86, 2.5)
	var mat_rock: StandardMaterial3D = _pbr("cavern_rock", 0.0, 0.90, 2.5)
	var mat_wood: StandardMaterial3D = _pbr("wood_plank", 0.0, 0.86, 2.0)
	var mat_rust: StandardMaterial3D = _pbr("rust_metal", 0.78, 0.56, 1.5)
	var mat_dirt: StandardMaterial3D = _pbr("jungle_earth", 0.0, 0.94, 1.5)
	mat_dirt.albedo_color = Color(0.86, 0.72, 0.52) if biome_idx != 1 else Color(0.75, 0.76, 0.78)
	var mat_root: StandardMaterial3D = _pbr("wood_plank", 0.0, 0.92, 2.0)
	mat_root.albedo_color = Color(0.48, 0.34, 0.22)
	var mat_dark_steel: StandardMaterial3D = _solid(Color(0.18, 0.21, 0.24), 0.82, 0.42)
	var mat_sandstone: StandardMaterial3D = _pbr("concrete_tunnel", 0.0, 0.90, 2.0)
	mat_sandstone.albedo_color = Color(0.76, 0.68, 0.52)
	var mat_bunker: StandardMaterial3D = _pbr("concrete_tunnel", 0.08, 0.78, 2.0)
	mat_bunker.albedo_color = Color(0.46, 0.50, 0.52)

	var mat_water: ShaderMaterial = ShaderMaterial.new()
	mat_water.shader = load("res://shaders/water_flooded.gdshader")
	var mat_swamp: ShaderMaterial = ShaderMaterial.new()
	mat_swamp.shader = load("res://shaders/water_flooded.gdshader")
	mat_swamp.set_shader_parameter("shallow_color", Color(0.14, 0.22, 0.11, 0.82))
	mat_swamp.set_shader_parameter("deep_color", Color(0.06, 0.10, 0.05, 0.92))

	# 1. Surface Dirt Roads & Trails
	var roads_group := Node3D.new()
	roads_group.name = "SurfaceDirtRoads"
	parent.add_child(roads_group)
	for road_var in WorldMapData.get_dirt_roads():
		var rpts: PackedVector2Array = road_var
		_build_terrain_ribbon(roads_group, rpts, 6.2, 0.16, mat_dirt, height_fn, false)

	# 2. Winding River
	var river_group := Node3D.new()
	river_group.name = "WindingRiver"
	parent.add_child(river_group)
	_build_terrain_ribbon(river_group, WorldMapData.get_river_grid_points(), 22.0, -0.35, mat_water, height_fn, true)

	# 3. Surface Railway Tracks
	var rail_group := Node3D.new()
	rail_group.name = "SurfaceRails"
	parent.add_child(rail_group)
	for line_var in WorldMapData.get_rail_lines():
		var lpts: PackedVector2Array = line_var
		_build_rail_polyline(rail_group, lpts, height_fn)

	var portals: Dictionary = result["portals"]

	# Z1: Collapsed Start Tunnel (South D9-E10)
	var z1_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z1")
	var z1_y: float = float(height_fn.call(z1_xz.x, z1_xz.y))
	var z1_pos := Vector3(z1_xz.x, z1_y, z1_xz.y)
	_add_pad(parent, z1_pos, Vector3(28.0, 16.0, 28.0), mat_rock)
	_build_portal_arch(parent, z1_pos + Vector3(0.0, 0.0, -8.0), 0.0, "Z1", "Z1: START TUNNEL\n(Enter Subway Network)", mat_brick, mat_rock)
	portals["Z1"] = z1_pos + Vector3(0.0, 0.9, -2.5)
	for b_off: Vector3 in [Vector3(-4.2, 0.6, -7.2), Vector3(4.5, 0.8, -6.8), Vector3(-2.6, 0.4, -5.0), Vector3(3.1, 0.5, -9.5)]:
		_add_box(parent, z1_pos + b_off, Vector3(2.8, 2.2, 2.5), mat_rock, false, Vector3(0.2, 0.5, 0.15))
	_spawn_glb(parent, "res://assets_generated/starter/rusty_barrel.glb", z1_pos + Vector3(-3.2, 0.0, 1.5), 0.0)
	_spawn_glb(parent, "res://assets_generated/starter/wood_crate.glb", z1_pos + Vector3(3.0, 0.0, 2.2), 24.0)
	_spawn_trap(parent, TrapScript.TrapKind.BEAR_TRAP, z1_pos + Vector3(2.2, 0.0, -1.8))

	# Z2: Central Mega Subway Hub (Center E6-F6)
	var z2_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z2")
	var z2_y: float = float(height_fn.call(z2_xz.x, z2_xz.y))
	var z2_pos := Vector3(z2_xz.x, z2_y, z2_xz.y)
	_add_pad(parent, z2_pos, Vector3(52.0, 18.0, 52.0), mat_conc)
	_add_box(parent, z2_pos + Vector3(0.0, 2.2, 0.0), Vector3(42.0, 4.4, 12.0), mat_conc, true, Vector3(0.0, PI * 0.25, 0.0))
	_add_box(parent, z2_pos + Vector3(0.0, 2.2, 0.0), Vector3(42.0, 4.4, 12.0), mat_conc, true, Vector3(0.0, -PI * 0.25, 0.0))
	_add_box(parent, z2_pos + Vector3(0.0, 4.9, 0.0), Vector3(16.0, 1.2, 16.0), mat_bunker, true)
	_build_portal_arch(parent, z2_pos + Vector3(0.0, 0.0, 22.0), 180.0, "Z2", "Z2: MEGA SUBWAY HUB\n(Enter Central X-Station)", mat_conc, mat_dark_steel)
	portals["Z2"] = z2_pos + Vector3(0.0, 0.9, 27.5)
	_spawn_beacon_light(parent, z2_pos + Vector3(0.0, 6.2, 0.0), Color(1.0, 0.80, 0.25), 24.0, 2.8)
	_spawn_interactable(parent, InteractScript.ItemKind.MEDKIT, z2_pos + Vector3(-11.0, 0.0, 14.0), "", "Hub Medkit")
	_spawn_interactable(parent, InteractScript.ItemKind.BATTERY, z2_pos + Vector3(11.0, 0.0, 14.0), "", "Hub Battery")

	# Z3: Flooded Cavern & Sunken River (SW A7-B8)
	var z3_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z3")
	var z3_y: float = float(height_fn.call(z3_xz.x, z3_xz.y))
	var z3_pos := Vector3(z3_xz.x, z3_y, z3_xz.y)
	_add_pad(parent, z3_pos + Vector3(0.0, -0.4, 0.0), Vector3(36.0, 16.0, 34.0), mat_rock)
	var z3_pool := MeshInstance3D.new()
	var z3_pm := PlaneMesh.new()
	z3_pm.size = Vector2(30.0, 26.0)
	z3_pool.mesh = z3_pm
	z3_pool.position = z3_pos + Vector3(0.0, 0.22, 0.0)
	z3_pool.material_override = mat_water
	parent.add_child(z3_pool)
	_add_cyl(parent, z3_pos + Vector3(-6.0, 3.2, -3.0), 2.1, 7.0, mat_rock)
	_build_portal_arch(parent, z3_pos + Vector3(12.0, 0.0, 0.0), 90.0, "Z3", "Z3: FLOODED CAVERN\n(Sunken River Mouth)", mat_rock, mat_conc)
	portals["Z3"] = z3_pos + Vector3(17.5, 0.9, 0.0)
	_spawn_creature(parent, CreatureScript.CreatureType.JUNGLE_VIPER, z3_pos + Vector3(4.0, 0.1, 10.0))

	# Z4: Ancient Catacombs & Temple Ruins (West A5-B6)
	var z4_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z4")
	var z4_y: float = float(height_fn.call(z4_xz.x, z4_xz.y))
	var z4_pos := Vector3(z4_xz.x, z4_y, z4_xz.y)
	_add_pad(parent, z4_pos, Vector3(46.0, 18.0, 42.0), mat_sandstone)
	for cx_i in range(-2, 3):
		for cz_i in range(-2, 3):
			if absi(cx_i) == 1 and absi(cz_i) == 1:
				continue
			var col_h: float = 5.4 if (cx_i + cz_i) % 2 == 0 else 3.1
			_add_cyl(parent, z4_pos + Vector3(float(cx_i) * 7.5, col_h * 0.5, float(cz_i) * 6.5), 0.72, col_h, mat_sandstone)
	_add_box(parent, z4_pos + Vector3(-15.0, 5.8, 0.0), Vector3(1.8, 0.9, 26.0), mat_sandstone, true)
	_add_box(parent, z4_pos + Vector3(0.0, 5.8, -13.0), Vector3(31.0, 0.9, 1.8), mat_sandstone, true)
	_build_portal_arch(parent, z4_pos + Vector3(18.0, 0.0, 0.0), 90.0, "Z4", "Z4: ANCIENT CATACOMBS\n(Temple Crypt Descent)", mat_sandstone, mat_rock)
	portals["Z4"] = z4_pos + Vector3(23.5, 0.9, 0.0)
	_spawn_creature(parent, CreatureScript.CreatureType.GIANT_SPIDER, z4_pos + Vector3(-4.0, 0.0, 8.0))

	# Z5: Military Bunker & Bio-Lab (East H5-I6)
	var z5_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z5")
	var z5_y: float = float(height_fn.call(z5_xz.x, z5_xz.y))
	var z5_pos := Vector3(z5_xz.x, z5_y, z5_xz.y)
	_add_pad(parent, z5_pos, Vector3(48.0, 18.0, 44.0), mat_bunker)
	_add_box(parent, z5_pos + Vector3(0.0, 3.0, -14.0), Vector3(36.0, 6.0, 2.0), mat_bunker, true)
	_add_box(parent, z5_pos + Vector3(17.0, 3.0, 0.0), Vector3(2.0, 6.0, 28.0), mat_bunker, true)
	_add_box(parent, z5_pos + Vector3(0.0, 3.0, 14.0), Vector3(36.0, 6.0, 2.0), mat_bunker, true)
	_add_box(parent, z5_pos + Vector3(-17.0, 3.0, -8.5), Vector3(2.0, 6.0, 11.0), mat_bunker, true)
	_add_box(parent, z5_pos + Vector3(-17.0, 3.0, 8.5), Vector3(2.0, 6.0, 11.0), mat_bunker, true)
	_add_box(parent, z5_pos + Vector3(2.0, 2.6, 0.0), Vector3(1.2, 5.2, 16.0), mat_conc, true)
	var mat_pod: StandardMaterial3D = _solid(Color(0.18, 0.85, 0.96, 0.72), 0.1, 0.15, Color(0.15, 0.82, 0.96), 2.2)
	for pz_off: float in [-7.5, -2.5, 2.5, 7.5]:
		_add_cyl(parent, z5_pos + Vector3(9.5, 2.1, pz_off), 1.1, 3.8, mat_pod)
	_build_portal_arch(parent, z5_pos + Vector3(-17.0, 0.0, 0.0), -90.0, "Z5", "Z5: MILITARY BUNKER\n(Bio-Lab & Fuse #2 Inside)", mat_bunker, mat_dark_steel)
	portals["Z5"] = z5_pos + Vector3(-22.5, 0.9, 0.0)
	_spawn_trap(parent, TrapScript.TrapKind.ELECTRIC_WIRES, z5_pos + Vector3(-9.0, 0.0, 0.0))

	# Z6: Deep Mining Shaft & Drill Quarry (SE G8-H9)
	var z6_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z6")
	var z6_y: float = float(height_fn.call(z6_xz.x, z6_xz.y))
	var z6_pos := Vector3(z6_xz.x, z6_y, z6_xz.y)
	_add_pad(parent, z6_pos + Vector3(0.0, -0.6, 0.0), Vector3(54.0, 18.0, 48.0), mat_dirt)
	for ang_i in range(10):
		if ang_i == 6:
			continue
		var a: float = (float(ang_i) / 10.0) * TAU
		_add_box(parent, z6_pos + Vector3(cos(a) * 24.0, 2.2, sin(a) * 21.0), Vector3(9.0, 5.2, 4.5), mat_rock, true, Vector3(0.0, -a, 0.0))
	for lx: float in [-3.4, 3.4]:
		for lz: float in [-3.4, 3.4]:
			_add_box(parent, z6_pos + Vector3(lx, 9.5, lz - 3.0), Vector3(0.7, 19.0, 0.7), mat_rust, true)
	_add_box(parent, z6_pos + Vector3(0.0, 14.5, -3.0), Vector3(8.2, 1.0, 8.2), mat_dark_steel, true)
	_add_box(parent, z6_pos + Vector3(0.0, 19.2, -3.0), Vector3(6.0, 1.1, 6.0), mat_rust, true)
	var drill_root := Node3D.new()
	drill_root.position = z6_pos + Vector3(11.5, 2.8, 7.5)
	drill_root.rotation_degrees = Vector3(0.0, -35.0, 0.0)
	parent.add_child(drill_root)
	_add_cyl(drill_root, Vector3(0.0, 0.0, 0.0), 2.5, 11.0, _solid(Color(0.84, 0.62, 0.16), 0.75, 0.42), Vector3(PI * 0.5, 0.0, 0.0))
	var cutter_head := Node3D.new()
	cutter_head.position = Vector3(0.0, 0.0, -6.2)
	drill_root.add_child(cutter_head)
	_add_cyl(cutter_head, Vector3(0.0, 0.0, 0.0), 2.75, 2.2, mat_dark_steel, Vector3(PI * 0.5, 0.0, 0.0))
	result["drill_node"] = cutter_head
	_build_portal_arch(parent, z6_pos + Vector3(-16.0, 0.0, -11.0), -45.0, "Z6", "Z6: MINING SHAFT\n(Quarry Tunnel & Fuse #1)", mat_rust, mat_rock)
	portals["Z6"] = z6_pos + Vector3(-20.0, 0.9, -15.0)
	_spawn_glb(parent, "res://assets_generated/starter/rusty_barrel.glb", z6_pos + Vector3(-7.0, 0.0, 5.0), 0.0)
	_spawn_glb(parent, "res://assets_generated/starter/wood_crate.glb", z6_pos + Vector3(-5.0, 0.0, 7.0), 15.0)

	# Z7: Toxic Sewer & Chemical Vault (NE H3-I4)
	var z7_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z7")
	var z7_y: float = float(height_fn.call(z7_xz.x, z7_xz.y))
	var z7_pos := Vector3(z7_xz.x, z7_y, z7_xz.y)
	_add_pad(parent, z7_pos, Vector3(40.0, 18.0, 36.0), mat_conc)
	_add_box(parent, z7_pos + Vector3(0.0, 2.4, -14.0), Vector3(34.0, 4.8, 2.0), mat_conc, true)
	_add_box(parent, z7_pos + Vector3(16.0, 2.4, 0.0), Vector3(2.0, 4.8, 28.0), mat_conc, true)
	_add_box(parent, z7_pos + Vector3(-16.0, 2.4, 0.0), Vector3(2.0, 4.8, 28.0), mat_conc, true)
	var mat_toxic: StandardMaterial3D = _solid(Color(0.32, 0.94, 0.24, 0.88), 0.15, 0.20, Color(0.28, 0.96, 0.20), 2.8)
	_add_cyl(parent, z7_pos + Vector3(6.5, 4.0, -4.0), 3.2, 8.0, mat_toxic)
	_add_cyl(parent, z7_pos + Vector3(-2.5, 4.0, -4.0), 3.2, 8.0, mat_toxic)
	_add_cyl(parent, z7_pos + Vector3(2.0, 6.2, 4.0), 0.75, 24.0, mat_rust, Vector3(0.0, 0.0, PI * 0.5))
	_spawn_beacon_light(parent, z7_pos + Vector3(2.0, 6.8, -4.0), Color(0.34, 1.0, 0.28), 22.0, 2.6)
	_spawn_trap(parent, TrapScript.TrapKind.TOXIC_GAS, z7_pos + Vector3(-6.0, 0.0, 4.0))
	_build_portal_arch(parent, z7_pos + Vector3(0.0, 0.0, 14.0), 180.0, "Z7", "Z7: TOXIC CHEMICAL VAULT\n(Enter Sewer Line)", mat_conc, mat_rust)
	portals["Z7"] = z7_pos + Vector3(0.0, 0.9, 19.5)

	# Z8: Underground Crystal Cave (NW B2-C3)
	var z8_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z8")
	var z8_y: float = float(height_fn.call(z8_xz.x, z8_xz.y))
	var z8_pos := Vector3(z8_xz.x, z8_y, z8_xz.y)
	_add_pad(parent, z8_pos, Vector3(36.0, 18.0, 32.0), mat_rock)
	var mat_c_cyan: StandardMaterial3D = _solid(Color(0.35, 0.90, 1.0), 0.1, 0.15, Color(0.28, 0.88, 1.0), 3.5)
	var mat_c_mag: StandardMaterial3D = _solid(Color(0.92, 0.36, 0.98), 0.1, 0.15, Color(0.88, 0.28, 0.95), 3.2)
	for ci in range(8):
		var ca: float = (float(ci) / 8.0) * TAU
		var cm: StandardMaterial3D = mat_c_cyan if ci % 2 == 0 else mat_c_mag
		_add_box(parent, z8_pos + Vector3(cos(ca) * 9.5, 3.2, sin(ca) * 8.5), Vector3(1.8, 6.8 + float(ci % 3) * 2.2, 1.8), cm, false, Vector3(0.18, ca, -0.18))
	_spawn_beacon_light(parent, z8_pos + Vector3(0.0, 4.5, 0.0), Color(0.45, 0.85, 1.0), 26.0, 3.0)
	_build_portal_arch(parent, z8_pos + Vector3(11.0, 0.0, 4.0), 120.0, "Z8", "Z8: CRYSTAL CAVE\n(Secret Root Passage East)", mat_rock, mat_c_cyan)
	portals["Z8"] = z8_pos + Vector3(16.0, 0.9, 6.8)

	# Z9: Secret Root Maze (Center-North C3-D4)
	var z9_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z9")
	var z9_y: float = float(height_fn.call(z9_xz.x, z9_xz.y))
	var z9_pos := Vector3(z9_xz.x, z9_y, z9_xz.y)
	_add_pad(parent, z9_pos, Vector3(44.0, 18.0, 44.0), mat_dirt)
	for ri in range(12):
		var ra: float = (float(ri) / 12.0) * TAU
		if ri == 3 or ri == 9:
			continue
		_add_box(parent, z9_pos + Vector3(cos(ra) * 16.0, 3.2, sin(ra) * 16.0), Vector3(7.5, 6.8, 2.6), mat_root, true, Vector3(0.12, -ra, 0.14))
	_build_portal_arch(parent, z9_pos + Vector3(0.0, 0.0, 13.0), 180.0, "Z9", "Z9: SECRET ROOT MAZE\n(Enter Labyrinth & Fuse #3)", mat_root, mat_rock)
	portals["Z9"] = z9_pos + Vector3(0.0, 0.9, 18.5)
	_spawn_creature(parent, CreatureScript.CreatureType.GIANT_SPIDER, z9_pos + Vector3(-6.0, 0.0, 4.0))

	# Z10: Grand Exit Archway & Rescue Hill (Far North F2-G3)
	var z10_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z10")
	var z10_y: float = float(height_fn.call(z10_xz.x, z10_xz.y))
	var z10_pos := Vector3(z10_xz.x, z10_y, z10_xz.y)
	_add_pad(parent, z10_pos, Vector3(48.0, 22.0, 48.0), mat_conc)
	var pad_mat: StandardMaterial3D = _solid(Color(0.24, 0.26, 0.28), 0.05, 0.85)
	_add_cyl(parent, z10_pos + Vector3(0.0, 0.25, 0.0), 11.5, 0.5, pad_mat)
	var yellow_mat: StandardMaterial3D = _solid(Color(0.98, 0.84, 0.18), 0.0, 0.65, Color(0.95, 0.78, 0.15), 0.8)
	_add_box(parent, z10_pos + Vector3(-3.0, 0.52, 0.0), Vector3(1.1, 0.08, 7.6), yellow_mat, false)
	_add_box(parent, z10_pos + Vector3(3.0, 0.52, 0.0), Vector3(1.1, 0.08, 7.6), yellow_mat, false)
	_add_box(parent, z10_pos + Vector3(0.0, 0.52, 0.0), Vector3(6.8, 0.08, 1.1), yellow_mat, false)
	_add_box(parent, z10_pos + Vector3(-7.0, 4.5, 16.0), Vector3(2.2, 9.0, 2.2), mat_dark_steel, true)
	_add_box(parent, z10_pos + Vector3(7.0, 4.5, 16.0), Vector3(2.2, 9.0, 2.2), mat_dark_steel, true)
	_add_box(parent, z10_pos + Vector3(0.0, 8.8, 16.0), Vector3(17.5, 1.8, 2.5), mat_rust, true)
	_add_label_3d(parent, z10_pos + Vector3(0.0, 11.4, 16.0), "Z10: RESCUE HILL & HELIPAD\n(Bring 3 Fuses to Extract!)", Color(0.35, 1.0, 0.62))
	_add_box(parent, z10_pos + Vector3(15.0, 12.0, -8.0), Vector3(1.4, 24.0, 1.4), mat_rust, true)
	var beacon_orb := _add_cyl(parent, z10_pos + Vector3(15.0, 24.6, -8.0), 0.75, 1.2, _solid(Color(1.0, 0.16, 0.12), 0.0, 0.2, Color(1.0, 0.16, 0.12), 5.5))
	var beacons: Array = result["beacon_nodes"]
	beacons.append(beacon_orb)
	_spawn_beacon_light(parent, z10_pos + Vector3(0.0, 4.5, 0.0), Color(0.28, 1.0, 0.62), 30.0, 2.8)
	_spawn_interactable(parent, InteractScript.ItemKind.RESCUE_RADIO, z10_pos + Vector3(-11.0, 0.0, 6.0), "rescue_radio", "Rescue Extraction Radio")
	for fi in range(16):
		var fa: float = (float(fi) / 16.0) * TAU
		if fi == 4:
			continue
		_add_box(parent, z10_pos + Vector3(cos(fa) * 20.5, 1.8, sin(fa) * 20.5), Vector3(0.35, 3.6, 0.35), mat_dark_steel, false)

	# Secondary Surface Landmarks
	_build_waterfall(parent, height_fn, mat_rock, mat_water)
	_build_swamp_marsh(parent, height_fn, mat_swamp, mat_root)
	_build_logging_village(parent, height_fn, mat_wood, mat_brick)
	var heli_beacon: Node3D = _build_crashed_heli(parent, height_fn, mat_dark_steel, mat_rust)
	if heli_beacon:
		beacons.append(heli_beacon)
	_build_rail_bridge(parent, Vector2(3.38, 4.45), 34.0, 38.0, height_fn, mat_rust, mat_dark_steel, "Ruined Rail Bridge")
	_build_rail_bridge(parent, Vector2(4.05, 6.85), 32.0, -48.0, height_fn, mat_rust, mat_dark_steel, "South Rail Bridge")
	_build_ranger_outpost(parent, height_fn, mat_wood, mat_water)
	_build_watchtower(parent, height_fn, mat_wood, mat_rust)

	for c_var in WorldMapData.get_campfires():
		var cf: Dictionary = c_var
		var cg: Vector2 = cf["grid"]
		var cxz: Vector2 = WorldMapData.grid_to_xz(cg.x, cg.y)
		var cy: float = float(height_fn.call(cxz.x, cxz.y))
		_spawn_interactable(parent, InteractScript.ItemKind.CAMPFIRE, Vector3(cxz.x, cy, cxz.y), str(cf["id"]), str(cf["name"]))

	return result


static func _build_waterfall(parent: Node3D, height_fn: Callable, mat_rock: Material, mat_water: Material) -> void:
	var xz: Vector2 = WorldMapData.grid_to_xz(1.52, 2.38)
	var y: float = float(height_fn.call(xz.x, xz.y))
	var pos := Vector3(xz.x, y, xz.y)
	_add_box(parent, pos + Vector3(-4.0, 12.0, -10.0), Vector3(36.0, 34.0, 16.0), mat_rock, true)
	var sheet := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(18.0, 28.0)
	sheet.mesh = pm
	sheet.position = pos + Vector3(0.0, 13.0, -1.2)
	sheet.rotation_degrees = Vector3(84.0, 0.0, 0.0)
	sheet.material_override = mat_water
	parent.add_child(sheet)
	var pool := MeshInstance3D.new()
	var pmm := PlaneMesh.new()
	pmm.size = Vector2(32.0, 28.0)
	pool.mesh = pmm
	pool.position = pos + Vector3(0.0, 0.2, 12.0)
	pool.material_override = mat_water
	parent.add_child(pool)
	_add_label_3d(parent, pos + Vector3(0.0, 26.0, 0.0), "WATERFALL", Color(0.55, 0.90, 1.0))


static func _build_swamp_marsh(parent: Node3D, height_fn: Callable, mat_swamp: Material, mat_dead: Material) -> void:
	var offsets: Array[Vector2] = [Vector2(1.45, 8.45), Vector2(1.85, 8.85), Vector2(2.25, 8.65), Vector2(1.25, 9.10)]
	for ov: Vector2 in offsets:
		var xz: Vector2 = WorldMapData.grid_to_xz(ov.x, ov.y)
		var y: float = float(height_fn.call(xz.x, xz.y))
		var p := MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = Vector2(46.0, 38.0)
		p.mesh = pm
		p.position = Vector3(xz.x, y + 0.14, xz.y)
		p.material_override = mat_swamp
		parent.add_child(p)
		for ti in range(4):
			var a: float = float(ti) * 1.6
			_add_cyl(parent, Vector3(xz.x + cos(a) * 14.0, y + 4.0, xz.y + sin(a) * 12.0), 0.35, 8.5, mat_dead, Vector3(0.12, a, -0.10))
	var center_xz: Vector2 = WorldMapData.grid_to_xz(1.75, 8.65)
	_spawn_creature(parent, CreatureScript.CreatureType.JUNGLE_VIPER, Vector3(center_xz.x, float(height_fn.call(center_xz.x, center_xz.y)), center_xz.y))


static func _build_logging_village(parent: Node3D, height_fn: Callable, mat_wood: Material, mat_roof: Material) -> void:
	var base_xz: Vector2 = WorldMapData.grid_to_xz(2.68, 6.22)
	var cabin_offs: Array[Vector3] = [Vector3(-12.0, 0.0, -8.0), Vector3(11.0, 0.0, -4.0), Vector3(4.0, 0.0, 12.0)]
	for i in range(cabin_offs.size()):
		var cx: float = base_xz.x + cabin_offs[i].x
		var cz: float = base_xz.y + cabin_offs[i].z
		var cy: float = float(height_fn.call(cx, cz))
		_build_log_cabin(parent, Vector3(cx, cy, cz), float(i) * 32.0, mat_wood, mat_roof)
	var py: float = float(height_fn.call(base_xz.x - 1.0, base_xz.y + 1.0))
	for row in range(3):
		_add_cyl(parent, Vector3(base_xz.x - 1.0, py + 0.35 + float(row) * 0.55, base_xz.y + 1.0), 0.28, 4.8, mat_wood, Vector3(0.0, 0.3, PI * 0.5))
	_add_label_3d(parent, Vector3(base_xz.x, py + 8.5, base_xz.y), "ABANDONED LOGGING VILLAGE", Color(0.96, 0.84, 0.56))
	_spawn_interactable(parent, InteractScript.ItemKind.MEDKIT, Vector3(base_xz.x + 11.0, float(height_fn.call(base_xz.x + 11.0, base_xz.y + 3.0)), base_xz.y + 3.0), "", "Village Medkit")


static func _build_crashed_heli(parent: Node3D, height_fn: Callable, mat_hull: Material, mat_rust: Material) -> Node3D:
	var xz: Vector2 = WorldMapData.grid_to_xz(3.48, 8.05)
	var y: float = float(height_fn.call(xz.x, xz.y))
	var root := Node3D.new()
	root.position = Vector3(xz.x, y + 1.1, xz.y)
	root.rotation_degrees = Vector3(6.0, 28.0, -14.0)
	parent.add_child(root)
	_add_box(root, Vector3.ZERO, Vector3(2.8, 2.4, 6.2), _solid(Color(0.82, 0.84, 0.86), 0.35, 0.55), true)
	_add_box(root, Vector3(0.0, 0.3, 5.2), Vector3(0.85, 0.95, 5.2), mat_rust, true)
	_add_box(root, Vector3(0.0, 1.5, 0.0), Vector3(9.5, 0.16, 0.55), mat_hull, false, Vector3(0.0, 0.4, 0.0))
	_add_box(root, Vector3(0.0, 1.5, 0.0), Vector3(0.55, 0.16, 9.0), mat_hull, false, Vector3(0.0, 0.25, 0.0))
	var beacon := _add_cyl(root, Vector3(0.0, 1.35, 7.6), 0.22, 0.35, _solid(Color(1.0, 0.20, 0.15), 0.0, 0.2, Color(1.0, 0.18, 0.12), 4.5))
	_spawn_beacon_light(root, Vector3(0.0, 1.6, -1.6), Color(1.0, 0.45, 0.16), 16.0, 2.4)
	_add_label_3d(parent, Vector3(xz.x, y + 6.8, xz.y), "CRASHED RESCUE HELICOPTER", Color(1.0, 0.58, 0.36))
	return beacon


static func _build_rail_bridge(parent: Node3D, grid_pt: Vector2, length_m: float, yaw_deg: float, height_fn: Callable, mat_rust: Material, mat_steel: Material, label: String) -> void:
	var xz: Vector2 = WorldMapData.grid_to_xz(grid_pt.x, grid_pt.y)
	var y: float = float(height_fn.call(xz.x, xz.y)) + 2.8
	var root := Node3D.new()
	root.position = Vector3(xz.x, y, xz.y)
	root.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	parent.add_child(root)
	_add_box(root, Vector3(0.0, -0.35, 0.0), Vector3(5.2, 0.7, length_m), mat_steel, true)
	for sx: float in [-2.3, 2.3]:
		_add_box(root, Vector3(sx, 2.1, 0.0), Vector3(0.4, 0.4, length_m), mat_rust, false)
		for pz: float in [-length_m * 0.42, 0.0, length_m * 0.42]:
			_add_box(root, Vector3(sx, -5.0, pz), Vector3(0.9, 14.0, 0.9), mat_steel, true)
	_add_label_3d(parent, Vector3(xz.x, y + 6.2, xz.y), label.to_upper(), Color(0.88, 0.80, 0.65))


static func _build_ranger_outpost(parent: Node3D, height_fn: Callable, mat_wood: Material, mat_water: Material) -> void:
	var xz: Vector2 = WorldMapData.grid_to_xz(5.22, 3.45)
	var y: float = float(height_fn.call(xz.x, xz.y))
	_build_log_cabin(parent, Vector3(xz.x, y, xz.y), -18.0, mat_wood, _solid(Color(0.28, 0.36, 0.22), 0.0, 0.85))
	_add_label_3d(parent, Vector3(xz.x, y + 8.5, xz.y), "RANGER OUTPOST", Color(0.96, 0.86, 0.45))
	var pxz: Vector2 = WorldMapData.grid_to_xz(5.55, 3.92)
	var py: float = float(height_fn.call(pxz.x, pxz.y))
	var pond := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(36.0, 30.0)
	pond.mesh = pm
	pond.position = Vector3(pxz.x, py + 0.16, pxz.y)
	pond.material_override = mat_water
	parent.add_child(pond)
	_add_box(parent, Vector3(pxz.x - 10.0, py + 0.55, pxz.y - 6.0), Vector3(12.0, 0.35, 3.6), mat_wood, true, Vector3(0.0, -0.55, 0.0))


static func _build_watchtower(parent: Node3D, height_fn: Callable, mat_wood: Material, mat_rust: Material) -> void:
	var xz: Vector2 = WorldMapData.grid_to_xz(6.48, 4.42)
	var y: float = float(height_fn.call(xz.x, xz.y))
	var pos := Vector3(xz.x, y, xz.y)
	_add_pad(parent, pos, Vector3(12.0, 14.0, 12.0), mat_wood)
	for lx: float in [-2.6, 2.6]:
		for lz: float in [-2.6, 2.6]:
			_add_box(parent, pos + Vector3(lx, 6.5, lz), Vector3(0.55, 13.5, 0.55), mat_wood, true)
	_add_box(parent, pos + Vector3(0.0, 11.2, 0.0), Vector3(7.0, 0.55, 7.0), mat_wood, true)
	_add_box(parent, pos + Vector3(0.0, 14.8, 0.0), Vector3(7.6, 0.6, 7.6), mat_rust, false)
	for rx: float in [-3.1, 3.1]:
		_add_box(parent, pos + Vector3(rx, 12.2, 0.0), Vector3(0.3, 1.4, 6.4), mat_wood, false)
	_spawn_beacon_light(parent, pos + Vector3(0.0, 13.6, 0.0), Color(1.0, 0.78, 0.36), 24.0, 2.6)
	_add_label_3d(parent, pos + Vector3(0.0, 17.5, 0.0), "WATCHTOWER", Color(1.0, 0.85, 0.42))


static func _build_log_cabin(parent: Node3D, pos: Vector3, yaw_deg: float, mat_wood: Material, mat_roof: Material) -> void:
	var root := Node3D.new()
	root.position = pos
	root.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	parent.add_child(root)
	_add_box(root, Vector3(0.0, -4.0, 0.0), Vector3(8.4, 8.0, 6.8), mat_wood, true)
	_add_box(root, Vector3(0.0, 2.1, 0.0), Vector3(8.0, 4.2, 6.4), mat_wood, true)
	_add_box(root, Vector3(0.0, 4.6, 0.0), Vector3(9.2, 1.1, 7.4), mat_roof, false)


static func _build_portal_arch(parent: Node3D, pos: Vector3, yaw_deg: float, zone_id: String, label: String, mat_arch: Material, mat_trim: Material) -> void:
	var root := Node3D.new()
	root.position = pos
	root.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	parent.add_child(root)
	_add_box(root, Vector3(-2.6, 2.4, 0.0), Vector3(1.6, 5.2, 2.4), mat_arch, true)
	_add_box(root, Vector3(2.6, 2.4, 0.0), Vector3(1.6, 5.2, 2.4), mat_arch, true)
	_add_box(root, Vector3(0.0, 4.8, 0.0), Vector3(7.2, 1.6, 2.6), mat_trim, true)
	_spawn_interactable(root, InteractScript.ItemKind.PORTAL_ENTER, Vector3(0.0, 0.0, 0.0), zone_id, label)
	_add_label_3d(parent, pos + Vector3(0.0, 7.4, 0.0), label, Color(1.0, 0.88, 0.42))


static func _build_terrain_ribbon(parent: Node3D, grid_pts: PackedVector2Array, width_m: float, y_offset: float, mat: Material, height_fn: Callable, double_sided: bool) -> void:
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
			if double_sided:
				var avg_y: float = (v0.y + v1.y + v2.y + v3.y) * 0.25 + 0.55
				v0.y = avg_y; v1.y = avg_y; v2.y = avg_y; v3.y = avg_y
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
			var py: float = float(height_fn.call(p.x, p.y)) + 0.12
			if has_glb:
				var inst: Node3D = _spawn_glb(parent, rail_path, Vector3(p.x, py, p.y), rad_to_deg(yaw))
				if inst:
					inst.scale = Vector3(1.0, 1.0, 1.9)
			else:
				_add_box(parent, Vector3(p.x, py, p.y), Vector3(1.8, 0.16, 15.0), steel_mat, false, Vector3(0.0, yaw, 0.0))


static func _add_pad(parent: Node3D, pos: Vector3, sz: Vector3, mat: Material) -> void:
	_add_box(parent, Vector3(pos.x, pos.y - sz.y * 0.5 + 0.05, pos.z), sz, mat, true)


static func _add_box(parent: Node3D, pos: Vector3, sz: Vector3, mat: Material, with_col: bool = false, rot: Vector3 = Vector3.ZERO) -> Node3D:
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


static func _add_cyl(parent: Node3D, pos: Vector3, radius: float, height: float, mat: Material, rot: Vector3 = Vector3.ZERO) -> Node3D:
	var m := MeshInstance3D.new()
	m.position = pos
	m.rotation = rot
	var cm := CylinderMesh.new()
	cm.top_radius = radius
	cm.bottom_radius = radius
	cm.height = height
	m.mesh = cm
	m.material_override = mat
	parent.add_child(m)
	return m


static func _add_label_3d(parent: Node3D, pos: Vector3, txt: String, col: Color) -> void:
	var lbl := Label3D.new()
	lbl.text = txt
	lbl.position = pos
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.font_size = 56
	lbl.pixel_size = 0.045
	lbl.modulate = col
	lbl.outline_modulate = Color(0.0, 0.0, 0.0, 0.92)
	lbl.outline_size = 10
	lbl.visibility_range_end = 260.0
	parent.add_child(lbl)


static func _spawn_beacon_light(parent: Node3D, pos: Vector3, col: Color, rng_m: float, energy: float) -> void:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = col
	l.omni_range = rng_m
	l.light_energy = energy
	parent.add_child(l)


static func _spawn_glb(parent: Node3D, path: String, pos: Vector3, yaw_deg: float) -> Node3D:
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
	parent.add_child(inst)
	return inst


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
