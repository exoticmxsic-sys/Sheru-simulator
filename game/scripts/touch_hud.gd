extends CanvasLayer

const WorldMapData := preload("res://scripts/world_map_data.gd")
const TacticalMapScript := preload("res://scripts/tactical_map_overlay.gd")

var player: Node = null

var _hp_bar: ProgressBar
var _stamina_bar: ProgressBar
var _batt_bar: ProgressBar
var _zone_lbl: Label
var _meta_lbl: Label
var _msg_lbl: Label
var _msg_timer: float = 0.0

var _joy_bg: Control
var _joy_knob: Control
var _joy_knob_home := Vector2(54, 54)
var _joy_touch_id: int = -1
var _joy_center: Vector2 = Vector2.ZERO
var _joy_radius: float = 70.0
var _look_touch_id: int = -1

var _minimap_panel: Control
var _map_overlay: Control
var _cam_btn: Button
var _light_btn: Button
var _sprint_btn: Button
var _biome_btn: Button
var _weather_btn: Button
var _portal_btn: Button

var _compass_label: Label
var _wind_arrow_ui: TextureRect
var _blood_overlay: TextureRect
var _blood_alpha: float = 0.0
var _tunnel_target_xz: Vector2 = Vector2.ZERO

var _ui_player: AudioStreamPlayer
var _step_player: AudioStreamPlayer
var _sfx_map: Dictionary = {}
var _step_streams: Array[AudioStream] = []
var _last_hp: float = 100.0


func _ready() -> void:
	_setup_audio()
	_build_hud()
	_map_overlay = Control.new()
	_map_overlay.set_script(TacticalMapScript)
	add_child(_map_overlay)
	GameManager.connect("stats_changed", _refresh_bars)
	GameManager.connect("status_message", _show_toast)
	GameManager.connect("zone_changed", _on_zone_changed)
	GameManager.connect("biome_changed", _on_biome_changed)
	GameManager.connect("weather_changed", _on_weather_changed)
	GameManager.connect("ui_sfx", _on_ui_sfx)
	GameManager.connect("footstep_triggered", _on_footstep)
	GameManager.connect("map_toggled", _on_map_toggled)
	_refresh_bars()


func bind_player(p: Node) -> void:
	player = p


func set_tunnel_target(xz: Vector2) -> void:
	_tunnel_target_xz = xz


func _load_tex(path: String) -> Texture2D:
	if ResourceLoader.exists(path):
		return load(path) as Texture2D
	return null


func _setup_audio() -> void:
	_ui_player = AudioStreamPlayer.new()
	_ui_player.volume_db = -6.0
	add_child(_ui_player)

	_step_player = AudioStreamPlayer.new()
	_step_player.volume_db = -10.0
	add_child(_step_player)

	var sfx_paths := {
		"beep": "res://assets/04_controls_hud/audio/ShortBeep.ogg",
		"swoosh": "res://assets/04_controls_hud/audio/Swoosh1.ogg",
		"success": "res://assets/04_controls_hud/audio/Success_6.ogg",
		"error": "res://assets/04_controls_hud/audio/Error_4.ogg",
	}
	for k in sfx_paths.keys():
		if ResourceLoader.exists(sfx_paths[k]):
			_sfx_map[k] = load(sfx_paths[k])

	for fn: String in [
		"Footsteps_Concrete_Running.ogg",
		"Footsteps_Concrete_Running_2.ogg",
		"Footsteps_Concrete_Running_3.ogg",
		"Footsteps_Concrete_Running_4.ogg",
	]:
		var p: String = "res://assets/04_controls_hud/audio/" + fn
		if ResourceLoader.exists(p):
			_step_streams.append(load(p))


func _build_hud() -> void:
	# Fullscreen low-HP vignette overlay from Pack 04
	var blood_tex := _load_tex("res://assets/04_controls_hud/controls/BloodSplatter.png")
	if blood_tex:
		_blood_overlay = TextureRect.new()
		_blood_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
		_blood_overlay.texture = blood_tex
		_blood_overlay.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_blood_overlay.modulate = Color(1, 1, 1, 0.0)
		_blood_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(_blood_overlay)

	# Top-Left Survival Card
	var status_panel := PanelContainer.new()
	status_panel.position = Vector2(16, 14)
	status_panel.custom_minimum_size = Vector2(264, 106)
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.05, 0.07, 0.11, 0.76)
	sb.border_color = Color(0.90, 0.70, 0.25, 0.85)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(10)
	sb.content_margin_left = 10
	sb.content_margin_right = 10
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	status_panel.add_theme_stylebox_override("panel", sb)
	add_child(status_panel)

	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 5)
	status_panel.add_child(vbox)

	_zone_lbl = Label.new()
	_zone_lbl.text = "Z1: Collapsed Start Tunnel"
	_zone_lbl.add_theme_font_size_override("font_size", 13)
	_zone_lbl.add_theme_color_override("font_color", Color(1.0, 0.84, 0.36))
	vbox.add_child(_zone_lbl)

	_meta_lbl = Label.new()
	_meta_lbl.text = "GRID: E10  |  FUSES: 0/3  |  SURFACE"
	_meta_lbl.add_theme_font_size_override("font_size", 11)
	_meta_lbl.add_theme_color_override("font_color", Color(0.72, 0.94, 0.84))
	vbox.add_child(_meta_lbl)

	_hp_bar = _make_bar(vbox, "HP", Color(0.86, 0.22, 0.22))
	_stamina_bar = _make_bar(vbox, "STA", Color(0.24, 0.82, 0.45))
	_batt_bar = _make_bar(vbox, "BAT", Color(0.26, 0.76, 0.96))

	var top_bar := VBoxContainer.new()
	top_bar.anchor_left = 0.5
	top_bar.anchor_right = 0.5
	top_bar.offset_left = -280
	top_bar.offset_right = 280
	top_bar.offset_top = 12
	top_bar.add_theme_constant_override("separation", 6)
	top_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(top_bar)

	var compass_panel := PanelContainer.new()
	compass_panel.custom_minimum_size = Vector2(300, 32)
	compass_panel.add_theme_stylebox_override("panel", sb)
	compass_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top_bar.add_child(compass_panel)

	var compass_bg := _load_tex("res://assets/04_controls_hud/controls/CompassSpinningWheelBg.png")
	if compass_bg:
		var ctex := TextureRect.new()
		ctex.texture = compass_bg
		ctex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		ctex.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		ctex.modulate = Color(1, 1, 1, 0.35)
		ctex.mouse_filter = Control.MOUSE_FILTER_IGNORE
		compass_panel.add_child(ctex)

	_compass_label = Label.new()
	_compass_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_compass_label.add_theme_font_size_override("font_size", 14)
	_compass_label.add_theme_color_override("font_color", Color(0.95, 0.92, 0.78))
	_compass_label.text = "N   0°"
	compass_panel.add_child(_compass_label)

	var pill_row := HBoxContainer.new()
	pill_row.alignment = BoxContainer.ALIGNMENT_CENTER
	pill_row.add_theme_constant_override("separation", 6)
	top_bar.add_child(pill_row)

	_biome_btn = _make_pill_btn(pill_row, "BIOME: Forest", func():
		GameManager.cycle_biome()
	)
	_weather_btn = _make_pill_btn(pill_row, "MOSAM: Clear", func():
		GameManager.cycle_weather()
	)
	_make_pill_btn(pill_row, "MAP [M]", func():
		GameManager.toggle_map()
	)
	_portal_btn = _make_pill_btn(pill_row, "GO Z2 HUB", func():
		GameManager.teleport_to_tunnel_portal()
	)

	_msg_lbl = Label.new()
	_msg_lbl.anchor_left = 0.5
	_msg_lbl.anchor_right = 0.5
	_msg_lbl.offset_left = -320
	_msg_lbl.offset_right = 320
	_msg_lbl.offset_top = 88
	_msg_lbl.offset_bottom = 122
	_msg_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_msg_lbl.add_theme_font_size_override("font_size", 15)
	_msg_lbl.add_theme_color_override("font_color", Color(1.0, 0.95, 0.75))
	_msg_lbl.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.92))
	_msg_lbl.add_theme_constant_override("outline_size", 4)
	_msg_lbl.text = "2km x 2km Blueprint Ready! Open MAP to see Zones Z1-Z10 & Collect 3 Fuses!"
	_msg_timer = 5.5
	_msg_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_msg_lbl)

	var cross := ColorRect.new()
	cross.color = Color(1.0, 1.0, 1.0, 0.65)
	cross.size = Vector2(4, 4)
	cross.anchor_left = 0.5
	cross.anchor_top = 0.5
	cross.offset_left = -2
	cross.offset_top = -2
	cross.offset_right = 2
	cross.offset_bottom = 2
	cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(cross)

	var mm_wrap := PanelContainer.new()
	mm_wrap.anchor_left = 1.0
	mm_wrap.anchor_right = 1.0
	mm_wrap.offset_left = -152
	mm_wrap.offset_top = 14
	mm_wrap.offset_right = -16
	mm_wrap.offset_bottom = 150
	mm_wrap.add_theme_stylebox_override("panel", sb)
	add_child(mm_wrap)

	_minimap_panel = _MinimapDraw.new()
	_minimap_panel.custom_minimum_size = Vector2(114, 114)
	_minimap_panel.target_xz = _tunnel_target_xz
	mm_wrap.add_child(_minimap_panel)

	var mm_tap := Button.new()
	mm_tap.flat = true
	mm_tap.set_anchors_preset(Control.PRESET_FULL_RECT)
	mm_tap.pressed.connect(func(): GameManager.toggle_map())
	mm_wrap.add_child(mm_tap)

	var wind_bg_tex := _load_tex("res://assets/03_skybox_weather/weather_vfx/wind_compass.png")
	var wind_arr_tex := _load_tex("res://assets/03_skybox_weather/weather_vfx/wind_arrow.png")
	if wind_bg_tex:
		var wind_box := Control.new()
		wind_box.anchor_left = 1.0
		wind_box.anchor_right = 1.0
		wind_box.offset_left = -74
		wind_box.offset_top = 158
		wind_box.offset_right = -18
		wind_box.offset_bottom = 214
		wind_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(wind_box)

		var wbg := TextureRect.new()
		wbg.texture = wind_bg_tex
		wbg.set_anchors_preset(Control.PRESET_FULL_RECT)
		wbg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		wbg.modulate = Color(1, 1, 1, 0.85)
		wind_box.add_child(wbg)

		if wind_arr_tex:
			_wind_arrow_ui = TextureRect.new()
			_wind_arrow_ui.texture = wind_arr_tex
			_wind_arrow_ui.set_anchors_preset(Control.PRESET_FULL_RECT)
			_wind_arrow_ui.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			_wind_arrow_ui.pivot_offset = Vector2(28, 28)
			wind_box.add_child(_wind_arrow_ui)

	# Bottom-Left Pack 04 Virtual Joystick
	_joy_bg = Control.new()
	_joy_bg.anchor_top = 1.0
	_joy_bg.anchor_bottom = 1.0
	_joy_bg.offset_left = 30
	_joy_bg.offset_top = -196
	_joy_bg.offset_right = 196
	_joy_bg.offset_bottom = -30
	_joy_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_joy_bg)

	var jbg_tex := _load_tex("res://assets/04_controls_hud/controls/JoystickBG.png")
	if jbg_tex:
		var tr := TextureRect.new()
		tr.texture = jbg_tex
		tr.size = Vector2(166, 166)
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.modulate = Color(1, 1, 1, 0.72)
		tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_joy_bg.add_child(tr)
	else:
		var ring := Panel.new()
		ring.size = Vector2(166, 166)
		ring.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_joy_bg.add_child(ring)

	var jh_tex := _load_tex("res://assets/04_controls_hud/controls/Atlas_JoystickHandle.png")
	if jh_tex:
		var trk := TextureRect.new()
		trk.texture = jh_tex
		trk.size = Vector2(58, 58)
		trk.position = _joy_knob_home
		trk.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		trk.modulate = Color(1, 0.95, 0.82, 0.88)
		trk.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_joy_bg.add_child(trk)
		_joy_knob = trk
	else:
		var cr := ColorRect.new()
		cr.size = Vector2(58, 58)
		cr.position = _joy_knob_home
		cr.color = Color(1.0, 0.82, 0.32, 0.72)
		cr.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_joy_bg.add_child(cr)
		_joy_knob = cr

	# Bottom-Right Pack 04 Action Buttons
	var btn_anchor := Control.new()
	btn_anchor.anchor_left = 1.0
	btn_anchor.anchor_top = 1.0
	btn_anchor.anchor_right = 1.0
	btn_anchor.anchor_bottom = 1.0
	btn_anchor.offset_left = -356
	btn_anchor.offset_top = -236
	btn_anchor.offset_right = -16
	btn_anchor.offset_bottom = -16
	btn_anchor.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(btn_anchor)

	_cam_btn = _make_icon_btn(btn_anchor, "CAM TPS", "Atlas_Eye.png", "Atlas_ButtonRound2.png", Vector2(246, 0), Vector2(88, 60), func():
		if player:
			player.toggle_camera()
			GameManager.play_ui_sfx("beep")
			_cam_btn.text = "CAM FPS" if player.cam_mode == 1 else "CAM TPS"
	)
	_light_btn = _make_icon_btn(btn_anchor, "LIGHT", "Atlas_Aim.png", "Atlas_ButtonRound3.png", Vector2(150, 0), Vector2(88, 60), func():
		if player:
			player.cycle_light()
			GameManager.play_ui_sfx("beep")
	)
	_make_icon_btn(btn_anchor, "CHALK", "Atlas_Mark.png", "Atlas_ButtonRound5.png", Vector2(54, 0), Vector2(88, 60), func():
		if player:
			player.mark_chalk()
	)
	_make_icon_btn(btn_anchor, "USE", "Atlas_Hand.png", "Atlas_ButtonRound1.png", Vector2(150, 74), Vector2(88, 62), func():
		if player:
			player.try_interact()
	)
	_make_icon_btn(btn_anchor, "JUMP", "Atlas_Jump.png", "Atlas_ButtonRound4.png", Vector2(246, 74), Vector2(88, 62), func():
		if player:
			player.trigger_jump()
			GameManager.play_ui_sfx("swoosh")
	)
	_make_icon_btn(btn_anchor, "CROUCH", "Atlas_Crouch.png", "Atlas_ButtonRound5.png", Vector2(150, 148), Vector2(88, 60), func():
		if player:
			player.toggle_crouch()
			GameManager.play_ui_sfx("beep")
	)
	_sprint_btn = _make_icon_btn(btn_anchor, "SPRINT", "Atlas_Run.png", "Atlas_ButtonRound2.png", Vector2(246, 148), Vector2(88, 60), func():
		GameManager.sprint_held = not GameManager.sprint_held
		GameManager.play_ui_sfx("beep")
		_sprint_btn.text = "RUN ON" if GameManager.sprint_held else "SPRINT"
	)


func _make_bar(parent: Control, prefix: String, col: Color) -> ProgressBar:
	var hb := HBoxContainer.new()
	parent.add_child(hb)
	var lbl := Label.new()
	lbl.text = prefix
	lbl.custom_minimum_size = Vector2(36, 16)
	lbl.add_theme_font_size_override("font_size", 12)
	hb.add_child(lbl)

	var bar := ProgressBar.new()
	bar.custom_minimum_size = Vector2(194, 15)
	bar.max_value = 100.0
	bar.value = 100.0
	bar.show_percentage = false
	var fill := StyleBoxFlat.new()
	fill.bg_color = col
	fill.set_corner_radius_all(4)
	bar.add_theme_stylebox_override("fill", fill)
	hb.add_child(bar)
	return bar


func _make_pill_btn(parent: Control, title: String, on_press: Callable) -> Button:
	var b := Button.new()
	b.text = title
	b.custom_minimum_size = Vector2(130, 30)
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.08, 0.12, 0.18, 0.84)
	st.border_color = Color(0.95, 0.78, 0.30, 0.9)
	st.set_border_width_all(2)
	st.set_corner_radius_all(14)
	b.add_theme_stylebox_override("normal", st)
	b.add_theme_font_size_override("font_size", 12)
	b.pressed.connect(on_press)
	parent.add_child(b)
	return b


func _make_icon_btn(parent: Control, title: String, icon_file: String, bg_file: String, pos: Vector2, sz: Vector2, on_press: Callable) -> Button:
	var wrap := Control.new()
	wrap.position = pos
	wrap.size = sz
	wrap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(wrap)

	var bg_tex := _load_tex("res://assets/04_controls_hud/controls/" + bg_file)
	if bg_tex:
		var bgt := TextureRect.new()
		bgt.texture = bg_tex
		bgt.set_anchors_preset(Control.PRESET_FULL_RECT)
		bgt.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		bgt.modulate = Color(1, 1, 1, 0.78)
		bgt.mouse_filter = Control.MOUSE_FILTER_IGNORE
		wrap.add_child(bgt)

	var b := Button.new()
	b.text = title
	b.set_anchors_preset(Control.PRESET_FULL_RECT)
	var icon_tex := _load_tex("res://assets/04_controls_hud/controls/" + icon_file)
	if icon_tex:
		b.icon = icon_tex
		b.expand_icon = true
		b.icon_alignment = HORIZONTAL_ALIGNMENT_LEFT

	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(0.05, 0.08, 0.14, 0.55)
	normal.border_color = Color(0.95, 0.78, 0.28, 0.72)
	normal.set_border_width_all(1)
	normal.set_corner_radius_all(16)
	b.add_theme_stylebox_override("normal", normal)
	var pressed := normal.duplicate()
	pressed.bg_color = Color(0.92, 0.68, 0.18, 0.85)
	b.add_theme_stylebox_override("pressed", pressed)
	b.add_theme_font_size_override("font_size", 11)
	b.pressed.connect(on_press)
	wrap.add_child(b)
	return b


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_M:
		GameManager.toggle_map()
		return
	if GameManager.map_open:
		return
	if event is InputEventScreenTouch:
		var vp_w: float = get_viewport().get_visible_rect().size.x
		if event.pressed:
			if event.position.x < vp_w * 0.42 and _joy_touch_id == -1:
				_joy_touch_id = event.index
				_joy_center = _joy_bg.global_position + Vector2(83, 83)
				_update_joystick(event.position)
			elif event.position.x >= vp_w * 0.42 and _look_touch_id == -1:
				_look_touch_id = event.index
		else:
			if event.index == _joy_touch_id:
				_joy_touch_id = -1
				GameManager.virtual_move = Vector2.ZERO
				_joy_knob.position = _joy_knob_home
			elif event.index == _look_touch_id:
				_look_touch_id = -1
	elif event is InputEventScreenDrag:
		if event.index == _joy_touch_id:
			_update_joystick(event.position)
		elif event.index == _look_touch_id:
			GameManager.look_delta += event.relative


func _update_joystick(touch_pos: Vector2) -> void:
	var d := touch_pos - _joy_center
	if d.length() > _joy_radius:
		d = d.normalized() * _joy_radius
	_joy_knob.position = _joy_knob_home + d
	GameManager.virtual_move = d / _joy_radius


func _process(delta: float) -> void:
	if _msg_timer > 0.0:
		_msg_timer -= delta
		if _msg_timer <= 0.0:
			_msg_lbl.text = ""

	if _compass_label:
		var deg: int = int(fposmod(-rad_to_deg(GameManager.player_yaw), 360.0))
		var dirs := PackedStringArray(["N", "NE", "E", "SE", "S", "SW", "W", "NW"])
		var card: String = dirs[int(round(deg / 45.0)) % 8]
		var wp_xz: Vector2 = GameManager.active_waypoint_xz
		var p_xz := Vector2(GameManager.player_world_pos.x, GameManager.player_world_pos.z)
		var dist_m: int = int(round(p_xz.distance_to(wp_xz)))
		_compass_label.text = "%s %03d°  |  %s  %dm" % [card, deg, GameManager.current_grid_cell, dist_m]

	if _wind_arrow_ui:
		_wind_arrow_ui.rotation = GameManager.wind_angle - GameManager.player_yaw

	if _blood_overlay and _blood_alpha > 0.0:
		_blood_alpha = maxf(0.0, _blood_alpha - delta * 0.85)
		_blood_overlay.modulate.a = _blood_alpha

	if _minimap_panel:
		_minimap_panel.p_pos = Vector2(GameManager.player_world_pos.x, GameManager.player_world_pos.z)
		_minimap_panel.p_yaw = GameManager.player_yaw
		_minimap_panel.target_xz = GameManager.active_waypoint_xz
		_minimap_panel.inside_ug = GameManager.inside_tunnel
		_minimap_panel.ug_zone_id = GameManager.current_zone_id
		_minimap_panel.queue_redraw()


func _refresh_bars() -> void:
	if _hp_bar:
		if GameManager.health < _last_hp:
			_blood_alpha = 0.72
		_last_hp = GameManager.health
		_hp_bar.value = GameManager.health
	if _stamina_bar:
		_stamina_bar.value = GameManager.stamina
	if _batt_bar:
		_batt_bar.value = GameManager.battery
	if _meta_lbl:
		var layer_txt: String = "UNDERGROUND" if GameManager.inside_tunnel else "SURFACE"
		_meta_lbl.text = "GRID: %s  |  FUSES: %d/%d  |  %s" % [GameManager.current_grid_cell, GameManager.fuse_collected, GameManager.fuse_required, layer_txt]
	if _portal_btn:
		_portal_btn.text = "EXIT SURFACE" if GameManager.inside_tunnel else "GO Z2 HUB"


func _on_map_toggled(is_open: bool) -> void:
	if _map_overlay:
		_map_overlay.visible = is_open
	if is_open:
		_joy_touch_id = -1
		_look_touch_id = -1
		_joy_knob.position = _joy_knob_home


func _on_zone_changed(zname: String) -> void:
	if _zone_lbl:
		_zone_lbl.text = zname


func _on_biome_changed(idx: int) -> void:
	if _biome_btn:
		_biome_btn.text = "BIOME: " + GameManager.BIOME_NAMES[idx].split(" ")[0]


func _on_weather_changed(idx: int) -> void:
	if _weather_btn:
		_weather_btn.text = "MOSAM: " + GameManager.WEATHER_NAMES[idx].split(" ")[0]


func _on_ui_sfx(key: String) -> void:
	if _ui_player and _sfx_map.has(key):
		_ui_player.stream = _sfx_map[key]
		_ui_player.play()


func _on_footstep(sprinting: bool) -> void:
	if _step_player and _step_streams.size() > 0:
		_step_player.stream = _step_streams[randi() % _step_streams.size()]
		_step_player.pitch_scale = 1.18 if sprinting else randf_range(0.92, 1.05)
		_step_player.play()


func _show_toast(msg: String) -> void:
	if _msg_lbl:
		_msg_lbl.text = msg
		_msg_timer = 3.5


class _MinimapDraw extends Control:
	var p_pos: Vector2 = Vector2.ZERO
	var p_yaw: float = 0.0
	var target_xz: Vector2 = Vector2.ZERO
	var inside_ug: bool = false
	var ug_zone_id: String = "Z1"

	func _draw() -> void:
		var c: Vector2 = size * 0.5
		var rad: float = 52.0
		var world_ref: Vector2 = p_pos
		if inside_ug:
			world_ref = WorldMapData.get_zone_surface_xz(ug_zone_id)
		var sc: float = 0.14

		draw_circle(c, rad, Color(0.11, 0.15, 0.12, 0.92) if not inside_ug else Color(0.06, 0.08, 0.14, 0.94))

		var rpts: PackedVector2Array = WorldMapData.get_river_grid_points()
		for i in range(rpts.size() - 1):
			var a: Vector2 = ((rpts[i] * WorldMapData.CELL_SIZE) - world_ref).rotated(p_yaw) * sc
			var b: Vector2 = ((rpts[i + 1] * WorldMapData.CELL_SIZE) - world_ref).rotated(p_yaw) * sc
			if a.length() < rad * 1.4 or b.length() < rad * 1.4:
				draw_line(c + a.limit_length(rad - 2.0), c + b.limit_length(rad - 2.0), Color(0.26, 0.62, 0.88, 0.72), 2.5)

		for z_var in WorldMapData.get_zones():
			var z: Dictionary = z_var
			var zg: Vector2 = z["grid"]
			var zxz: Vector2 = WorldMapData.grid_to_xz(zg.x, zg.y)
			var rel_z: Vector2 = (zxz - world_ref).rotated(p_yaw) * sc
			if rel_z.length() <= rad - 5.0:
				var zcol: Color = z["color"]
				draw_circle(c + rel_z, 3.6, zcol)

		var rel: Vector2 = (target_xz - world_ref).rotated(p_yaw) * sc
		if rel.length() > rad - 6.0:
			rel = rel.normalized() * (rad - 6.0)
		draw_circle(c + rel, 4.8, Color(0.18, 0.98, 0.56))

		draw_arc(c, rad, 0.0, TAU, 40, Color(0.92, 0.72, 0.28, 0.88), 2.0)
		draw_colored_polygon(PackedVector2Array([
			c + Vector2(0, -8),
			c + Vector2(5.5, 6),
			c + Vector2(-5.5, 6),
		]), Color(1.0, 0.88, 0.35))
		draw_string(ThemeDB.fallback_font, Vector2(c.x - 12.0, size.y - 4.0), "MAP", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.98, 0.86, 0.45))
