extends CanvasLayer

const WorldMapData := preload("res://scripts/world_map_data.gd")
const TacticalMapScript := preload("res://scripts/tactical_map_overlay.gd")
const StoryIntroScript := preload("res://scripts/story_intro.gd")

var player: Node = null

var _hp_bar: ProgressBar
var _stamina_bar: ProgressBar
var _batt_bar: ProgressBar
var _zone_lbl: Label
var _meta_lbl: Label
var _weather_badge: Label
var _msg_lbl: Label
var _msg_timer: float = 0.0

const JOY_SIZE: float = 184.0
const KNOB_SIZE: float = 76.0
const JOY_RADIUS: float = 64.0
var _joy_bg: Control
var _joy_knob: Control
var _joy_touch_id: int = -1
var _joy_center: Vector2 = Vector2.ZERO
var _look_touch_id: int = -1

var _minimap_panel: Control
var _minimap_timer: float = 0.0
var _map_overlay: Control
var _story_overlay: Control
var _cam_lbl: Label
var _sprint_lbl: Label
var _spot_btn: Button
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
	_map_overlay.visible = false
	add_child(_map_overlay)

	_story_overlay = Control.new()
	_story_overlay.set_script(StoryIntroScript)
	_story_overlay.visible = false
	add_child(_story_overlay)

	GameManager.connect("stats_changed", _refresh_bars)
	GameManager.connect("status_message", _show_toast)
	GameManager.connect("zone_changed", _on_zone_changed)
	GameManager.connect("weather_changed", _on_weather_changed)
	GameManager.connect("ui_sfx", _on_ui_sfx)
	GameManager.connect("footstep_triggered", _on_footstep)
	GameManager.connect("map_toggled", _on_map_toggled)
	GameManager.connect("story_requested", _on_story_requested)
	_refresh_bars()
	_on_weather_changed(GameManager.current_weather_name)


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

	var sfx_paths: Dictionary = {
		"beep": "res://assets/04_controls_hud/audio/ShortBeep.ogg",
		"swoosh": "res://assets/04_controls_hud/audio/Swoosh1.ogg",
		"success": "res://assets/04_controls_hud/audio/Success_6.ogg",
		"error": "res://assets/04_controls_hud/audio/Error_4.ogg",
	}
	for k in sfx_paths.keys():
		var p: String = str(sfx_paths[k])
		if ResourceLoader.exists(p):
			_sfx_map[k] = load(p)

	for fn: String in [
		"Footsteps_Concrete_Running.ogg",
		"Footsteps_Concrete_Running_2.ogg",
		"Footsteps_Concrete_Running_3.ogg",
		"Footsteps_Concrete_Running_4.ogg",
	]:
		var fp: String = "res://assets/04_controls_hud/audio/" + fn
		if ResourceLoader.exists(fp):
			_step_streams.append(load(fp))


func _build_hud() -> void:
	# Fullscreen low-HP vignette overlay from Pack 04
	var blood_tex: Texture2D = _load_tex("res://assets/04_controls_hud/controls/BloodSplatter.png")
	if blood_tex:
		_blood_overlay = TextureRect.new()
		_blood_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
		_blood_overlay.texture = blood_tex
		_blood_overlay.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_blood_overlay.modulate = Color(1, 1, 1, 0.0)
		_blood_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(_blood_overlay)

	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.05, 0.07, 0.10, 0.78)
	sb.border_color = Color(0.88, 0.68, 0.25, 0.80)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(10)
	sb.content_margin_left = 10
	sb.content_margin_right = 10
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8

	# Top-Left Survival Card
	var status_panel := PanelContainer.new()
	status_panel.position = Vector2(18, 14)
	status_panel.custom_minimum_size = Vector2(268, 112)
	status_panel.add_theme_stylebox_override("panel", sb)
	add_child(status_panel)

	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 4)
	status_panel.add_child(vbox)

	_zone_lbl = Label.new()
	_zone_lbl.text = "Z1: Collapsed Start Tunnel"
	_zone_lbl.add_theme_font_size_override("font_size", 13)
	_zone_lbl.add_theme_color_override("font_color", Color(1.0, 0.85, 0.36))
	vbox.add_child(_zone_lbl)

	_meta_lbl = Label.new()
	_meta_lbl.text = "GRID: D10  |  FUSES: 0/3  |  SURFACE"
	_meta_lbl.add_theme_font_size_override("font_size", 11)
	_meta_lbl.add_theme_color_override("font_color", Color(0.76, 0.92, 0.84))
	vbox.add_child(_meta_lbl)

	_hp_bar = _make_bar(vbox, "HP", Color(0.86, 0.22, 0.22))
	_stamina_bar = _make_bar(vbox, "STA", Color(0.24, 0.82, 0.45))
	_batt_bar = _make_bar(vbox, "BAT", Color(0.26, 0.76, 0.96))

	# Top-Center Compass + Auto-Weather Status + Action Pills (NO biome/weather switchers!)
	var top_bar := VBoxContainer.new()
	top_bar.anchor_left = 0.5
	top_bar.anchor_right = 0.5
	top_bar.offset_left = -300
	top_bar.offset_right = 300
	top_bar.offset_top = 12
	top_bar.add_theme_constant_override("separation", 5)
	top_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(top_bar)

	var compass_panel := PanelContainer.new()
	compass_panel.custom_minimum_size = Vector2(320, 32)
	compass_panel.add_theme_stylebox_override("panel", sb)
	compass_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top_bar.add_child(compass_panel)

	var compass_bg: Texture2D = _load_tex("res://assets/04_controls_hud/controls/CompassSpinningWheelBg.png")
	if compass_bg:
		var ctex := TextureRect.new()
		ctex.texture = compass_bg
		ctex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		ctex.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		ctex.modulate = Color(1, 1, 1, 0.30)
		ctex.mouse_filter = Control.MOUSE_FILTER_IGNORE
		compass_panel.add_child(ctex)

	_compass_label = Label.new()
	_compass_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_compass_label.add_theme_font_size_override("font_size", 14)
	_compass_label.add_theme_color_override("font_color", Color(0.96, 0.93, 0.80))
	_compass_label.text = "N 000°"
	compass_panel.add_child(_compass_label)

	var pill_row := HBoxContainer.new()
	pill_row.alignment = BoxContainer.ALIGNMENT_CENTER
	pill_row.add_theme_constant_override("separation", 8)
	top_bar.add_child(pill_row)

	_spot_btn = _make_pill_btn(pill_row, "NEXT SPOT (1/17)", func():
		GameManager.cycle_next_tour_spot()
	)
	_make_pill_btn(pill_row, "MAP [M]", func():
		GameManager.toggle_map()
	)
	_make_pill_btn(pill_row, "STORY", func():
		GameManager.request_story_replay()
	)
	_portal_btn = _make_pill_btn(pill_row, "GO Z2 HUB", func():
		GameManager.teleport_to_tunnel_portal()
	)

	# Read-only dynamic weather pill
	_weather_badge = Label.new()
	_weather_badge.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_weather_badge.add_theme_font_size_override("font_size", 11)
	_weather_badge.add_theme_color_override("font_color", Color(0.76, 0.86, 0.98))
	_weather_badge.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	_weather_badge.add_theme_constant_override("outline_size", 3)
	_weather_badge.text = "AUTO WEATHER: OVERCAST MIST"
	top_bar.add_child(_weather_badge)

	_msg_lbl = Label.new()
	_msg_lbl.anchor_left = 0.5
	_msg_lbl.anchor_right = 0.5
	_msg_lbl.offset_left = -330
	_msg_lbl.offset_right = 330
	_msg_lbl.offset_top = 112
	_msg_lbl.offset_bottom = 148
	_msg_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_msg_lbl.add_theme_font_size_override("font_size", 16)
	_msg_lbl.add_theme_color_override("font_color", Color(1.0, 0.94, 0.72))
	_msg_lbl.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.94))
	_msg_lbl.add_theme_constant_override("outline_size", 4)
	_msg_lbl.text = "Sector 7 Ready! Use NEXT SPOT to tour the whole 2km map."
	_msg_timer = 5.5
	_msg_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_msg_lbl)

	# Center Reticle
	var cross := ColorRect.new()
	cross.color = Color(1.0, 1.0, 1.0, 0.65)
	cross.anchor_left = 0.5
	cross.anchor_top = 0.5
	cross.offset_left = -2
	cross.offset_top = -2
	cross.offset_right = 2
	cross.offset_bottom = 2
	cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(cross)

	# Top-Right Radar Minimap (throttled to 10 Hz!)
	var mm_wrap := PanelContainer.new()
	mm_wrap.anchor_left = 1.0
	mm_wrap.anchor_right = 1.0
	mm_wrap.offset_left = -152
	mm_wrap.offset_top = 14
	mm_wrap.offset_right = -18
	mm_wrap.offset_bottom = 148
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

	var wind_bg_tex: Texture2D = _load_tex("res://assets/03_skybox_weather/weather_vfx/wind_compass.png")
	var wind_arr_tex: Texture2D = _load_tex("res://assets/03_skybox_weather/weather_vfx/wind_arrow.png")
	if wind_bg_tex:
		var wind_box := Control.new()
		wind_box.anchor_left = 1.0
		wind_box.anchor_right = 1.0
		wind_box.offset_left = -74
		wind_box.offset_top = 156
		wind_box.offset_right = -20
		wind_box.offset_bottom = 210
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
			_wind_arrow_ui.pivot_offset = Vector2(27, 27)
			wind_box.add_child(_wind_arrow_ui)

	# Bottom-Left Virtual Joystick (safe area anchored inside screen with clean Pack 04 sprites)
	_joy_bg = Control.new()
	_joy_bg.anchor_left = 0.0
	_joy_bg.anchor_right = 0.0
	_joy_bg.anchor_top = 1.0
	_joy_bg.anchor_bottom = 1.0
	_joy_bg.offset_left = 40
	_joy_bg.offset_top = -(40.0 + JOY_SIZE)
	_joy_bg.offset_right = 40.0 + JOY_SIZE
	_joy_bg.offset_bottom = -40
	_joy_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_joy_bg)

	var jbg_tex: Texture2D = _load_tex("res://assets/04_controls_hud/controls/JoystickBG_Opaque.png")
	if jbg_tex == null:
		jbg_tex = _load_tex("res://assets/04_controls_hud/controls/JoystickBG.png")
	if jbg_tex == null:
		jbg_tex = _load_tex("res://assets/04_controls_hud/controls/Joystick.png")
	if jbg_tex:
		var tr := TextureRect.new()
		tr.texture = jbg_tex
		tr.set_anchors_preset(Control.PRESET_FULL_RECT)
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		tr.modulate = Color(1, 1, 1, 0.85)
		tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_joy_bg.add_child(tr)
	else:
		var ring := Panel.new()
		ring.set_anchors_preset(Control.PRESET_FULL_RECT)
		var rsb := StyleBoxFlat.new()
		rsb.bg_color = Color(0.08, 0.10, 0.12, 0.45)
		rsb.border_color = Color(0.92, 0.78, 0.42, 0.80)
		rsb.set_border_width_all(3)
		rsb.set_corner_radius_all(int(JOY_SIZE * 0.5))
		ring.add_theme_stylebox_override("panel", rsb)
		ring.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_joy_bg.add_child(ring)

	var jh_tex: Texture2D = _load_tex("res://assets/04_controls_hud/controls/Atlas_JoystickHandle.png")
	var home := Vector2((JOY_SIZE - KNOB_SIZE) * 0.5, (JOY_SIZE - KNOB_SIZE) * 0.5)
	if jh_tex:
		var trk := TextureRect.new()
		trk.texture = jh_tex
		trk.size = Vector2(KNOB_SIZE, KNOB_SIZE)
		trk.position = home
		trk.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		trk.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		trk.modulate = Color(1, 0.96, 0.88, 0.94)
		trk.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_joy_bg.add_child(trk)
		_joy_knob = trk
	else:
		var kp := Panel.new()
		kp.size = Vector2(KNOB_SIZE, KNOB_SIZE)
		kp.position = home
		var ksb := StyleBoxFlat.new()
		ksb.bg_color = Color(0.95, 0.78, 0.34, 0.78)
		ksb.set_corner_radius_all(int(KNOB_SIZE * 0.5))
		kp.add_theme_stylebox_override("panel", ksb)
		kp.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_joy_bg.add_child(kp)
		_joy_knob = kp

	# Bottom-Right Big Clean Gun-Free Pack 04 Round Buttons (generous safe margins & >=14px spacing)
	var btn_anchor := Control.new()
	btn_anchor.anchor_left = 1.0
	btn_anchor.anchor_top = 1.0
	btn_anchor.anchor_right = 1.0
	btn_anchor.anchor_bottom = 1.0
	btn_anchor.offset_left = -410
	btn_anchor.offset_top = -334
	btn_anchor.offset_right = -24
	btn_anchor.offset_bottom = -22
	btn_anchor.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(btn_anchor)

	# Row 1 (upper utility arc: CHALK, LIGHT, CAMERA)
	_make_round_pack04_btn(btn_anchor, "CHALK", "DogNameEdit.png", "Atlas_ButtonRound5.png", Vector2(38, 16), 84.0, func():
		if player:
			player.mark_chalk()
	)

	_make_round_pack04_btn(btn_anchor, "LIGHT", "Fire_UI.png", "Atlas_ButtonRound3.png", Vector2(150, 4), 86.0, func():
		if player:
			player.cycle_light()
			GameManager.play_ui_sfx("beep")
	)

	var cam_res: Dictionary = _make_round_pack04_btn(btn_anchor, "TPS", "Atlas_Eye.png", "Atlas_ButtonRound2.png", Vector2(276, 4), 86.0, func():
		if player:
			player.toggle_camera()
			GameManager.play_ui_sfx("beep")
			if _cam_lbl:
				_cam_lbl.text = "FPS" if player.cam_mode == 1 else "TPS"
	)
	_cam_lbl = cam_res["label"]

	# Row 2 (primary big thumb actions: USE + JUMP)
	_make_round_pack04_btn(btn_anchor, "USE", "Atlas_Hand.png", "Atlas_ButtonRound1.png", Vector2(128, 108), 104.0, func():
		if player:
			player.try_interact()
	)

	_make_round_pack04_btn(btn_anchor, "JUMP", "Atlas_JumpArrow.png", "Atlas_ButtonRound4.png", Vector2(256, 98), 110.0, func():
		if player:
			player.trigger_jump()
			GameManager.play_ui_sfx("swoosh")
	)

	# Row 3 (bottom stance actions: CROUCH + RUN)
	_make_round_pack04_btn(btn_anchor, "CROUCH", "icon_arrow_30.png", "Atlas_ButtonRound5.png", Vector2(146, 224), 86.0, func():
		if player:
			player.toggle_crouch()
			GameManager.play_ui_sfx("beep")
	)

	var spr_res: Dictionary = _make_round_pack04_btn(btn_anchor, "RUN", "Atlas_Run.png", "Atlas_ButtonRound2.png", Vector2(268, 218), 92.0, func():
		GameManager.sprint_held = not GameManager.sprint_held
		GameManager.play_ui_sfx("beep")
		if _sprint_lbl:
			_sprint_lbl.text = "RUN ON" if GameManager.sprint_held else "RUN"
	)
	_sprint_lbl = spr_res["label"]


func _make_bar(parent: Control, prefix: String, col: Color) -> ProgressBar:
	var hb := HBoxContainer.new()
	parent.add_child(hb)
	var lbl := Label.new()
	lbl.text = prefix
	lbl.custom_minimum_size = Vector2(36, 15)
	lbl.add_theme_font_size_override("font_size", 11)
	hb.add_child(lbl)

	var bar := ProgressBar.new()
	bar.custom_minimum_size = Vector2(198, 14)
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
	b.custom_minimum_size = Vector2(118, 32)
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.06, 0.09, 0.13, 0.86)
	st.border_color = Color(0.92, 0.74, 0.28, 0.88)
	st.set_border_width_all(2)
	st.set_corner_radius_all(15)
	b.add_theme_stylebox_override("normal", st)
	var hov := st.duplicate()
	hov.bg_color = Color(0.20, 0.26, 0.34, 0.92)
	b.add_theme_stylebox_override("pressed", hov)
	b.add_theme_font_size_override("font_size", 11)
	b.pressed.connect(on_press)
	parent.add_child(b)
	return b


func _make_round_pack04_btn(parent: Control, title: String, icon_file: String, bg_file: String, pos: Vector2, diam: float, on_press: Callable) -> Dictionary:
	var wrap := Control.new()
	wrap.position = pos
	wrap.size = Vector2(diam, diam)
	wrap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(wrap)

	var bg_tex: Texture2D = _load_tex("res://assets/04_controls_hud/controls/" + bg_file)
	if bg_tex == null:
		bg_tex = _load_tex("res://assets/04_controls_hud/controls/ButtonRound1.png")
	if bg_tex:
		var bgt := TextureRect.new()
		bgt.texture = bg_tex
		bgt.set_anchors_preset(Control.PRESET_FULL_RECT)
		bgt.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		bgt.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		bgt.modulate = Color(1, 1, 1, 0.88)
		bgt.mouse_filter = Control.MOUSE_FILTER_IGNORE
		wrap.add_child(bgt)
	else:
		var fb := Panel.new()
		fb.set_anchors_preset(Control.PRESET_FULL_RECT)
		var fsb := StyleBoxFlat.new()
		fsb.bg_color = Color(0.08, 0.11, 0.16, 0.72)
		fsb.border_color = Color(0.92, 0.74, 0.30, 0.85)
		fsb.set_border_width_all(3)
		fsb.set_corner_radius_all(int(diam * 0.5))
		fb.add_theme_stylebox_override("panel", fsb)
		fb.mouse_filter = Control.MOUSE_FILTER_IGNORE
		wrap.add_child(fb)

	var icon_tex: Texture2D = _load_tex("res://assets/04_controls_hud/controls/" + icon_file)
	if icon_tex:
		var it := TextureRect.new()
		it.texture = icon_tex
		var pad: float = diam * 0.21
		it.position = Vector2(pad, pad - 4.0)
		it.size = Vector2(diam - pad * 2.0, diam - pad * 2.0)
		it.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		it.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		it.modulate = Color(1, 0.97, 0.90, 0.96)
		it.mouse_filter = Control.MOUSE_FILTER_IGNORE
		wrap.add_child(it)

	var lbl := Label.new()
	lbl.text = title
	lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl.position = Vector2(-6, diam - 20.0)
	lbl.size = Vector2(diam + 12.0, 20.0)
	lbl.add_theme_font_size_override("font_size", 11)
	lbl.add_theme_color_override("font_color", Color(1.0, 0.95, 0.82))
	lbl.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.95))
	lbl.add_theme_constant_override("outline_size", 3)
	lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	wrap.add_child(lbl)

	# Clean invisible circular hit Button on top so Pack 04 artwork shines completely unobstructed!
	var b := Button.new()
	b.flat = true
	b.focus_mode = Control.FOCUS_NONE
	b.set_anchors_preset(Control.PRESET_FULL_RECT)
	b.pressed.connect(on_press)
	b.button_down.connect(func(): wrap.modulate = Color(1.2, 1.1, 0.85, 1.0))
	b.button_up.connect(func(): wrap.modulate = Color(1, 1, 1, 1.0))
	wrap.add_child(b)
	return {"btn": b, "label": lbl}


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_M:
		GameManager.toggle_map()
		return
	if GameManager.map_open or GameManager.story_open:
		return
	if event is InputEventScreenTouch:
		var vp: Vector2 = get_viewport().get_visible_rect().size
		if event.pressed:
			# Strict bottom-left joystick capture zone so it never fights top pills or right buttons
			if event.position.x < vp.x * 0.38 and event.position.y > vp.y * 0.36 and _joy_touch_id == -1:
				_joy_touch_id = event.index
				_joy_center = _joy_bg.get_global_rect().get_center()
				_update_joystick(event.position)
			elif _look_touch_id == -1:
				_look_touch_id = event.index
		else:
			if event.index == _joy_touch_id:
				_reset_joystick()
			elif event.index == _look_touch_id:
				_look_touch_id = -1
	elif event is InputEventScreenDrag:
		if event.index == _joy_touch_id:
			_update_joystick(event.position)
		elif event.index == _look_touch_id:
			GameManager.look_delta += event.relative


func _reset_joystick() -> void:
	_joy_touch_id = -1
	GameManager.virtual_move = Vector2.ZERO
	if _joy_bg and _joy_knob:
		_joy_knob.position = (_joy_bg.size - _joy_knob.size) * 0.5


func _update_joystick(touch_pos: Vector2) -> void:
	var d: Vector2 = touch_pos - _joy_center
	if d.length() > JOY_RADIUS:
		d = d.normalized() * JOY_RADIUS
	var home: Vector2 = (_joy_bg.size - _joy_knob.size) * 0.5
	var np: Vector2 = home + d
	np.x = clampf(np.x, 0.0, maxf(0.0, _joy_bg.size.x - _joy_knob.size.x))
	np.y = clampf(np.y, 0.0, maxf(0.0, _joy_bg.size.y - _joy_knob.size.y))
	_joy_knob.position = np
	GameManager.virtual_move = d / JOY_RADIUS


func _process(delta: float) -> void:
	if _msg_timer > 0.0:
		_msg_timer -= delta
		if _msg_timer <= 0.0 and _msg_lbl:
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

	# Throttle radar minimap redraw to 10 Hz for smoother mobile FPS
	_minimap_timer -= delta
	if _minimap_panel and _minimap_timer <= 0.0:
		_minimap_timer = 0.10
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
	if _spot_btn:
		_spot_btn.text = "SPOT (%d/%d)" % [GameManager.tour_index + 1, GameManager.TOUR_SPOTS.size()]


func _on_map_toggled(is_open: bool) -> void:
	if _map_overlay:
		_map_overlay.visible = is_open
	if is_open:
		_reset_joystick()
		_look_touch_id = -1


func _on_story_requested() -> void:
	if _story_overlay and _story_overlay.has_method("open_story"):
		_reset_joystick()
		_look_touch_id = -1
		_story_overlay.open_story()


func _on_zone_changed(zname: String) -> void:
	if _zone_lbl:
		_zone_lbl.text = zname


func _on_weather_changed(wname: String) -> void:
	if _weather_badge:
		_weather_badge.text = "AUTO WEATHER: " + wname.to_upper()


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
		_msg_timer = 3.6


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

		draw_circle(c, rad, Color(0.10, 0.11, 0.10, 0.92) if not inside_ug else Color(0.06, 0.08, 0.14, 0.94))

		var rpts: PackedVector2Array = WorldMapData.get_river_grid_points()
		for i in range(rpts.size() - 1):
			var a: Vector2 = ((rpts[i] * WorldMapData.CELL_SIZE) - world_ref).rotated(p_yaw) * sc
			var b: Vector2 = ((rpts[i + 1] * WorldMapData.CELL_SIZE) - world_ref).rotated(p_yaw) * sc
			if a.length() < rad * 1.4 or b.length() < rad * 1.4:
				draw_line(c + a.limit_length(rad - 2.0), c + b.limit_length(rad - 2.0), Color(0.28, 0.62, 0.86, 0.78), 2.5)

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

		draw_arc(c, rad, 0.0, TAU, 36, Color(0.92, 0.72, 0.28, 0.88), 2.0)
		draw_colored_polygon(PackedVector2Array([
			c + Vector2(0, -8),
			c + Vector2(5.5, 6),
			c + Vector2(-5.5, 6),
		]), Color(1.0, 0.88, 0.35))
		draw_string(ThemeDB.fallback_font, Vector2(c.x - 12.0, size.y - 4.0), "MAP", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.98, 0.86, 0.45))
