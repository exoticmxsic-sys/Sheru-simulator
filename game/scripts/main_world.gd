extends Node3D

const KabirScript := preload("res://scripts/player_kabir.gd")
const HudScript := preload("res://scripts/touch_hud.gd")
const WeatherRigScript := preload("res://scripts/weather_rig.gd")
const WorldMapData := preload("res://scripts/world_map_data.gd")
const WorldLandmarks := preload("res://scripts/world_landmarks.gd")
const UndergroundNetwork := preload("res://scripts/underground_network.gd")

var _world_env: WorldEnvironment
var _sun_light: DirectionalLight3D
var _terrain_group: Node3D
var _mountains_ring: Node3D
var _env_props: Node3D
var _landmarks_group: Node3D
var _tunnel_complex: Node3D
var _weather_rig: Node3D
var _player: CharacterBody3D
var _hud: CanvasLayer

var _terrain_mesh: MeshInstance3D = null
var _terrain_body: StaticBody3D = null
var _height_grid: PackedFloat32Array = PackedFloat32Array()
var _grid_res: int = 201
var _world_size: float = WorldMapData.WORLD_SIZE

var _surface_portal_spawns: Dictionary = {}
var _ug_portal_spawns: Dictionary = {}
var _beacon_nodes: Array = []
var _fan_nodes: Array = []
var _portal_cooldown: float = 0.0
var _zone_scan_timer: float = 0.0


func _ready() -> void:
	GameManager.register_world(self)
	_setup_lighting_and_groups()

	_player = CharacterBody3D.new()
	_player.name = "Kabir"
	_player.set_script(KabirScript)
	add_child(_player)

	_hud = CanvasLayer.new()
	_hud.name = "TouchHUD"
	_hud.set_script(HudScript)
	add_child(_hud)
	_hud.bind_player(_player)

	_build_unified_world()
	# Launch Sector 7 Story Intro once at boot (skippable anytime!)
	GameManager.request_story_replay()


func _setup_lighting_and_groups() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.04
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.46, 0.52, 0.58)
	env.ambient_light_energy = 0.46
	env.glow_enabled = true
	env.glow_intensity = 0.48
	env.glow_bloom = 0.16
	env.fog_enabled = true
	env.fog_aerial_perspective = 0.35

	_world_env = WorldEnvironment.new()
	_world_env.name = "WorldEnvironment"
	_world_env.environment = env
	add_child(_world_env)

	_sun_light = DirectionalLight3D.new()
	_sun_light.name = "SunLight"
	_sun_light.shadow_enabled = true
	_sun_light.directional_shadow_max_distance = 115.0
	_sun_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	add_child(_sun_light)

	_terrain_group = Node3D.new()
	_terrain_group.name = "TerrainGroup"
	add_child(_terrain_group)

	_mountains_ring = Node3D.new()
	_mountains_ring.name = "DistantMountainsRing"
	add_child(_mountains_ring)

	_env_props = Node3D.new()
	_env_props.name = "EnvironmentProps"
	add_child(_env_props)

	_landmarks_group = Node3D.new()
	_landmarks_group.name = "BlueprintLandmarks"
	add_child(_landmarks_group)

	_tunnel_complex = Node3D.new()
	_tunnel_complex.name = "UndergroundNetwork"
	add_child(_tunnel_complex)

	_weather_rig = Node3D.new()
	_weather_rig.name = "WeatherRig"
	_weather_rig.set_script(WeatherRigScript)
	add_child(_weather_rig)
	_weather_rig.setup(_world_env, _sun_light)


func _build_unified_world() -> void:
	_set_tunnel_interior_state(false)
	_load_exact_heightmap()

	var terr_glb: String = "res://assets_generated/terrain/servier_2km_terrain.glb"
	var terr_inst: Node3D = _spawn_glb(terr_glb, Vector3.ZERO, 0.0, _terrain_group)
	if terr_inst:
		_terrain_mesh = _find_first_mesh(terr_inst)
		if _terrain_mesh:
			_terrain_mesh.material_override = _build_unified_splat_mat()
			_terrain_mesh.create_trimesh_collision()
			_terrain_body = _find_first_static_body(_terrain_mesh)
			if _terrain_body:
				_terrain_body.collision_layer = 1
	else:
		# Failsafe flat earth base (never green!)
		var fb_mat := StandardMaterial3D.new()
		fb_mat.albedo_color = Color(0.28, 0.25, 0.20)
		fb_mat.roughness = 0.92
		_terrain_body = _spawn_static_box(Vector3(1000.0, -0.5, 1000.0), Vector3(2000.0, 1.0, 2000.0), fb_mat, _terrain_group)

	_spawn_distant_mountains()

	var lm_res: Dictionary = WorldLandmarks.build_surface_blueprint(_landmarks_group, Callable(self, "_sample_terrain_y"))
	_surface_portal_spawns = lm_res.get("portals", {})
	_beacon_nodes = lm_res.get("beacon_nodes", [])
	_fan_nodes = lm_res.get("fan_nodes", [])

	var ug_res: Dictionary = UndergroundNetwork.build_network(_tunnel_complex)
	_ug_portal_spawns = ug_res.get("spawns", {})
	_tunnel_complex.visible = false

	_spawn_dense_evergreen_forest()
	_spawn_rocks_and_grass()

	move_player_to_zone_surface("Z1")
	var z2_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z2")
	GameManager.set_waypoint(z2_xz, "Z2: Central Mega Subway Hub")
	if _hud:
		_hud.set_tunnel_target(z2_xz)


func _load_exact_heightmap() -> void:
	var hm_path: String = "res://assets_generated/terrain/servier_2km_heightmap.json"
	if not FileAccess.file_exists(hm_path):
		return
	var txt: String = FileAccess.get_file_as_string(hm_path)
	var parsed = JSON.parse_string(txt)
	if not (parsed is Dictionary):
		return
	var d: Dictionary = parsed
	_world_size = float(d.get("world_size", WorldMapData.WORLD_SIZE))
	_grid_res = int(d.get("resolution", 201))
	var arr: Array = d.get("heights", [])
	_height_grid = PackedFloat32Array()
	_height_grid.resize(arr.size())
	for i in range(arr.size()):
		_height_grid[i] = float(arr[i])


func _sample_terrain_y(wx: float, wz: float) -> float:
	if _height_grid.is_empty() or _grid_res < 2:
		return 10.0
	var fx: float = clampf(wx / maxf(1.0, _world_size), 0.0, 1.0) * float(_grid_res - 1)
	var fz: float = clampf(wz / maxf(1.0, _world_size), 0.0, 1.0) * float(_grid_res - 1)
	var x0: int = clampi(int(floor(fx)), 0, _grid_res - 2)
	var z0: int = clampi(int(floor(fz)), 0, _grid_res - 2)
	var tx: float = fx - float(x0)
	var tz: float = fz - float(z0)
	var h00: float = _height_grid[z0 * _grid_res + x0]
	var h10: float = _height_grid[z0 * _grid_res + x0 + 1]
	var h01: float = _height_grid[(z0 + 1) * _grid_res + x0]
	var h11: float = _height_grid[(z0 + 1) * _grid_res + x0 + 1]
	return lerpf(lerpf(h00, h10, tx), lerpf(h01, h11, tx), tz)


func _build_unified_splat_mat() -> Material:
	var sh_path: String = "res://shaders/terrain_splat4.gdshader"
	if not ResourceLoader.exists(sh_path):
		var fb := StandardMaterial3D.new()
		fb.albedo_color = Color(0.28, 0.26, 0.20)
		fb.roughness = 0.90
		return fb
	var sm := ShaderMaterial.new()
	sm.shader = load(sh_path)
	sm.set_shader_parameter("terrain_size", Vector2(_world_size, _world_size))
	var base: String = "res://assets_generated/terrain/"
	if ResourceLoader.exists(base + "servier_2km_splatmap.png"):
		sm.set_shader_parameter("splatmap", load(base + "servier_2km_splatmap.png"))
	var stems := PackedStringArray(["forest_earth", "slate_rock", "dirt_trail", "wet_mud"])
	for i in range(4):
		var st: String = stems[i]
		if ResourceLoader.exists(base + st + "_albedo.png"):
			sm.set_shader_parameter("tex_%d" % i, load(base + st + "_albedo.png"))
		if ResourceLoader.exists(base + st + "_normal.png"):
			sm.set_shader_parameter("norm_%d" % i, load(base + st + "_normal.png"))
	sm.set_shader_parameter("tile_repeats", Vector4(170.0, 120.0, 150.0, 140.0))
	return sm


func _spawn_distant_mountains() -> void:
	var mt_path: String = "res://assets/02_trees_rocks_mountains/distant_mountains/BackgroundMountainsGrassy.glb"
	if not ResourceLoader.exists(mt_path):
		mt_path = "res://assets/02_trees_rocks_mountains/distant_mountains/BackgroundMountainsSnowy.glb"
	if not ResourceLoader.exists(mt_path):
		return
	var cx: float = _world_size * 0.5
	var cz: float = _world_size * 0.5
	var dark_slate := StandardMaterial3D.new()
	dark_slate.albedo_color = Color(0.22, 0.25, 0.27)
	dark_slate.roughness = 0.94
	var ring_offsets: Array = [
		[Vector3(cx, -24.0, -560.0), 0.0],
		[Vector3(cx, -24.0, _world_size + 560.0), 180.0],
		[Vector3(_world_size + 560.0, -24.0, cz), -90.0],
		[Vector3(-560.0, -24.0, cz), 90.0],
	]
	for entry_var in ring_offsets:
		var entry: Array = entry_var
		var pos: Vector3 = entry[0]
		var rot_y: float = float(entry[1])
		var mt: Node3D = _spawn_glb(mt_path, pos, rot_y, _mountains_ring)
		if mt:
			mt.scale = Vector3(2.2, 1.9, 2.2)
			_override_mountain_recursive(mt, dark_slate)


func _override_mountain_recursive(node: Node, mat: Material) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.material_override = mat
	for ch in node.get_children():
		_override_mountain_recursive(ch, mat)


func _spawn_dense_evergreen_forest() -> void:
	# Dense misty Pacific Northwest pines & spruces matching the BTS video!
	var tree_names: Array[String] = [
		"Spruce_Menu_Colorado",
		"BiggerPine_Menu_Colorado",
		"BigPine_Menu_Colorado",
		"BigPine_Menu_Arkansas",
		"ForestPine",
		"Juniper",
	]
	var proto_meshes: Array[Mesh] = []
	for tn: String in tree_names:
		var m: Mesh = _extract_glb_mesh("res://assets/02_trees_rocks_mountains/trees/%s.glb" % tn)
		if m:
			proto_meshes.append(m)
	if proto_meshes.is_empty():
		return

	var rng := RandomNumberGenerator.new()
	rng.seed = 7711
	var per_proto: Array[Array] = []
	for _i in range(proto_meshes.size()):
		per_proto.append([])

	var total_target: int = 2500
	var placed: int = 0
	var tries: int = 0
	var q_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z6")
	var sw_xz: Vector2 = WorldMapData.grid_to_xz(1.35, 8.88)
	while placed < total_target and tries < total_target * 4:
		tries += 1
		var wx: float = rng.randf_range(30.0, _world_size - 30.0)
		var wz: float = rng.randf_range(30.0, _world_size - 30.0)
		var pxz := Vector2(wx, wz)
		if not WorldMapData.is_clear_for_tree(pxz):
			continue
		# Keep quarry interior sparse
		if pxz.distance_to(q_xz) < 96.0:
			continue
		var wy: float = _sample_terrain_y(wx, wz)
		if wy > 64.0:
			continue
		# Slightly sparser trees right in middle of swamp marsh
		if pxz.distance_to(sw_xz) < 88.0 and rng.randf() < 0.65:
			continue
		var rot_y: float = rng.randf() * TAU
		var ws: float = rng.randf_range(0.88, 1.55)
		var hs: float = rng.randf_range(0.95, 1.85)
		var pidx: int = rng.randi() % proto_meshes.size()
		per_proto[pidx].append(Transform3D(Basis(Vector3.UP, rot_y).scaled(Vector3(ws, hs, ws)), Vector3(wx, wy, wz)))
		placed += 1

	for p_i in range(proto_meshes.size()):
		var list_xf: Array = per_proto[p_i]
		if list_xf.is_empty():
			continue
		var mmi := MultiMeshInstance3D.new()
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = proto_meshes[p_i]
		mm.instance_count = list_xf.size()
		for k in range(list_xf.size()):
			var xf: Transform3D = list_xf[k]
			mm.set_instance_transform(k, xf)
		mmi.multimesh = mm
		# Big mobile FPS boost: no distant tree shadow pass + clean visibility cutoff inside fog!
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mmi.visibility_range_end = 460.0
		_env_props.add_child(mmi)


func _spawn_rocks_and_grass() -> void:
	var pool: Array[String] = [
		"MountainRock0_Mossy",
		"MountainRock2_Mossy",
		"MountainRock4_Mossy",
		"MountainRock0_Grey",
		"MountainRock2_Grey",
		"MountainRock7_Grey",
		"MountainRock10",
	]
	var rng := RandomNumberGenerator.new()
	rng.seed = 4207
	for _r in range(90):
		var rx: float = rng.randf_range(40.0, _world_size - 40.0)
		var rz: float = rng.randf_range(40.0, _world_size - 40.0)
		if not WorldMapData.is_clear_for_tree(Vector2(rx, rz)):
			continue
		var rname: String = pool[rng.randi() % pool.size()]
		var r_inst: Node3D = _spawn_glb("res://assets/02_trees_rocks_mountains/rocks/%s.glb" % rname, Vector3(rx, _sample_terrain_y(rx, rz), rz), rng.randf_range(0.0, 360.0), _env_props)
		if r_inst:
			r_inst.scale = Vector3.ONE * rng.randf_range(0.95, 2.3)
			_apply_prop_perf_recursive(r_inst, 280.0)

	# Muted natural dry grass tufts around Z1 Start Tunnel (zero neon green!)
	var g_tex_path: String = "res://assets/01_map_terrain/grass_and_foliage/GrassFrond01AlbedoAlpha_1.png"
	if not ResourceLoader.exists(g_tex_path):
		g_tex_path = "res://assets/01_map_terrain/grass_and_foliage/Grass01a_AlbedoTransparency.png"
	if not ResourceLoader.exists(g_tex_path):
		return
	var z1_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z1")
	var grass_mesh: ArrayMesh = _make_crossed_grass_mesh(g_tex_path)
	var mmi := MultiMeshInstance3D.new()
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = grass_mesh
	mm.instance_count = 750
	for i in range(750):
		var ang: float = rng.randf() * TAU
		var d: float = sqrt(rng.randf()) * 95.0
		var gx: float = clampf(z1_xz.x + cos(ang) * d, 20.0, _world_size - 20.0)
		var gz: float = clampf(z1_xz.y + sin(ang) * d, 20.0, _world_size - 20.0)
		var sc_g: float = rng.randf_range(0.68, 1.25)
		mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(sc_g, sc_g, sc_g)), Vector3(gx, _sample_terrain_y(gx, gz), gz)))
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.visibility_range_end = 120.0
	_env_props.add_child(mmi)


func _apply_prop_perf_recursive(node: Node, max_dist: float) -> void:
	if node is GeometryInstance3D:
		var gi := node as GeometryInstance3D
		gi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		gi.visibility_range_end = max_dist
	for ch in node.get_children():
		_apply_prop_perf_recursive(ch, max_dist)


func _make_crossed_grass_mesh(tex_path: String) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var w: float = 0.52
	var h: float = 0.72
	for ang: float in [0.0, PI * 0.5]:
		var ca: float = cos(ang)
		var sa: float = sin(ang)
		var p0 := Vector3(-w * ca, 0.0, -w * sa)
		var p1 := Vector3(w * ca, 0.0, w * sa)
		var p2 := Vector3(w * ca, h, w * sa)
		var p3 := Vector3(-w * ca, h, -w * sa)
		st.set_uv(Vector2(0, 1)); st.add_vertex(p0)
		st.set_uv(Vector2(1, 1)); st.add_vertex(p1)
		st.set_uv(Vector2(1, 0)); st.add_vertex(p2)
		st.set_uv(Vector2(0, 1)); st.add_vertex(p0)
		st.set_uv(Vector2(1, 0)); st.add_vertex(p2)
		st.set_uv(Vector2(0, 0)); st.add_vertex(p3)
	st.generate_normals()
	var mesh: ArrayMesh = st.commit()
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/grass_sway.gdshader")
	mat.set_shader_parameter("grass_tex", load(tex_path))
	mat.set_shader_parameter("tint_color", Color(0.56, 0.54, 0.40))
	mesh.surface_set_material(0, mat)
	return mesh


func move_player_to_zone_surface(zone_id: String) -> void:
	_portal_cooldown = 1.0
	_set_tunnel_interior_state(false)
	var z: Dictionary = WorldMapData.get_zone(zone_id)
	var xz: Vector2 = WorldMapData.get_zone_surface_xz(zone_id)
	var spawn_pt: Vector3
	if _surface_portal_spawns.has(zone_id):
		spawn_pt = _surface_portal_spawns[zone_id]
	else:
		spawn_pt = Vector3(xz.x, _sample_terrain_y(xz.x, xz.y) + 1.2, xz.y + 8.0)

	if _player:
		_player.checkpoint_pos = spawn_pt
		_player.global_position = spawn_pt
		_player.velocity = Vector3.ZERO
	GameManager.set_zone(str(z.get("name", zone_id)), zone_id)
	GameManager.set_grid_cell(WorldMapData.xz_to_grid_label(Vector2(spawn_pt.x, spawn_pt.z)))


func move_player_to_surface_xz(xz: Vector2, label: String) -> void:
	_portal_cooldown = 1.0
	_set_tunnel_interior_state(false)
	var sy: float = _sample_terrain_y(xz.x, xz.y)
	var spawn_pt := Vector3(xz.x, sy + 1.5, xz.y + 10.0)
	if _player:
		_player.checkpoint_pos = spawn_pt
		_player.global_position = spawn_pt
		_player.velocity = Vector3.ZERO
	GameManager.set_zone(label, "")
	GameManager.set_grid_cell(WorldMapData.xz_to_grid_label(Vector2(spawn_pt.x, spawn_pt.z)))


func enter_underground_zone(zone_id: String) -> void:
	if _portal_cooldown > 0.0 or not _ug_portal_spawns.has(zone_id):
		return
	_portal_cooldown = 1.0
	_set_tunnel_interior_state(true)
	var dest: Vector3 = _ug_portal_spawns[zone_id]
	if _player:
		_player.global_position = dest
		_player.velocity = Vector3.ZERO
	var z: Dictionary = WorldMapData.get_zone(zone_id)
	GameManager.set_zone(str(z.get("name", zone_id)) + " (Underground)", zone_id)
	GameManager.emit_signal("status_message", "Entered Underground: " + str(z.get("short", zone_id)))


func exit_underground_to_surface(zone_id: String) -> void:
	if _portal_cooldown > 0.0:
		return
	move_player_to_zone_surface(zone_id)
	var z: Dictionary = WorldMapData.get_zone(zone_id)
	GameManager.emit_signal("status_message", "Emerged at Surface: " + str(z.get("short", zone_id)))


func move_player_to_tunnel_portal() -> void:
	move_player_to_zone_surface("Z2")


func _process(delta: float) -> void:
	if _portal_cooldown > 0.0:
		_portal_cooldown -= delta

	for fn_var in _fan_nodes:
		var fn: Node3D = fn_var as Node3D
		if fn:
			fn.rotation.z += delta * 2.2

	if not _beacon_nodes.is_empty():
		var pulse_on: bool = sin(float(Time.get_ticks_msec()) * 0.006) > 0.15
		for bn_var in _beacon_nodes:
			var bn: Node3D = bn_var as Node3D
			if bn:
				bn.visible = pulse_on

	_zone_scan_timer -= delta
	if _zone_scan_timer <= 0.0:
		_zone_scan_timer = 0.40
		if _player and not GameManager.inside_tunnel:
			var p: Vector3 = _player.global_position
			if p.x < 10.0 or p.x > _world_size - 10.0 or p.z < 10.0 or p.z > _world_size - 10.0:
				_player.global_position = Vector3(
					clampf(p.x, 14.0, _world_size - 14.0),
					p.y,
					clampf(p.z, 14.0, _world_size - 14.0)
				)
			var pxz := Vector2(_player.global_position.x, _player.global_position.z)
			GameManager.set_grid_cell(WorldMapData.xz_to_grid_label(pxz))
			var near_z: Dictionary = WorldMapData.find_nearest_zone(pxz, 115.0)
			if not near_z.is_empty():
				GameManager.set_zone(str(near_z["name"]), str(near_z["id"]))


func _set_tunnel_interior_state(inside: bool) -> void:
	GameManager.inside_tunnel = inside
	if _terrain_body:
		_terrain_body.collision_layer = 0 if inside else 1
	if _terrain_group:
		_terrain_group.visible = not inside
	if _mountains_ring:
		_mountains_ring.visible = not inside
	if _env_props:
		_env_props.visible = not inside
	if _landmarks_group:
		_landmarks_group.visible = not inside
	if _tunnel_complex:
		_tunnel_complex.visible = inside
	if inside and _player and _player.light_mode == _player.LightMode.OFF:
		_player.set_light_mode(_player.LightMode.FLASHLIGHT)
	GameManager.emit_signal("stats_changed")


func _find_first_mesh(node: Node) -> MeshInstance3D:
	if node is MeshInstance3D:
		return node
	for ch in node.get_children():
		var res: MeshInstance3D = _find_first_mesh(ch)
		if res:
			return res
	return null


func _find_first_static_body(node: Node) -> StaticBody3D:
	if node is StaticBody3D:
		return node
	for ch in node.get_children():
		var res: StaticBody3D = _find_first_static_body(ch)
		if res:
			return res
	return null


func _extract_glb_mesh(path: String) -> Mesh:
	if not ResourceLoader.exists(path):
		return null
	var ps: PackedScene = load(path) as PackedScene
	if not ps:
		return null
	var tmp: Node = ps.instantiate()
	var mi: MeshInstance3D = _find_first_mesh(tmp)
	var mesh: Mesh = mi.mesh if mi else null
	tmp.queue_free()
	return mesh


func _spawn_static_box(pos: Vector3, sz: Vector3, mat: Material, parent: Node = self) -> StaticBody3D:
	var sb := StaticBody3D.new()
	sb.position = pos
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


func _spawn_glb(path: String, pos: Vector3, rot_y_deg: float = 0.0, parent: Node = self) -> Node3D:
	if not ResourceLoader.exists(path):
		return null
	var packed: PackedScene = load(path) as PackedScene
	if not packed:
		return null
	var inst: Node3D = packed.instantiate() as Node3D
	if not inst:
		return null
	inst.position = pos
	inst.rotation_degrees = Vector3(0.0, rot_y_deg, 0.0)
	parent.add_child(inst)
	return inst
