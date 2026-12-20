extends Node3D

const KabirScript := preload("res://scripts/player_kabir.gd")
const HudScript := preload("res://scripts/touch_hud.gd")
const WeatherRigScript := preload("res://scripts/weather_rig.gd")
const WorldMapData := preload("res://scripts/world_map_data.gd")
const WorldLandmarks := preload("res://scripts/world_landmarks.gd")
const UndergroundNetwork := preload("res://scripts/underground_network.gd")

const BIOME_TERRAINS := [
	"ColoradoTerrain",
	"AlaskaTerrain",
	"ArizonaTerrain",
]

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
var _grid_res: int = 0
var _raw_terrain_size: Vector3 = Vector3(1000.0, 500.0, 1000.0)
var _terrain_scale: Vector3 = Vector3(2.0, 1.0, 2.0)
var _world_size: Vector3 = Vector3(WorldMapData.WORLD_SIZE, 500.0, WorldMapData.WORLD_SIZE)

var _surface_portal_spawns: Dictionary = {}
var _ug_portal_spawns: Dictionary = {}
var _beacon_nodes: Array = []
var _drill_node: Node3D = null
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

	GameManager.biome_changed.connect(_on_biome_changed)
	GameManager.weather_changed.connect(_on_weather_changed)

	_load_biome(GameManager.current_biome, true)
	_weather_rig.apply_state(GameManager.current_biome, GameManager.current_weather)


func _setup_lighting_and_groups() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.05
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.55, 0.62, 0.72)
	env.ambient_light_energy = 0.45
	env.glow_enabled = true
	env.glow_intensity = 0.55
	env.glow_bloom = 0.2
	env.fog_enabled = true
	env.fog_aerial_perspective = 0.30

	_world_env = WorldEnvironment.new()
	_world_env.name = "WorldEnvironment"
	_world_env.environment = env
	add_child(_world_env)

	_sun_light = DirectionalLight3D.new()
	_sun_light.name = "SunLight"
	_sun_light.shadow_enabled = true
	_sun_light.directional_shadow_max_distance = 190.0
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


func _clear_children(node: Node) -> void:
	for ch in node.get_children():
		node.remove_child(ch)
		ch.queue_free()


func _on_biome_changed(idx: int) -> void:
	_load_biome(idx, false)
	_weather_rig.apply_state(idx, GameManager.current_weather)


func _on_weather_changed(w_idx: int) -> void:
	_weather_rig.apply_state(GameManager.current_biome, w_idx)


func _load_biome(biome_idx: int, initial_boot: bool) -> void:
	_set_tunnel_interior_state(false)
	_clear_children(_terrain_group)
	_clear_children(_mountains_ring)
	_clear_children(_env_props)
	_clear_children(_landmarks_group)
	_clear_children(_tunnel_complex)
	_beacon_nodes.clear()
	_drill_node = null

	var tname: String = BIOME_TERRAINS[biome_idx % BIOME_TERRAINS.size()]
	var base: String = "res://assets/01_map_terrain/terrains/%s/%s" % [tname, tname]
	var info: Dictionary = _read_json(base + "_terrain_info.json")
	if info.has("world_size_meters"):
		var ws: Array = info["world_size_meters"]
		_raw_terrain_size = Vector3(float(ws[0]), float(ws[1]), float(ws[2]))
	else:
		_raw_terrain_size = Vector3(1000.0, 500.0, 1000.0)
	_grid_res = int(info.get("resolution", 129))

	var sx_factor: float = WorldMapData.WORLD_SIZE / maxf(1.0, _raw_terrain_size.x)
	var sz_factor: float = WorldMapData.WORLD_SIZE / maxf(1.0, _raw_terrain_size.z)
	_terrain_scale = Vector3(sx_factor, 1.0, sz_factor)
	_world_size = Vector3(WorldMapData.WORLD_SIZE, _raw_terrain_size.y, WorldMapData.WORLD_SIZE)

	var terr_inst: Node3D = _spawn_glb(base + "_mesh.glb", Vector3.ZERO, 0.0, _terrain_group)
	if terr_inst:
		terr_inst.scale = _terrain_scale
		_terrain_mesh = _find_first_mesh(terr_inst)
		if _terrain_mesh:
			_terrain_mesh.material_override = _build_terrain_splat_mat(tname, info)
			_terrain_mesh.create_trimesh_collision()
			_terrain_body = _find_first_static_body(_terrain_mesh)
			if _terrain_body:
				_terrain_body.collision_layer = 1
			_build_height_cache(_terrain_mesh.mesh, _terrain_scale)
		else:
			_height_grid = PackedFloat32Array()
	else:
		var fb_mat: StandardMaterial3D = _make_pbr_mat("jungle_earth", 0.0, 0.9, 60.0)
		_terrain_body = _spawn_static_box(Vector3(1000.0, -0.5, 1000.0), Vector3(2000.0, 1.0, 2000.0), fb_mat, _terrain_group)
		_height_grid = PackedFloat32Array()

	var bg_inst: Node3D = _spawn_glb("res://assets/01_map_terrain/terrains/BackgroundTerrain/BackgroundTerrain_mesh.glb", Vector3(-3000.0, -42.0, -3000.0), 0.0, _terrain_group)
	if bg_inst:
		var bgm: MeshInstance3D = _find_first_mesh(bg_inst)
		if bgm:
			bgm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			bgm.material_override = _make_biome_bg_mat(biome_idx)

	_spawn_distant_mountains(biome_idx)

	var lm_res: Dictionary = WorldLandmarks.build_surface_blueprint(_landmarks_group, Callable(self, "_sample_terrain_y"), biome_idx)
	_surface_portal_spawns = lm_res.get("portals", {})
	_beacon_nodes = lm_res.get("beacon_nodes", [])
	_drill_node = lm_res.get("drill_node", null)

	var ug_res: Dictionary = UndergroundNetwork.build_network(_tunnel_complex)
	_ug_portal_spawns = ug_res.get("spawns", {})
	_tunnel_complex.visible = false

	var z1_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z1")
	_spawn_trees_multimesh(base + "_trees.json", biome_idx)
	_spawn_rocks_and_grass(biome_idx, z1_xz)
	_load_custom_recovered_assets()

	var target_zone: String = "Z1" if initial_boot else GameManager.current_zone_id
	move_player_to_zone_surface(target_zone)
	if initial_boot:
		var z2_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z2")
		GameManager.set_waypoint(z2_xz, "Z2: Central Mega Subway Hub")
		if _hud:
			_hud.set_tunnel_target(z2_xz)


func move_player_to_zone_surface(zone_id: String) -> void:
	_portal_cooldown = 1.0
	_set_tunnel_interior_state(false)
	var z: Dictionary = WorldMapData.get_zone(zone_id)
	var xz: Vector2 = WorldMapData.get_zone_surface_xz(zone_id)
	var spawn_pt: Vector3
	if _surface_portal_spawns.has(zone_id):
		spawn_pt = _surface_portal_spawns[zone_id]
	else:
		spawn_pt = Vector3(xz.x, _sample_terrain_y(xz.x, xz.y) + 1.0, xz.y + 8.0)

	if _player:
		_player.checkpoint_pos = spawn_pt
		_player.global_position = spawn_pt
		_player.velocity = Vector3.ZERO
	GameManager.set_zone(str(z.get("name", zone_id)), zone_id)
	GameManager.set_grid_cell(WorldMapData.xz_to_grid_label(Vector2(spawn_pt.x, spawn_pt.z)))


func enter_underground_zone(zone_id: String) -> void:
	if _portal_cooldown > 0.0:
		return
	if not _ug_portal_spawns.has(zone_id):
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

	if _drill_node:
		_drill_node.rotation.z += delta * 1.45

	if not _beacon_nodes.is_empty():
		var pulse_on: bool = sin(float(Time.get_ticks_msec()) * 0.006) > 0.15
		for bn_var in _beacon_nodes:
			var bn: Node3D = bn_var as Node3D
			if bn:
				bn.visible = pulse_on

	_zone_scan_timer -= delta
	if _zone_scan_timer <= 0.0:
		_zone_scan_timer = 0.35
		if _player and not GameManager.inside_tunnel:
			var p: Vector3 = _player.global_position
			if p.x < 8.0 or p.x > WorldMapData.WORLD_SIZE - 8.0 or p.z < 8.0 or p.z > WorldMapData.WORLD_SIZE - 8.0:
				_player.global_position = Vector3(
					clampf(p.x, 12.0, WorldMapData.WORLD_SIZE - 12.0),
					p.y,
					clampf(p.z, 12.0, WorldMapData.WORLD_SIZE - 12.0)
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


func _read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var txt: String = FileAccess.get_file_as_string(path)
	var parsed = JSON.parse_string(txt)
	if parsed is Dictionary:
		return parsed
	return {}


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


func _build_height_cache(mesh: Mesh, sc: Vector3) -> void:
	if not mesh or mesh.get_surface_count() == 0:
		return
	var arrays: Array = mesh.surface_get_arrays(0)
	if arrays.size() <= Mesh.ARRAY_VERTEX:
		return
	var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var res: int = maxi(2, _grid_res)
	_height_grid = PackedFloat32Array()
	_height_grid.resize(res * res)
	_height_grid.fill(0.0)
	var counts := PackedInt32Array()
	counts.resize(res * res)
	counts.fill(0)

	var sx: float = maxf(1.0, _world_size.x)
	var sz: float = maxf(1.0, _world_size.z)
	for v: Vector3 in verts:
		var wx: float = v.x * sc.x
		var wy: float = v.y * sc.y
		var wz: float = v.z * sc.z
		var ix: int = clampi(roundi((wx / sx) * float(res - 1)), 0, res - 1)
		var iz: int = clampi(roundi((wz / sz) * float(res - 1)), 0, res - 1)
		var idx: int = iz * res + ix
		_height_grid[idx] += wy
		counts[idx] += 1

	for i in range(res * res):
		if counts[i] > 0:
			_height_grid[i] /= float(counts[i])


func _sample_terrain_y(wx: float, wz: float) -> float:
	if _height_grid.is_empty() or _grid_res < 2:
		return 0.0
	var fx: float = clampf(wx / maxf(1.0, _world_size.x), 0.0, 1.0) * float(_grid_res - 1)
	var fz: float = clampf(wz / maxf(1.0, _world_size.z), 0.0, 1.0) * float(_grid_res - 1)
	var x0: int = clampi(int(floor(fx)), 0, _grid_res - 2)
	var z0: int = clampi(int(floor(fz)), 0, _grid_res - 2)
	var tx: float = fx - float(x0)
	var tz: float = fz - float(z0)
	var h00: float = _height_grid[z0 * _grid_res + x0]
	var h10: float = _height_grid[z0 * _grid_res + x0 + 1]
	var h01: float = _height_grid[(z0 + 1) * _grid_res + x0]
	var h11: float = _height_grid[(z0 + 1) * _grid_res + x0 + 1]
	return lerpf(lerpf(h00, h10, tx), lerpf(h01, h11, tx), tz)


func _build_terrain_splat_mat(tname: String, info: Dictionary) -> Material:
	var sh_path := "res://shaders/terrain_splat4.gdshader"
	if not ResourceLoader.exists(sh_path):
		return _make_pbr_mat("jungle_earth", 0.0, 0.9, 60.0)
	var sm := ShaderMaterial.new()
	sm.shader = load(sh_path)
	sm.set_shader_parameter("terrain_size", Vector2(_raw_terrain_size.x, _raw_terrain_size.z))

	var splat_path: String = "res://assets/01_map_terrain/terrains/%s/%s_splatmap_0.png" % [tname, tname]
	if ResourceLoader.exists(splat_path):
		sm.set_shader_parameter("splatmap", load(splat_path))

	var layers: Array = info.get("terrain_layers", [])
	var repeats := Vector4(120.0, 42.0, 120.0, 120.0)
	var has_norm := Vector3.ZERO
	var fb_alb: Texture2D = null

	for slot in range(mini(3, layers.size())):
		var lname: String = str(layers[slot])
		var ljson: Dictionary = _read_json("res://assets/01_map_terrain/ground_textures/%s_layer.json" % lname)
		var alb_file: String = str(ljson.get("albedo", ""))
		var norm_file: String = str(ljson.get("normal", ""))
		var tsz: Array = ljson.get("tileSize", [10.0, 10.0])
		var rep: float = _world_size.x / maxf(2.0, float(tsz[0]))
		if slot == 0:
			repeats.x = rep
		elif slot == 1:
			repeats.y = rep
		else:
			repeats.z = rep

		var alb_path: String = "res://assets/01_map_terrain/ground_textures/" + alb_file
		if alb_file != "" and ResourceLoader.exists(alb_path):
			var tx: Texture2D = load(alb_path)
			sm.set_shader_parameter("tex_%d" % slot, tx)
			if fb_alb == null:
				fb_alb = tx

		var norm_path: String = "res://assets/01_map_terrain/ground_textures/" + norm_file
		if norm_file != "" and ResourceLoader.exists(norm_path):
			sm.set_shader_parameter("norm_%d" % slot, load(norm_path))
			if slot == 0:
				has_norm.x = 1.0
			elif slot == 1:
				has_norm.y = 1.0
			else:
				has_norm.z = 1.0

	if fb_alb != null:
		for slot in range(3):
			if slot >= layers.size():
				sm.set_shader_parameter("tex_%d" % slot, fb_alb)
	sm.set_shader_parameter("tile_repeats", repeats)
	sm.set_shader_parameter("has_norm", has_norm)
	return sm


func _make_biome_bg_mat(biome_idx: int) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.roughness = 0.92
	var cols: Array[Color] = [Color(0.24, 0.34, 0.19), Color(0.76, 0.82, 0.88), Color(0.62, 0.45, 0.30)]
	mat.albedo_color = cols[biome_idx % cols.size()]
	return mat


func _spawn_distant_mountains(biome_idx: int) -> void:
	var paths: Array[String] = [
		"res://assets/02_trees_rocks_mountains/distant_mountains/BackgroundMountainsGrassy.glb",
		"res://assets/02_trees_rocks_mountains/distant_mountains/BackgroundMountainsSnowy.glb",
		"res://assets/02_trees_rocks_mountains/distant_mountains/BackgroundMountainsDesert0.glb",
	]
	var mt_path: String = paths[biome_idx % paths.size()]
	if not ResourceLoader.exists(mt_path):
		return
	var cx: float = _world_size.x * 0.5
	var cz: float = _world_size.z * 0.5
	var ring_offsets: Array = [
		[Vector3(cx, -18.0, -560.0), 0.0],
		[Vector3(cx, -18.0, _world_size.z + 560.0), 180.0],
		[Vector3(_world_size.x + 560.0, -18.0, cz), -90.0],
		[Vector3(-560.0, -18.0, cz), 90.0],
	]
	for entry_var in ring_offsets:
		var entry: Array = entry_var
		var pos: Vector3 = entry[0]
		var rot_y: float = float(entry[1])
		var mt: Node3D = _spawn_glb(mt_path, pos, rot_y, _mountains_ring)
		if mt:
			mt.scale = Vector3(2.0, 1.5, 2.0)
			_disable_shadows_recursive(mt)


func _disable_shadows_recursive(node: Node) -> void:
	if node is GeometryInstance3D:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for ch in node.get_children():
		_disable_shadows_recursive(ch)


func _spawn_trees_multimesh(json_path: String, biome_idx: int) -> void:
	var data: Dictionary = _read_json(json_path)
	var instances: Array = data.get("instances", [])
	if instances.is_empty():
		return

	var protos: Array = data.get("prototypes", [])
	var fallback_trees: Array = [
		["BigPine_Menu_Colorado", "Spruce_Menu_Colorado", "ForestPine"],
		["BigPine_Menu_Arkansas", "BiggerPine_Snowy", "Spruce_Menu_Colorado"],
		["DesertTree", "Cactus", "Acacia"],
	]
	var proto_meshes: Array[Mesh] = []
	for p_name in protos:
		var glb: String = "res://assets/02_trees_rocks_mountains/trees/%s.glb" % str(p_name)
		var m: Mesh = _extract_glb_mesh(glb)
		if m:
			proto_meshes.append(m)
	if proto_meshes.is_empty():
		var fb_list: Array = fallback_trees[biome_idx % 3]
		for fn in fb_list:
			var m2: Mesh = _extract_glb_mesh("res://assets/02_trees_rocks_mountains/trees/%s.glb" % str(fn))
			if m2:
				proto_meshes.append(m2)
	if proto_meshes.is_empty():
		return

	var max_trees: int = 1300
	var step: int = maxi(1, int(ceil(float(instances.size()) / float(max_trees))))
	var per_proto: Array[Array] = []
	for _i in range(proto_meshes.size()):
		per_proto.append([])

	for i in range(0, instances.size(), step):
		var inst: Dictionary = instances[i]
		var pos_arr: Array = inst["pos"]
		var wx: float = float(pos_arr[0]) * _world_size.x
		var wz: float = float(pos_arr[2]) * _world_size.z
		if not WorldMapData.is_clear_for_tree(Vector2(wx, wz)):
			continue
		var wy: float = _sample_terrain_y(wx, wz)
		var rot_y: float = float(inst.get("rot", 0.0))
		var ws: float = clampf(float(inst.get("ws", 1.0)), 0.85, 1.75)
		var hs: float = clampf(float(inst.get("hs", 1.0)), 0.85, 1.85)
		var b := Basis(Vector3.UP, rot_y).scaled(Vector3(ws, hs, ws))
		var pidx: int = int(inst.get("p", 0)) % proto_meshes.size()
		per_proto[pidx].append(Transform3D(b, Vector3(wx, wy, wz)))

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
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		_env_props.add_child(mmi)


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


func _spawn_rocks_and_grass(biome_idx: int, spawn_xz: Vector2) -> void:
	var rock_pools: Array = [
		["MountainRock0_Mossy", "MountainRock2_Mossy", "MountainRock4_Mossy", "MountainRock8_Mossy", "MountainRock10"],
		["MountainRock0_Grey", "MountainRock2_Grey", "MountainRock7_Grey", "MountainRock10"],
		["Rock0_desert", "Rock1_desert", "Rock2_desert", "MountainRock5_Red"],
	]
	var pool: Array = rock_pools[biome_idx % 3]
	var rng := RandomNumberGenerator.new()
	rng.seed = 4200 + biome_idx * 91

	for _r in range(85):
		var rx: float = rng.randf_range(40.0, _world_size.x - 40.0)
		var rz: float = rng.randf_range(40.0, _world_size.z - 40.0)
		if not WorldMapData.is_clear_for_tree(Vector2(rx, rz)):
			continue
		var rname: String = str(pool[rng.randi() % pool.size()])
		var r_inst: Node3D = _spawn_glb("res://assets/02_trees_rocks_mountains/rocks/%s.glb" % rname, Vector3(rx, _sample_terrain_y(rx, rz), rz), rng.randf_range(0.0, 360.0), _env_props)
		if r_inst:
			var sc: float = rng.randf_range(0.95, 2.4)
			r_inst.scale = Vector3.ONE * sc

	if biome_idx == 2:
		return
	var g_tex_path: String = "res://assets/01_map_terrain/grass_and_foliage/GrassFrond01AlbedoAlpha_1.png"
	if not ResourceLoader.exists(g_tex_path):
		g_tex_path = "res://assets/01_map_terrain/grass_and_foliage/Grass01a_AlbedoTransparency.png"
	if not ResourceLoader.exists(g_tex_path):
		return

	var grass_mesh: ArrayMesh = _make_crossed_grass_mesh(g_tex_path, biome_idx)
	var mmi := MultiMeshInstance3D.new()
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = grass_mesh
	mm.instance_count = 1200
	var placed: int = 0
	var tries: int = 0
	while placed < 1200 and tries < 2400:
		tries += 1
		var ang: float = rng.randf() * TAU
		var d: float = sqrt(rng.randf()) * 130.0
		var gx: float = clampf(spawn_xz.x + cos(ang) * d, 20.0, _world_size.x - 20.0)
		var gz: float = clampf(spawn_xz.y + sin(ang) * d, 20.0, _world_size.z - 20.0)
		var gy: float = _sample_terrain_y(gx, gz)
		var sc_g: float = rng.randf_range(0.75, 1.35)
		mm.set_instance_transform(placed, Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(sc_g, sc_g, sc_g)), Vector3(gx, gy, gz)))
		placed += 1
	mm.instance_count = placed
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_env_props.add_child(mmi)


func _make_crossed_grass_mesh(tex_path: String, biome_idx: int) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var w: float = 0.55
	var h: float = 0.78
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
	mat.set_shader_parameter("tint_color", Color(0.84, 0.88, 0.96) if biome_idx == 1 else Color(0.76, 0.90, 0.68))
	mesh.surface_set_material(0, mat)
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


func _make_pbr_mat(preset_stem: String, metallic: float = 0.0, rough: float = 0.8, uv_scale: float = 1.0) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.metallic = metallic
	mat.roughness = rough
	mat.uv1_scale = Vector3(uv_scale, uv_scale, uv_scale)
	var base: String = "res://assets_generated/textures/" + preset_stem
	if ResourceLoader.exists(base + "_albedo.png"):
		mat.albedo_texture = load(base + "_albedo.png")
	if ResourceLoader.exists(base + "_normal.png"):
		mat.normal_enabled = true
		mat.normal_texture = load(base + "_normal.png")
	if ResourceLoader.exists(base + "_roughness.png"):
		mat.roughness_texture = load(base + "_roughness.png")
	return mat


func _load_custom_recovered_assets() -> void:
	var custom_map_dir := "res://assets_generated/custom/map_environment"
	var da := DirAccess.open(custom_map_dir)
	if not da:
		return
	var z2_xz: Vector2 = WorldMapData.get_zone_surface_xz("Z2")
	var z2_y: float = _sample_terrain_y(z2_xz.x, z2_xz.y)
	da.list_dir_begin()
	var fn: String = da.get_next()
	while fn != "":
		if not da.current_is_dir() and fn.ends_with(".glb"):
			_spawn_glb(custom_map_dir + "/" + fn, Vector3(z2_xz.x, z2_y, z2_xz.y + 30.0), 0.0, _landmarks_group)
		fn = da.get_next()
	da.list_dir_end()
