extends Node3D

const KabirScript := preload("res://scripts/player_kabir.gd")
const HudScript := preload("res://scripts/touch_hud.gd")
const WeatherRigScript := preload("res://scripts/weather_rig.gd")
const TrapScript := preload("res://scripts/trap_hazard.gd")
const CreatureScript := preload("res://scripts/creature_ai.gd")
const InteractScript := preload("res://scripts/tunnel_interactable.gd")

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
var _tunnel_complex: Node3D
var _weather_rig: Node3D
var _player: CharacterBody3D
var _hud: CanvasLayer

var _terrain_mesh: MeshInstance3D = null
var _terrain_body: StaticBody3D = null
var _height_grid: PackedFloat32Array = PackedFloat32Array()
var _grid_res: int = 0
var _world_size: Vector3 = Vector3(1000.0, 500.0, 1000.0)
var _portal_anchor: Vector3 = Vector3(500.0, 10.0, 480.0)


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

	_load_biome(GameManager.current_biome)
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
	env.fog_aerial_perspective = 0.35

	_world_env = WorldEnvironment.new()
	_world_env.name = "WorldEnvironment"
	_world_env.environment = env
	add_child(_world_env)

	_sun_light = DirectionalLight3D.new()
	_sun_light.name = "SunLight"
	_sun_light.shadow_enabled = true
	_sun_light.directional_shadow_max_distance = 160.0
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

	_tunnel_complex = Node3D.new()
	_tunnel_complex.name = "TunnelComplex"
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
	_load_biome(idx)
	_weather_rig.apply_state(idx, GameManager.current_weather)


func _on_weather_changed(w_idx: int) -> void:
	_weather_rig.apply_state(GameManager.current_biome, w_idx)


func _load_biome(biome_idx: int) -> void:
	_set_tunnel_interior_state(false)
	_clear_children(_terrain_group)
	_clear_children(_mountains_ring)
	_clear_children(_env_props)
	_clear_children(_tunnel_complex)

	var tname: String = BIOME_TERRAINS[biome_idx % BIOME_TERRAINS.size()]
	var base := "res://assets/01_map_terrain/terrains/%s/%s" % [tname, tname]
	var info := _read_json(base + "_terrain_info.json")
	if info.has("world_size_meters"):
		var ws: Array = info["world_size_meters"]
		_world_size = Vector3(float(ws[0]), float(ws[1]), float(ws[2]))
	else:
		_world_size = Vector3(1000.0, 500.0, 1000.0)
	_grid_res = int(info.get("resolution", 129))

	# 1. Playable Terrain GLB + Splat4 Shader + Trimesh Collider
	var terr_inst := _spawn_glb(base + "_mesh.glb", Vector3.ZERO, 0.0, _terrain_group)
	if terr_inst:
		_terrain_mesh = _find_first_mesh(terr_inst)
		if _terrain_mesh:
			_terrain_mesh.material_override = _build_terrain_splat_mat(tname, info)
			_terrain_mesh.create_trimesh_collision()
			_terrain_body = _find_first_static_body(_terrain_mesh)
			if _terrain_body:
				_terrain_body.collision_layer = 1
			_build_height_cache(_terrain_mesh.mesh)
		else:
			_height_grid = PackedFloat32Array()
	else:
		# Safety flat ground if GLB not yet generated
		var fb_mat := _make_pbr_mat("jungle_earth", 0.0, 0.9, 25.0)
		_terrain_body = _spawn_static_box(Vector3(500.0, -0.5, 500.0), Vector3(1000.0, 1.0, 1000.0), fb_mat, _terrain_group)
		_height_grid = PackedFloat32Array()

	# 2. Outer Rolling BackgroundTerrain (8000x8000m Horizon Bed)
	var bg_inst := _spawn_glb("res://assets/01_map_terrain/terrains/BackgroundTerrain/BackgroundTerrain_mesh.glb", Vector3(-3500.0, -35.0, -3500.0), 0.0, _terrain_group)
	if bg_inst:
		var bgm := _find_first_mesh(bg_inst)
		if bgm:
			bgm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			bgm.material_override = _make_biome_bg_mat(biome_idx)

	# 3. Distant Mountains Ring ("door wale pahad" around playable terrain)
	_spawn_distant_mountains(biome_idx)

	# 4. Find comfortable Valley Spawn near center (500, 500) + Anchor Tunnel Portal nearby
	var spawn_x := _world_size.x * 0.5
	var spawn_z := _world_size.z * 0.52
	var spawn_y := _sample_terrain_y(spawn_x, spawn_z)
	_portal_anchor = Vector3(spawn_x, _sample_terrain_y(spawn_x, spawn_z - 28.0), spawn_z - 28.0)

	if _player:
		_player.checkpoint_pos = Vector3(spawn_x, spawn_y + 1.0, spawn_z)
		_player.global_position = _player.checkpoint_pos
		_player.velocity = Vector3.ZERO
	if _hud:
		_hud.set_tunnel_target(Vector2(_portal_anchor.x, _portal_anchor.z))

	# 5. Scatter Pack 02 Trees (MultiMeshInstance3D), Rocks & Pack 01 Grass
	_spawn_trees_multimesh(base + "_trees.json", biome_idx)
	_spawn_rocks_and_grass(biome_idx, Vector2(_portal_anchor.x, _portal_anchor.z), Vector2(spawn_x, spawn_z))

	# 6. Build Underground Brick Tunnel + Maze + Traps + Creatures anchored cleanly at _portal_anchor
	_build_tunnel_and_maze(_portal_anchor)
	_load_custom_recovered_assets()

	GameManager.set_zone(GameManager.BIOME_NAMES[biome_idx % GameManager.BIOME_NAMES.size()])


func move_player_to_tunnel_portal() -> void:
	_set_tunnel_interior_state(false)
	if _player:
		_player.global_position = _portal_anchor + Vector3(0.0, 0.9, 10.0)
		_player.velocity = Vector3.ZERO
	GameManager.set_zone("Brick Tunnel Portal")


func _read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var txt := FileAccess.get_file_as_string(path)
	var parsed = JSON.parse_string(txt)
	if parsed is Dictionary:
		return parsed
	return {}


func _find_first_mesh(node: Node) -> MeshInstance3D:
	if node is MeshInstance3D:
		return node
	for ch in node.get_children():
		var res := _find_first_mesh(ch)
		if res:
			return res
	return null


func _find_first_static_body(node: Node) -> StaticBody3D:
	if node is StaticBody3D:
		return node
	for ch in node.get_children():
		var res := _find_first_static_body(ch)
		if res:
			return res
	return null


func _build_height_cache(mesh: Mesh) -> void:
	if not mesh or mesh.get_surface_count() == 0:
		return
	var arrays := mesh.surface_get_arrays(0)
	if arrays.size() <= Mesh.ARRAY_VERTEX:
		return
	var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var res: int = max(2, _grid_res)
	_height_grid = PackedFloat32Array()
	_height_grid.resize(res * res)
	_height_grid.fill(0.0)
	var counts := PackedInt32Array()
	counts.resize(res * res)
	counts.fill(0)

	var sx := maxf(1.0, _world_size.x)
	var sz := maxf(1.0, _world_size.z)
	for v in verts:
		var ix := clampi(roundi((v.x / sx) * float(res - 1)), 0, res - 1)
		var iz := clampi(roundi((v.z / sz) * float(res - 1)), 0, res - 1)
		var idx := iz * res + ix
		_height_grid[idx] += v.y
		counts[idx] += 1

	for i in range(res * res):
		if counts[i] > 0:
			_height_grid[i] /= float(counts[i])


func _sample_terrain_y(wx: float, wz: float) -> float:
	if _height_grid.is_empty() or _grid_res < 2:
		return 0.0
	var fx: float = clampf(wx / maxf(1.0, _world_size.x), 0.0, 1.0) * float(_grid_res - 1)
	var fz: float = clampf(wz / maxf(1.0, _world_size.z), 0.0, 1.0) * float(_grid_res - 1)
	var x0 := clampi(int(floor(fx)), 0, _grid_res - 2)
	var z0 := clampi(int(floor(fz)), 0, _grid_res - 2)
	var tx := fx - float(x0)
	var tz := fz - float(z0)
	var h00 := _height_grid[z0 * _grid_res + x0]
	var h10 := _height_grid[z0 * _grid_res + x0 + 1]
	var h01 := _height_grid[(z0 + 1) * _grid_res + x0]
	var h11 := _height_grid[(z0 + 1) * _grid_res + x0 + 1]
	return lerpf(lerpf(h00, h10, tx), lerpf(h01, h11, tx), tz)


func _build_terrain_splat_mat(tname: String, info: Dictionary) -> Material:
	var sh_path := "res://shaders/terrain_splat4.gdshader"
	if not ResourceLoader.exists(sh_path):
		return _make_pbr_mat("jungle_earth", 0.0, 0.9, 30.0)
	var sm := ShaderMaterial.new()
	sm.shader = load(sh_path)
	sm.set_shader_parameter("terrain_size", Vector2(_world_size.x, _world_size.z))

	var splat_path := "res://assets/01_map_terrain/terrains/%s/%s_splatmap_0.png" % [tname, tname]
	if ResourceLoader.exists(splat_path):
		sm.set_shader_parameter("splatmap", load(splat_path))

	var layers: Array = info.get("terrain_layers", [])
	var repeats := Vector4(100.0, 35.0, 100.0, 100.0)
	var has_norm := Vector3.ZERO
	var fb_alb: Texture2D = null

	for slot in range(min(3, layers.size())):
		var lname := str(layers[slot])
		var ljson := _read_json("res://assets/01_map_terrain/ground_textures/%s_layer.json" % lname)
		var alb_file := str(ljson.get("albedo", ""))
		var norm_file := str(ljson.get("normal", ""))
		var tsz: Array = ljson.get("tileSize", [10.0, 10.0])
		var rep := _world_size.x / maxf(2.0, float(tsz[0]))
		if slot == 0:
			repeats.x = rep
		elif slot == 1:
			repeats.y = rep
		else:
			repeats.z = rep

		var alb_path := "res://assets/01_map_terrain/ground_textures/" + alb_file
		if alb_file != "" and ResourceLoader.exists(alb_path):
			var tx: Texture2D = load(alb_path)
			sm.set_shader_parameter("tex_%d" % slot, tx)
			if fb_alb == null:
				fb_alb = tx

		var norm_path := "res://assets/01_map_terrain/ground_textures/" + norm_file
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
	var cols := [Color(0.24, 0.34, 0.19), Color(0.76, 0.82, 0.88), Color(0.62, 0.45, 0.30)]
	mat.albedo_color = cols[biome_idx % cols.size()]
	return mat


func _spawn_distant_mountains(biome_idx: int) -> void:
	var paths := [
		"res://assets/02_trees_rocks_mountains/distant_mountains/BackgroundMountainsGrassy.glb",
		"res://assets/02_trees_rocks_mountains/distant_mountains/BackgroundMountainsSnowy.glb",
		"res://assets/02_trees_rocks_mountains/distant_mountains/BackgroundMountainsDesert0.glb",
	]
	var mt_path: String = paths[biome_idx % paths.size()]
	if not ResourceLoader.exists(mt_path):
		return
	var cx := _world_size.x * 0.5
	var cz := _world_size.z * 0.5
	var ring_offsets := [
		[Vector3(cx, -10.0, -480.0), 0.0],
		[Vector3(cx, -10.0, _world_size.z + 480.0), 180.0],
		[Vector3(_world_size.x + 480.0, -10.0, cz), -90.0],
		[Vector3(-480.0, -10.0, cz), 90.0],
	]
	for entry in ring_offsets:
		var mt := _spawn_glb(mt_path, entry[0], entry[1], _mountains_ring)
		if mt:
			_disable_shadows_recursive(mt)


func _disable_shadows_recursive(node: Node) -> void:
	if node is GeometryInstance3D:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for ch in node.get_children():
		_disable_shadows_recursive(ch)


func _spawn_trees_multimesh(json_path: String, biome_idx: int) -> void:
	var data := _read_json(json_path)
	var instances: Array = data.get("instances", [])
	if instances.is_empty():
		return

	var protos: Array = data.get("prototypes", [])
	var fallback_trees := [
		["BigPine_Menu_Colorado", "Spruce_Menu_Colorado", "ForestPine"],
		["BigPine_Menu_Arkansas", "BiggerPine_Snowy", "Spruce_Menu_Colorado"],
		["DesertTree", "Cactus", "Acacia"],
	]
	var proto_meshes: Array[Mesh] = []
	for p_name in protos:
		var glb := "res://assets/02_trees_rocks_mountains/trees/%s.glb" % str(p_name)
		var m := _extract_glb_mesh(glb)
		if m:
			proto_meshes.append(m)
	if proto_meshes.is_empty():
		for fn in fallback_trees[biome_idx % 3]:
			var m := _extract_glb_mesh("res://assets/02_trees_rocks_mountains/trees/%s.glb" % str(fn))
			if m:
				proto_meshes.append(m)
	if proto_meshes.is_empty():
		return

	# Bucket transforms per prototype (cap ~1,050 trees total for crisp mobile 60 FPS)
	var max_trees := 1050
	var step := maxi(1, int(ceil(float(instances.size()) / float(max_trees))))
	var per_proto: Array[Array] = []
	for _i in range(proto_meshes.size()):
		per_proto.append([])

	var clear_xz := Vector2(_portal_anchor.x, _portal_anchor.z - 20.0)
	for i in range(0, instances.size(), step):
		var inst: Dictionary = instances[i]
		var pos_arr: Array = inst["pos"]
		var wx := float(pos_arr[0]) * _world_size.x
		var wz := float(pos_arr[2]) * _world_size.z
		# Keep spawn & tunnel approach corridor uncluttered
		if Vector2(wx, wz).distance_to(clear_xz) < 36.0:
			continue
		var wy := _sample_terrain_y(wx, wz)
		var rot_y := float(inst.get("rot", 0.0))
		var ws := clampf(float(inst.get("ws", 1.0)), 0.75, 1.55)
		var hs := clampf(float(inst.get("hs", 1.0)), 0.75, 1.60)
		var b := Basis(Vector3.UP, rot_y).scaled(Vector3(ws, hs, ws))
		var pidx := int(inst.get("p", 0)) % proto_meshes.size()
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
			mm.set_instance_transform(k, list_xf[k])
		mmi.multimesh = mm
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		_env_props.add_child(mmi)


func _extract_glb_mesh(path: String) -> Mesh:
	if not ResourceLoader.exists(path):
		return null
	var ps := load(path) as PackedScene
	if not ps:
		return null
	var tmp := ps.instantiate()
	var mi := _find_first_mesh(tmp)
	var mesh: Mesh = mi.mesh if mi else null
	tmp.queue_free()
	return mesh


func _spawn_rocks_and_grass(biome_idx: int, portal_xz: Vector2, spawn_xz: Vector2) -> void:
	var rock_pools := [
		["MountainRock0_Mossy", "MountainRock2_Mossy", "MountainRock4_Mossy", "MountainRock8_Mossy", "MountainRock10"],
		["MountainRock0_Grey", "MountainRock2_Grey", "MountainRock7_Grey", "MountainRock10"],
		["Rock0_desert", "Rock1_desert", "Rock2_desert", "MountainRock5_Red"],
	]
	var pool: Array = rock_pools[biome_idx % 3]
	var rng := RandomNumberGenerator.new()
	rng.seed = 4200 + biome_idx * 91

	# Frame the tunnel mouth with heavy mossy/desert boulder outcrops
	_spawn_glb("res://assets/02_trees_rocks_mountains/rocks/%s.glb" % pool[pool.size() - 1], Vector3(portal_xz.x - 4.8, _sample_terrain_y(portal_xz.x - 4.8, portal_xz.y), portal_xz.y + 1.0), 25.0, _env_props)
	_spawn_glb("res://assets/02_trees_rocks_mountains/rocks/%s.glb" % pool[pool.size() - 1], Vector3(portal_xz.x + 4.8, _sample_terrain_y(portal_xz.x + 4.8, portal_xz.y), portal_xz.y + 1.0), -35.0, _env_props)

	# 55 Random Rocks around trails & hills
	for _r in range(55):
		var ang := rng.randf() * TAU
		var dist := rng.randf_range(16.0, 220.0)
		var rx := clampf(spawn_xz.x + cos(ang) * dist, 15.0, _world_size.x - 15.0)
		var rz := clampf(spawn_xz.y + sin(ang) * dist, 15.0, _world_size.z - 15.0)
		if abs(rx - portal_xz.x) < 4.5 and rz > portal_xz.y - 60.0 and rz < portal_xz.y + 14.0:
			continue
		var rname := str(pool[rng.randi() % pool.size()])
		var r_inst := _spawn_glb("res://assets/02_trees_rocks_mountains/rocks/%s.glb" % rname, Vector3(rx, _sample_terrain_y(rx, rz), rz), rng.randf_range(0.0, 360.0), _env_props)
		if r_inst:
			var sc := rng.randf_range(0.75, 1.85)
			r_inst.scale = Vector3.ONE * sc

	# Crossed-Quad Grass MultiMesh (Pack 01 foliage around spawn valley!)
	if biome_idx == 2:
		return
	var g_tex_path := "res://assets/01_map_terrain/grass_and_foliage/GrassFrond01AlbedoAlpha_1.png"
	if not ResourceLoader.exists(g_tex_path):
		g_tex_path = "res://assets/01_map_terrain/grass_and_foliage/Grass01a_AlbedoTransparency.png"
	if not ResourceLoader.exists(g_tex_path):
		return

	var grass_mesh := _make_crossed_grass_mesh(g_tex_path, biome_idx)
	var mmi := MultiMeshInstance3D.new()
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = grass_mesh
	mm.instance_count = 1400
	var placed := 0
	var tries := 0
	while placed < 1400 and tries < 2800:
		tries += 1
		var ang: float = rng.randf() * TAU
		var d: float = sqrt(rng.randf()) * 95.0
		var gx: float = spawn_xz.x + cos(ang) * d
		var gz: float = spawn_xz.y + sin(ang) * d
		if absf(gx - portal_xz.x) < 3.2 and gz > portal_xz.y - 56.0 and gz < portal_xz.y + 8.0:
			continue
		var gy: float = _sample_terrain_y(gx, gz)
		var sc: float = rng.randf_range(0.75, 1.35)
		mm.set_instance_transform(placed, Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(sc, sc, sc)), Vector3(gx, gy, gz)))
		placed += 1
	mm.instance_count = placed
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_env_props.add_child(mmi)


func _make_crossed_grass_mesh(tex_path: String, biome_idx: int) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var w := 0.55
	var h := 0.78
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
	var mesh := st.commit()
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/grass_sway.gdshader")
	mat.set_shader_parameter("grass_tex", load(tex_path))
	mat.set_shader_parameter("tint_color", Color(0.84, 0.88, 0.96) if biome_idx == 1 else Color(0.76, 0.90, 0.68))
	mesh.surface_set_material(0, mat)
	return mesh


func _build_tunnel_and_maze(anchor: Vector3) -> void:
	var mat_conc := _make_pbr_mat("concrete_tunnel", 0.05, 0.78, 3.0)
	var mat_brick := _make_pbr_mat("brick_tunnel", 0.0, 0.85, 3.0)
	var mat_rock := _make_pbr_mat("cavern_rock", 0.0, 0.88, 3.0)

	# 7 modular 8m brick arch segments heading North (-Z) from portal anchor
	for seg in range(7):
		var cz := anchor.z - 4.0 - float(seg) * 8.0
		if not _spawn_glb("res://assets_generated/starter/tunnel_brick_arch.glb", Vector3(anchor.x, anchor.y, cz), 0.0, _tunnel_complex):
			_spawn_static_box(Vector3(anchor.x, anchor.y - 0.15, cz), Vector3(5.4, 0.3, 8.0), mat_conc, _tunnel_complex)
			_spawn_static_box(Vector3(anchor.x - 2.65, anchor.y + 2.0, cz), Vector3(0.45, 4.0, 8.0), mat_brick, _tunnel_complex)
			_spawn_static_box(Vector3(anchor.x + 2.65, anchor.y + 2.0, cz), Vector3(0.45, 4.0, 8.0), mat_brick, _tunnel_complex)
			_spawn_static_box(Vector3(anchor.x, anchor.y + 4.15, cz), Vector3(5.8, 0.4, 8.0), mat_brick, _tunnel_complex)

	# Rail tracks extending out into the mountain approach
	for seg in range(9):
		var rz := anchor.z + 12.0 - float(seg) * 8.0
		_spawn_glb("res://assets_generated/starter/rail_track_8m.glb", Vector3(anchor.x, anchor.y + 0.02, rz), 0.0, _tunnel_complex)

	# East Maze Branch (Bhool Bhulaiya loop preview)
	for bx in range(1, 4):
		var cx := anchor.x + float(bx) * 8.0 - 2.0
		if not _spawn_glb("res://assets_generated/starter/tunnel_brick_arch.glb", Vector3(cx, anchor.y, anchor.z - 24.0), 90.0, _tunnel_complex):
			_spawn_static_box(Vector3(cx, anchor.y - 0.15, anchor.z - 24.0), Vector3(8.0, 0.3, 5.4), mat_conc, _tunnel_complex)

	# Sealed End Cavern & Bunker Wall
	_spawn_static_box(Vector3(anchor.x, anchor.y - 0.25, anchor.z - 66.0), Vector3(24.0, 0.5, 20.0), mat_rock, _tunnel_complex)
	_spawn_static_box(Vector3(anchor.x, anchor.y + 6.2, anchor.z - 66.0), Vector3(24.0, 0.6, 20.0), mat_rock, _tunnel_complex)
	_spawn_static_box(Vector3(anchor.x - 11.5, anchor.y + 3.0, anchor.z - 66.0), Vector3(1.0, 6.5, 20.0), mat_rock, _tunnel_complex)
	_spawn_static_box(Vector3(anchor.x + 11.5, anchor.y + 3.0, anchor.z - 66.0), Vector3(1.0, 6.5, 20.0), mat_rock, _tunnel_complex)
	_spawn_static_box(Vector3(anchor.x, anchor.y + 3.0, anchor.z - 75.5), Vector3(24.0, 6.5, 1.0), mat_conc, _tunnel_complex)

	# Flooded Tunnel Reflective Water Strip
	var water := MeshInstance3D.new()
	var wp := PlaneMesh.new()
	wp.size = Vector2(4.6, 32.0)
	water.mesh = wp
	water.position = Vector3(anchor.x, anchor.y + 0.07, anchor.z - 26.0)
	var w_sh := ShaderMaterial.new()
	w_sh.shader = load("res://shaders/water_flooded.gdshader")
	water.material_override = w_sh
	_tunnel_complex.add_child(water)

	# Props + Bioluminescent Mushrooms + Warm Wall Sconces
	_spawn_glb("res://assets_generated/starter/rusty_barrel.glb", Vector3(anchor.x - 1.8, anchor.y, anchor.z - 14.0), 0.0, _tunnel_complex)
	_spawn_glb("res://assets_generated/starter/wood_crate.glb", Vector3(anchor.x + 1.75, anchor.y, anchor.z - 18.5), 18.0, _tunnel_complex)
	_spawn_glb("res://assets_generated/starter/rusty_barrel.glb", Vector3(anchor.x - 1.7, anchor.y, anchor.z - 40.0), 0.0, _tunnel_complex)

	var mush_mat := ShaderMaterial.new()
	mush_mat.shader = load("res://shaders/glow_mushroom.gdshader")
	for mz_off: float in [-13.0, -21.0, -34.0, -48.0]:
		var side_x: float = 2.05 if int(absf(mz_off)) % 2 == 1 else -2.05
		for k in range(3):
			var cap := MeshInstance3D.new()
			var cm := SphereMesh.new()
			cm.radius = 0.14 + float(k) * 0.04
			cm.height = 0.12
			cap.mesh = cm
			cap.position = Vector3(anchor.x + side_x + float(k - 1) * 0.22, anchor.y + 0.22, anchor.z + mz_off + float(k) * 0.18)
			cap.material_override = mush_mat
			_tunnel_complex.add_child(cap)
		var m_light := OmniLight3D.new()
		m_light.position = Vector3(anchor.x + side_x * 0.8, anchor.y + 0.65, anchor.z + mz_off)
		m_light.light_color = Color(0.28, 0.90, 1.0)
		m_light.light_energy = 1.4
		m_light.omni_range = 6.5
		_tunnel_complex.add_child(m_light)

	for lz_off in [-4.0, -28.0, -52.0]:
		var wl := OmniLight3D.new()
		wl.position = Vector3(anchor.x - 1.9, anchor.y + 2.7, anchor.z + lz_off)
		wl.light_color = Color(1.0, 0.62, 0.24)
		wl.light_energy = 2.0
		wl.omni_range = 10.5
		_tunnel_complex.add_child(wl)

	# Traps + Patrolling Creatures + Fuse Puzzle
	_spawn_trap(TrapScript.TrapKind.BEAR_TRAP, anchor + Vector3(0.4, 0.0, -16.0))
	_spawn_trap(TrapScript.TrapKind.ELECTRIC_WIRES, anchor + Vector3(2.2, 0.0, -22.0))
	_spawn_trap(TrapScript.TrapKind.TOXIC_GAS, anchor + Vector3(-0.3, 0.0, -32.0))
	_spawn_trap(TrapScript.TrapKind.FRAGILE_FLOOR, anchor + Vector3(8.0, 0.0, -24.0))
	_spawn_trap(TrapScript.TrapKind.TRIPWIRE, anchor + Vector3(0.0, 0.0, -38.0))
	_spawn_trap(TrapScript.TrapKind.HANGING_ROCK, anchor + Vector3(-1.2, 0.0, -45.0))

	_spawn_creature(CreatureScript.CreatureType.TUNNEL_RAT, anchor + Vector3(-1.2, 0.0, -19.0))
	_spawn_creature(CreatureScript.CreatureType.GIANT_SPIDER, anchor + Vector3(11.0, 0.0, -24.0))
	_spawn_creature(CreatureScript.CreatureType.CAVE_BAT, anchor + Vector3(0.0, 0.4, -36.0))
	_spawn_creature(CreatureScript.CreatureType.SHADOW_CREATURE, anchor + Vector3(3.5, 0.0, -64.0))

	_spawn_interactable(InteractScript.ItemKind.FUSE_ITEM, anchor + Vector3(18.0, 0.0, -24.0))
	_spawn_interactable(InteractScript.ItemKind.BATTERY, anchor + Vector3(-1.4, 0.0, -27.0))
	_spawn_interactable(InteractScript.ItemKind.MEDKIT, anchor + Vector3(1.5, 0.0, -49.0))
	var door := _spawn_interactable(InteractScript.ItemKind.BUNKER_DOOR, anchor + Vector3(0.0, 0.0, -56.0))
	var sw := _spawn_interactable(InteractScript.ItemKind.SWITCH_BOX, anchor + Vector3(-2.1, 1.0, -54.5))
	if sw and door:
		sw.linked_door = door

	# Interior trigger area: disables outer terrain polygons while Kabir is deep inside enclosed tunnel/maze
	var area := Area3D.new()
	var cs := CollisionShape3D.new()
	var bx := BoxShape3D.new()
	bx.size = Vector3(44.0, 12.0, 74.0)
	cs.shape = bx
	area.position = anchor + Vector3(8.0, 2.5, -42.0)
	area.add_child(cs)
	area.body_entered.connect(func(b):
		if b == _player:
			_set_tunnel_interior_state(true)
			GameManager.set_zone("Underground Tunnel Maze")
	)
	area.body_exited.connect(func(b):
		if b == _player:
			_set_tunnel_interior_state(false)
			GameManager.set_zone(GameManager.BIOME_NAMES[GameManager.current_biome % GameManager.BIOME_NAMES.size()])
	)
	_tunnel_complex.add_child(area)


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
	if inside and _player and _player.light_mode == _player.LightMode.OFF:
		_player.set_light_mode(_player.LightMode.FLASHLIGHT)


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
	var packed := load(path) as PackedScene
	if not packed:
		return null
	var inst := packed.instantiate()
	inst.position = pos
	inst.rotation_degrees = Vector3(0.0, rot_y_deg, 0.0)
	parent.add_child(inst)
	return inst


func _make_pbr_mat(preset_stem: String, metallic: float = 0.0, rough: float = 0.8, uv_scale: float = 1.0) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.metallic = metallic
	mat.roughness = rough
	mat.uv1_scale = Vector3(uv_scale, uv_scale, uv_scale)
	var base := "res://assets_generated/textures/" + preset_stem
	if ResourceLoader.exists(base + "_albedo.png"):
		mat.albedo_texture = load(base + "_albedo.png")
	if ResourceLoader.exists(base + "_normal.png"):
		mat.normal_enabled = true
		mat.normal_texture = load(base + "_normal.png")
	if ResourceLoader.exists(base + "_roughness.png"):
		mat.roughness_texture = load(base + "_roughness.png")
	return mat


func _spawn_trap(kind: int, pos: Vector3) -> void:
	var t := Node3D.new()
	t.set_script(TrapScript)
	t.trap_kind = kind
	t.position = pos
	_tunnel_complex.add_child(t)


func _spawn_creature(kind: int, pos: Vector3) -> void:
	var c := Node3D.new()
	c.set_script(CreatureScript)
	c.kind = kind
	c.position = pos
	_tunnel_complex.add_child(c)


func _spawn_interactable(kind: int, pos: Vector3) -> Node3D:
	var item := StaticBody3D.new()
	item.set_script(InteractScript)
	item.kind = kind
	item.position = pos
	_tunnel_complex.add_child(item)
	return item


func _load_custom_recovered_assets() -> void:
	var custom_map_dir := "res://assets_generated/custom/map_environment"
	var da := DirAccess.open(custom_map_dir)
	if not da:
		return
	da.list_dir_begin()
	var fn := da.get_next()
	while fn != "":
		if not da.current_is_dir() and fn.ends_with(".glb"):
			_spawn_glb(custom_map_dir + "/" + fn, _portal_anchor + Vector3(0.0, 0.0, 26.0), 0.0, _tunnel_complex)
		fn = da.get_next()
	da.list_dir_end()
