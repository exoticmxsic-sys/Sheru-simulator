extends Node3D

var world_env: WorldEnvironment
var sun_light: DirectionalLight3D

var _sky_mat: PanoramaSkyMaterial
var _env: Environment

var _rain_fx: GPUParticles3D
var _snow_fx: GPUParticles3D
var _fog_fx: GPUParticles3D
var _ambient_player: AudioStreamPlayer

var _weather_idx: int = 0
var _biome_idx: int = 0


func setup(env_node: WorldEnvironment, sun_node: DirectionalLight3D) -> void:
	world_env = env_node
	sun_light = sun_node
	_env = world_env.environment
	_sky_mat = PanoramaSkyMaterial.new()
	var sky := Sky.new()
	sky.sky_material = _sky_mat
	_env.background_mode = Environment.BG_SKY
	_env.sky = sky

	_ambient_player = AudioStreamPlayer.new()
	_ambient_player.volume_db = -11.0
	_ambient_player.finished.connect(func(): _ambient_player.play())
	add_child(_ambient_player)

	_rain_fx = _make_particles(
		520, 0.85,
		Vector3(26.0, 1.5, 26.0), Vector3(0.8, -24.0, 0.5),
		Vector2(0.10, 1.15), "res://assets/03_skybox_weather/weather_vfx/DAX_Rain_0.png",
		Color(0.82, 0.90, 1.0, 0.58)
	)
	_snow_fx = _make_particles(
		450, 3.8,
		Vector3(28.0, 1.5, 28.0), Vector3(1.1, -2.1, 0.7),
		Vector2(0.24, 0.24), "res://assets/03_skybox_weather/weather_vfx/SnowParticle.png",
		Color(0.95, 0.97, 1.0, 0.78)
	)
	_fog_fx = _make_particles(
		70, 5.5,
		Vector3(32.0, 1.0, 32.0), Vector3(0.6, 0.08, 0.3),
		Vector2(7.5, 4.2), "res://assets/03_skybox_weather/weather_vfx/GroundFogPuff.png",
		Color(0.82, 0.85, 0.90, 0.16)
	)
	_fog_fx.position = Vector3(0.0, -9.5, 0.0)


func _make_particles(cnt: int, life: float, box: Vector3, grav: Vector3, qsize: Vector2, tex_path: String, col: Color) -> GPUParticles3D:
	var gp := GPUParticles3D.new()
	gp.amount = cnt
	gp.lifetime = life
	gp.emitting = false
	gp.visibility_aabb = AABB(Vector3(-30, -30, -30), Vector3(60, 40, 60))

	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = box
	pm.gravity = grav
	pm.direction = Vector3(0, -1, 0)
	pm.initial_velocity_min = 0.2
	pm.initial_velocity_max = 1.2
	gp.process_material = pm

	var qm := QuadMesh.new()
	qm.size = qsize
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.albedo_color = col
	if ResourceLoader.exists(tex_path):
		mat.albedo_texture = load(tex_path)
	qm.material = mat
	gp.draw_pass_1 = qm
	add_child(gp)
	return gp


func apply_state(biome_idx: int, weather_idx: int) -> void:
	_biome_idx = biome_idx
	_weather_idx = weather_idx

	var pano_file := "Day Sun Peak Summersky_panorama.png"
	var fog_col := Color(0.56, 0.68, 0.78)
	var fog_dens := 0.00055
	var sun_col := Color(1.0, 0.96, 0.88)
	var sun_energy := 1.45
	var sun_pitch := -46.0
	var amb_energy := 0.48
	var amb_audio := "ForestAmbince.ogg"

	if biome_idx == 1:
		pano_file = "AlaskaBiomeCubemap_panorama.png"
		fog_col = Color(0.68, 0.76, 0.85)
		amb_audio = "WinterAmbience.ogg"
	elif biome_idx == 2:
		pano_file = "DesertBiomeCubemap_panorama.png"
		fog_col = Color(0.78, 0.68, 0.56)
		sun_col = Color(1.0, 0.92, 0.76)
		sun_energy = 1.65
		amb_audio = "DesertAmbience.ogg"

	match weather_idx:
		1:
			# Rain Storm
			pano_file = "RainyForestCubemap_panorama.png"
			fog_col = Color(0.32, 0.39, 0.46)
			fog_dens = 0.00145
			sun_col = Color(0.68, 0.76, 0.88)
			sun_energy = 0.75
			amb_energy = 0.42
			amb_audio = "RainAmbience.ogg"
		2:
			# Snowfall
			pano_file = "Haze_ColdIncomingSnow_EquiRect_panorama.png"
			fog_col = Color(0.72, 0.78, 0.86)
			fog_dens = 0.00135
			sun_col = Color(0.84, 0.90, 0.98)
			sun_energy = 0.90
			amb_energy = 0.52
			amb_audio = "SnowAmbience.ogg"
		3:
			# Sunset Mist
			pano_file = "Epic Sunset B Equirect_panorama.png"
			fog_col = Color(0.58, 0.38, 0.32)
			fog_dens = 0.00105
			sun_col = Color(1.0, 0.58, 0.30)
			sun_energy = 1.15
			sun_pitch = -18.0
			amb_energy = 0.34
			amb_audio = "Gaia Ambient Audio Night.ogg"

	var pano_path := "res://assets/03_skybox_weather/skyboxes/" + pano_file
	if ResourceLoader.exists(pano_path):
		_sky_mat.panorama = load(pano_path)

	if sun_light:
		sun_light.light_color = sun_col
		sun_light.light_energy = sun_energy
		sun_light.rotation_degrees = Vector3(sun_pitch, -34.0, 0.0)

	if _env:
		_env.ambient_light_color = fog_col.lerp(Color.WHITE, 0.3)
		_env.ambient_light_energy = amb_energy
		_env.fog_enabled = true
		_env.fog_light_color = fog_col
		_env.fog_density = fog_dens

	_sync_particle_emission()

	var audio_path := "res://assets/03_skybox_weather/weather_audio/" + amb_audio
	if ResourceLoader.exists(audio_path):
		var st: AudioStream = load(audio_path)
		if st and _ambient_player.stream != st:
			_ambient_player.stream = st
			_ambient_player.play()


func _sync_particle_emission() -> void:
	var outdoor := not GameManager.inside_tunnel
	if _rain_fx:
		_rain_fx.emitting = outdoor and _weather_idx == 1
	if _snow_fx:
		_snow_fx.emitting = outdoor and _weather_idx == 2
	if _fog_fx:
		_fog_fx.emitting = outdoor and (_weather_idx == 1 or _weather_idx == 3)


func _process(_delta: float) -> void:
	global_position = GameManager.player_world_pos + Vector3(0.0, 12.0, 0.0)
	_sync_particle_emission()
