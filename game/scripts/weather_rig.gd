extends Node3D

# Fully AUTOMATIC Dynamic Weather & Atmospheric Time Cycle.
# Smoothly cycles: Overcast Mist -> Rain Storm (+ lightning) -> Clearing Fog -> Golden Sunset -> Dusk Mist -> repeat.
# ZERO manual weather toggles!

var world_env: WorldEnvironment
var sun_light: DirectionalLight3D

var _sky_mat: PanoramaSkyMaterial
var _env: Environment

var _rain_fx: GPUParticles3D
var _fog_fx: GPUParticles3D
var _ambient_player: AudioStreamPlayer

const PHASE_DURATION: float = 34.0
var _cycle_time: float = 2.0  # Starts in dramatic stormy overcast matching the BTS video
var _active_phase: int = -1
var _lightning_timer: float = 4.5
var _flash_energy: float = 0.0
var _cur_sun_col: Color = Color(0.76, 0.80, 0.86)
var _cur_sun_energy: float = 0.92
var _cur_sun_pitch: float = -38.0
var _cur_sun_yaw: float = -32.0
var _cur_fog_col: Color = Color(0.36, 0.42, 0.47)
var _cur_fog_dens: float = 0.00145
var _cur_amb_col: Color = Color(0.46, 0.52, 0.58)
var _cur_amb_energy: float = 0.46
var _last_indoor_state: bool = false

const PHASES: Array = [
	{
		"name": "Overcast Mist",
		"pano": "Day Sun Mid Overcast1_panorama.png",
		"fog_col": Color(0.38, 0.43, 0.48),
		"fog_dens": 0.00150,
		"sun_col": Color(0.80, 0.84, 0.90),
		"sun_energy": 0.98,
		"sun_pitch": -42.0,
		"sun_yaw": -35.0,
		"amb_energy": 0.48,
		"audio": "ForestAmbince.ogg",
		"rain": false,
		"fog_puff": true,
	},
	{
		"name": "Rain Storm",
		"pano": "RainyForestCubemap_panorama.png",
		"fog_col": Color(0.24, 0.29, 0.34),
		"fog_dens": 0.00205,
		"sun_col": Color(0.58, 0.66, 0.78),
		"sun_energy": 0.62,
		"sun_pitch": -50.0,
		"sun_yaw": -28.0,
		"amb_energy": 0.38,
		"audio": "RainAmbience.ogg",
		"rain": true,
		"fog_puff": true,
	},
	{
		"name": "Clearing Fog",
		"pano": "MountainsCubemap_panorama.png",
		"fog_col": Color(0.56, 0.60, 0.62),
		"fog_dens": 0.00115,
		"sun_col": Color(0.95, 0.92, 0.84),
		"sun_energy": 1.32,
		"sun_pitch": -36.0,
		"sun_yaw": -46.0,
		"amb_energy": 0.50,
		"audio": "ForestAmbince.ogg",
		"rain": false,
		"fog_puff": true,
	},
	{
		"name": "Golden Sunset",
		"pano": "Epic Sunset B Equirect_panorama.png",
		"fog_col": Color(0.52, 0.36, 0.30),
		"fog_dens": 0.00125,
		"sun_col": Color(1.0, 0.58, 0.30),
		"sun_energy": 1.18,
		"sun_pitch": -17.0,
		"sun_yaw": -68.0,
		"amb_energy": 0.35,
		"audio": "Gaia Ambient Audio Night.ogg",
		"rain": false,
		"fog_puff": false,
	},
	{
		"name": "Dusk Mist",
		"pano": "Haze_ColdIncomingSnow_EquiRect_panorama.png",
		"fog_col": Color(0.18, 0.22, 0.29),
		"fog_dens": 0.00180,
		"sun_col": Color(0.45, 0.54, 0.72),
		"sun_energy": 0.44,
		"sun_pitch": -28.0,
		"sun_yaw": -10.0,
		"amb_energy": 0.28,
		"audio": "Gaia Ambient Audio Night.ogg",
		"rain": false,
		"fog_puff": true,
	},
]


func setup(env_node: WorldEnvironment, sun_node: DirectionalLight3D) -> void:
	world_env = env_node
	sun_light = sun_node
	_env = world_env.environment
	_sky_mat = PanoramaSkyMaterial.new()
	var sky := Sky.new()
	sky.sky_material = _sky_mat
	_env.background_mode = Environment.BG_SKY
	_env.sky = sky
	_env.fog_enabled = true

	_ambient_player = AudioStreamPlayer.new()
	_ambient_player.volume_db = -10.0
	_ambient_player.finished.connect(func(): _ambient_player.play())
	add_child(_ambient_player)

	_rain_fx = _make_particles(
		360, 0.75,
		Vector3(24.0, 1.2, 24.0), Vector3(1.2, -26.0, 0.7),
		Vector2(0.08, 1.25), "res://assets/03_skybox_weather/weather_vfx/DAX_Rain_0.png",
		Color(0.80, 0.88, 0.96, 0.52)
	)
	_fog_fx = _make_particles(
		44, 5.2,
		Vector3(34.0, 1.2, 34.0), Vector3(0.75, 0.05, 0.4),
		Vector2(8.5, 4.8), "res://assets/03_skybox_weather/weather_vfx/GroundFogPuff.png",
		Color(0.78, 0.82, 0.86, 0.14)
	)
	_fog_fx.position = Vector3(0.0, -9.8, 0.0)
	_enter_phase(0, true)


func _make_particles(cnt: int, life: float, box: Vector3, grav: Vector3, qsize: Vector2, tex_path: String, col: Color) -> GPUParticles3D:
	var gp := GPUParticles3D.new()
	gp.amount = cnt
	gp.lifetime = life
	gp.emitting = false
	gp.visibility_aabb = AABB(Vector3(-32, -32, -32), Vector3(64, 44, 64))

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


func _enter_phase(idx: int, instant: bool = false) -> void:
	_active_phase = idx
	var p: Dictionary = PHASES[idx]
	var pname: String = str(p["name"])
	GameManager.set_auto_weather(idx, pname)

	var pano_path: String = "res://assets/03_skybox_weather/skyboxes/" + str(p["pano"])
	if ResourceLoader.exists(pano_path):
		_sky_mat.panorama = load(pano_path)

	if instant:
		_cur_sun_col = p["sun_col"]
		_cur_sun_energy = float(p["sun_energy"])
		_cur_sun_pitch = float(p["sun_pitch"])
		_cur_sun_yaw = float(p["sun_yaw"])
		_cur_fog_col = p["fog_col"]
		_cur_fog_dens = float(p["fog_dens"])
		_cur_amb_energy = float(p["amb_energy"])
		_cur_amb_col = _cur_fog_col.lerp(Color.WHITE, 0.28)
		_push_env_values()

	_sync_audio_and_particles()


func _sync_audio_and_particles() -> void:
	var outdoor: bool = not GameManager.inside_tunnel
	var p: Dictionary = PHASES[maxi(0, _active_phase)]
	if _rain_fx:
		_rain_fx.emitting = outdoor and bool(p["rain"])
	if _fog_fx:
		_fog_fx.emitting = outdoor and bool(p["fog_puff"])

	var audio_file: String = str(p["audio"]) if outdoor else "IndoorAmbience.ogg"
	var audio_path: String = "res://assets/03_skybox_weather/weather_audio/" + audio_file
	if ResourceLoader.exists(audio_path):
		var st: AudioStream = load(audio_path)
		if st and _ambient_player.stream != st:
			_ambient_player.stream = st
			_ambient_player.play()


func _push_env_values() -> void:
	if sun_light:
		if GameManager.inside_tunnel:
			sun_light.light_energy = 0.04
		else:
			sun_light.light_color = _cur_sun_col.lerp(Color(0.85, 0.92, 1.0), clampf(_flash_energy * 0.35, 0.0, 0.8))
			sun_light.light_energy = _cur_sun_energy + _flash_energy
			sun_light.rotation_degrees = Vector3(_cur_sun_pitch, _cur_sun_yaw, 0.0)
	if _env:
		if GameManager.inside_tunnel:
			_env.fog_light_color = Color(0.05, 0.06, 0.08)
			_env.fog_density = 0.014
			_env.ambient_light_color = Color(0.16, 0.18, 0.22)
			_env.ambient_light_energy = 0.26
		else:
			_env.fog_light_color = _cur_fog_col
			_env.fog_density = _cur_fog_dens
			_env.ambient_light_color = _cur_amb_col
			_env.ambient_light_energy = _cur_amb_energy + _flash_energy * 0.18


func _process(delta: float) -> void:
	global_position = GameManager.player_world_pos + Vector3(0.0, 12.0, 0.0)

	_cycle_time += delta
	var total_dur: float = PHASE_DURATION * float(PHASES.size())
	var wrapped: float = fposmod(_cycle_time, total_dur)
	var target_idx: int = int(floor(wrapped / PHASE_DURATION)) % PHASES.size()
	if target_idx != _active_phase:
		_enter_phase(target_idx, false)

	var indoor: bool = GameManager.inside_tunnel
	if indoor != _last_indoor_state:
		_last_indoor_state = indoor
		_sync_audio_and_particles()

	var p: Dictionary = PHASES[maxi(0, _active_phase)]
	var t_lerp: float = minf(1.0, delta * 0.45)
	_cur_sun_col = _cur_sun_col.lerp(p["sun_col"], t_lerp)
	_cur_sun_energy = lerpf(_cur_sun_energy, float(p["sun_energy"]), t_lerp)
	_cur_sun_pitch = lerpf(_cur_sun_pitch, float(p["sun_pitch"]), t_lerp)
	_cur_sun_yaw = lerpf(_cur_sun_yaw, float(p["sun_yaw"]), t_lerp)
	_cur_fog_col = _cur_fog_col.lerp(p["fog_col"], t_lerp)
	_cur_fog_dens = lerpf(_cur_fog_dens, float(p["fog_dens"]), t_lerp)
	_cur_amb_energy = lerpf(_cur_amb_energy, float(p["amb_energy"]), t_lerp)
	_cur_amb_col = _cur_fog_col.lerp(Color.WHITE, 0.28)

	# Atmospheric lightning flash during Rain Storm phase!
	if _active_phase == 1 and not indoor:
		_lightning_timer -= delta
		if _lightning_timer <= 0.0:
			_flash_energy = randf_range(1.9, 3.1)
			_lightning_timer = randf_range(5.5, 11.5)
	_flash_energy = maxf(0.0, _flash_energy - delta * 6.5)

	_push_env_values()
