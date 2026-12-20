extends Control

const WorldMapData := preload("res://scripts/world_map_data.gd")

var _map_canvas: _BlueprintCanvas
var _selected_zone_id: String = "Z2"
var _info_title: Label
var _info_meta: Label
var _info_desc: Label
var _travel_btn: Button
var _pin_btn: Button


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	_build_ui()
	_select_zone("Z2")
	visibility_changed.connect(func():
		if visible:
			_select_zone(_selected_zone_id)
	)


func _build_ui() -> void:
	var bg := ColorRect.new()
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	bg.color = Color(0.04, 0.05, 0.07, 0.86)
	bg.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(bg)

	var shell := PanelContainer.new()
	shell.set_anchors_preset(Control.PRESET_FULL_RECT)
	shell.offset_left = 18
	shell.offset_top = 14
	shell.offset_right = -18
	shell.offset_bottom = -14
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.16, 0.14, 0.11, 0.98)
	st.border_color = Color(0.88, 0.72, 0.34, 0.95)
	st.set_border_width_all(3)
	st.set_corner_radius_all(12)
	st.content_margin_left = 12
	st.content_margin_right = 12
	st.content_margin_top = 10
	st.content_margin_bottom = 10
	shell.add_theme_stylebox_override("panel", st)
	add_child(shell)

	var main_vb := VBoxContainer.new()
	main_vb.add_theme_constant_override("separation", 8)
	shell.add_child(main_vb)

	var hdr := HBoxContainer.new()
	hdr.add_theme_constant_override("separation", 10)
	main_vb.add_child(hdr)

	if ResourceLoader.exists("res://icon.png"):
		var m_logo := TextureRect.new()
		m_logo.texture = load("res://icon.png") as Texture2D
		m_logo.custom_minimum_size = Vector2(36, 36)
		m_logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		m_logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		hdr.add_child(m_logo)

	var title := Label.new()
	title.text = "THE ENDLESS TUNNELS — 2km x 2km TACTICAL MAP  (1 Grid = 200m)"
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title.add_theme_font_size_override("font_size", 18)
	title.add_theme_color_override("font_color", Color(0.98, 0.86, 0.45))
	hdr.add_child(title)

	var close_btn := Button.new()
	close_btn.text = "  CLOSE [M]  "
	close_btn.custom_minimum_size = Vector2(118, 34)
	close_btn.pressed.connect(func(): GameManager.toggle_map(0))
	hdr.add_child(close_btn)

	var body := HBoxContainer.new()
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_theme_constant_override("separation", 12)
	main_vb.add_child(body)

	var canvas_frame := PanelContainer.new()
	canvas_frame.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	canvas_frame.size_flags_vertical = Control.SIZE_EXPAND_FILL
	var cst := StyleBoxFlat.new()
	cst.bg_color = Color(0.90, 0.85, 0.72, 1.0)
	cst.border_color = Color(0.42, 0.34, 0.22, 1.0)
	cst.set_border_width_all(2)
	cst.set_corner_radius_all(6)
	canvas_frame.add_theme_stylebox_override("panel", cst)
	body.add_child(canvas_frame)

	_map_canvas = _BlueprintCanvas.new()
	_map_canvas.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_map_canvas.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_map_canvas.zone_clicked.connect(_select_zone)
	canvas_frame.add_child(_map_canvas)

	var side := PanelContainer.new()
	side.custom_minimum_size = Vector2(270, 0)
	var sst := StyleBoxFlat.new()
	sst.bg_color = Color(0.11, 0.12, 0.14, 0.96)
	sst.border_color = Color(0.75, 0.62, 0.32, 0.75)
	sst.set_border_width_all(2)
	sst.set_corner_radius_all(8)
	sst.content_margin_left = 12
	sst.content_margin_right = 12
	sst.content_margin_top = 10
	sst.content_margin_bottom = 10
	side.add_theme_stylebox_override("panel", sst)
	body.add_child(side)

	var svb := VBoxContainer.new()
	svb.add_theme_constant_override("separation", 8)
	side.add_child(svb)

	_info_title = Label.new()
	_info_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_info_title.add_theme_font_size_override("font_size", 16)
	_info_title.add_theme_color_override("font_color", Color(1.0, 0.86, 0.38))
	svb.add_child(_info_title)

	_info_meta = Label.new()
	_info_meta.add_theme_font_size_override("font_size", 13)
	_info_meta.add_theme_color_override("font_color", Color(0.68, 0.92, 0.82))
	svb.add_child(_info_meta)

	_info_desc = Label.new()
	_info_desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_info_desc.add_theme_font_size_override("font_size", 13)
	_info_desc.add_theme_color_override("font_color", Color(0.90, 0.90, 0.88))
	_info_desc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	svb.add_child(_info_desc)

	_pin_btn = Button.new()
	_pin_btn.text = "SET WAYPOINT PIN"
	_pin_btn.custom_minimum_size = Vector2(0, 38)
	_pin_btn.pressed.connect(func():
		var z: Dictionary = WorldMapData.get_zone(_selected_zone_id)
		if not z.is_empty():
			var zg: Vector2 = z["grid"]
			GameManager.set_waypoint(WorldMapData.grid_to_xz(zg.x, zg.y), str(z["name"]))
			_map_canvas.queue_redraw()
	)
	svb.add_child(_pin_btn)

	_travel_btn = Button.new()
	_travel_btn.text = "FAST TRAVEL HERE"
	_travel_btn.custom_minimum_size = Vector2(0, 38)
	_travel_btn.pressed.connect(func():
		GameManager.fast_travel_to_zone(_selected_zone_id)
	)
	svb.add_child(_travel_btn)

	var sep := HSeparator.new()
	svb.add_child(sep)

	var legend := Label.new()
	legend.text = "LEGEND:\n• Blue Line: Winding River / Pond\n• Tan Lines: Surface Dirt Roads\n• Dark Tick Line: Railway Tracks\n• Dashed Line: Underground Tunnel\n• Orange ◆: Campfire Save Point\n• Gold Bolt: Fuse Location (3 Total)\n• Yellow Arrow: Kabir (You)\n• Green Cross: Active Waypoint"
	legend.add_theme_font_size_override("font_size", 11)
	legend.add_theme_color_override("font_color", Color(0.84, 0.82, 0.72))
	svb.add_child(legend)

	var foot := Label.new()
	foot.text = "Tap any Zone circle (Z1-Z10) on the map!"
	foot.add_theme_font_size_override("font_size", 11)
	foot.add_theme_color_override("font_color", Color(0.95, 0.78, 0.34))
	svb.add_child(foot)


func _select_zone(zone_id: String) -> void:
	_selected_zone_id = zone_id
	var z: Dictionary = WorldMapData.get_zone(zone_id)
	if z.is_empty():
		return
	var zg: Vector2 = z["grid"]
	var cell: String = WorldMapData.xz_to_grid_label(WorldMapData.grid_to_xz(zg.x, zg.y))
	var disc: String = "Discovered" if GameManager.discovered_zones.has(zone_id) else "Unexplored"
	_info_title.text = str(z["name"])
	_info_meta.text = "Grid: %s  |  %s\nFuses: %d / %d" % [cell, disc, GameManager.fuse_collected, GameManager.fuse_required]
	_info_desc.text = str(z["desc"])
	if _map_canvas:
		_map_canvas.selected_zone_id = zone_id
		_map_canvas.queue_redraw()


func _process(_delta: float) -> void:
	if visible and _map_canvas:
		_map_canvas.queue_redraw()


class _BlueprintCanvas extends Control:
	signal zone_clicked(zone_id: String)
	var selected_zone_id: String = "Z2"

	func _get_map_rect() -> Rect2:
		var pad_l: float = 28.0
		var pad_t: float = 26.0
		var pad_r: float = 16.0
		var pad_b: float = 16.0
		var avail_w: float = maxf(64.0, size.x - pad_l - pad_r)
		var avail_h: float = maxf(64.0, size.y - pad_t - pad_b)
		var side: float = minf(avail_w, avail_h)
		var ox: float = pad_l + (avail_w - side) * 0.5
		var oy: float = pad_t + (avail_h - side) * 0.5
		return Rect2(Vector2(ox, oy), Vector2(side, side))

	func _grid_to_px(mr: Rect2, g: Vector2) -> Vector2:
		return Vector2(mr.position.x + (g.x / 10.0) * mr.size.x, mr.position.y + (g.y / 10.0) * mr.size.y)

	func _gui_input(event: InputEvent) -> void:
		var clicked: bool = false
		var pos: Vector2 = Vector2.ZERO
		if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
			clicked = true
			pos = event.position
		elif event is InputEventScreenTouch and event.pressed:
			clicked = true
			pos = event.position
		if not clicked:
			return
		var mr: Rect2 = _get_map_rect()
		var best_id: String = ""
		var best_d: float = 34.0
		for z_var in WorldMapData.get_zones():
			var z: Dictionary = z_var
			var zg: Vector2 = z["grid"]
			var zp: Vector2 = _grid_to_px(mr, zg)
			var d: float = pos.distance_to(zp)
			if d < best_d:
				best_d = d
				best_id = str(z["id"])
		if best_id != "":
			emit_signal("zone_clicked", best_id)
			accept_event()

	func _draw() -> void:
		var mr: Rect2 = _get_map_rect()
		var font: Font = ThemeDB.fallback_font

		draw_rect(mr, Color(0.56, 0.66, 0.44, 1.0))
		draw_circle(_grid_to_px(mr, Vector2(1.35, 8.88)), mr.size.x * 0.12, Color(0.40, 0.49, 0.31, 0.72))
		draw_circle(_grid_to_px(mr, Vector2(7.48, 7.98)), mr.size.x * 0.088, Color(0.64, 0.54, 0.38, 0.85))
		draw_circle(_grid_to_px(mr, Vector2(6.25, 1.88)), mr.size.x * 0.082, Color(0.55, 0.58, 0.46, 0.85))

		var grid_col := Color(0.28, 0.24, 0.18, 0.35)
		for i in range(11):
			var t: float = float(i) / 10.0
			var vx: float = mr.position.x + t * mr.size.x
			var hy: float = mr.position.y + t * mr.size.y
			draw_line(Vector2(vx, mr.position.y), Vector2(vx, mr.end.y), grid_col, 1.0)
			draw_line(Vector2(mr.position.x, hy), Vector2(mr.end.x, hy), grid_col, 1.0)
			if i < 10:
				var cx: float = mr.position.x + (float(i) + 0.5) * (mr.size.x / 10.0)
				var ry: float = mr.position.y + (float(i) + 0.5) * (mr.size.y / 10.0)
				draw_string(font, Vector2(cx - 4.0, mr.position.y - 7.0), WorldMapData.COL_LETTERS[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color(0.26, 0.20, 0.12))
				draw_string(font, Vector2(mr.position.x - 20.0, ry + 4.0), str(i + 1), HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color(0.26, 0.20, 0.12))

		var upts: PackedVector2Array = WorldMapData.get_upper_stream_points()
		for i in range(upts.size() - 1):
			draw_line(_grid_to_px(mr, upts[i]), _grid_to_px(mr, upts[i + 1]), Color(0.24, 0.56, 0.78, 0.92), mr.size.x * 0.015, true)
		var rpts: PackedVector2Array = WorldMapData.get_river_grid_points()
		for i in range(rpts.size() - 1):
			draw_line(_grid_to_px(mr, rpts[i]), _grid_to_px(mr, rpts[i + 1]), Color(0.24, 0.56, 0.78, 0.92), mr.size.x * 0.022, true)
		draw_circle(_grid_to_px(mr, Vector2(5.56, 3.88)), mr.size.x * 0.026, Color(0.24, 0.56, 0.78, 0.92))
		draw_circle(_grid_to_px(mr, Vector2(1.22, 7.22)), mr.size.x * 0.032, Color(0.20, 0.50, 0.72, 0.85))

		for road_var in WorldMapData.get_dirt_roads():
			var road: PackedVector2Array = road_var
			for i in range(road.size() - 1):
				draw_line(_grid_to_px(mr, road[i]), _grid_to_px(mr, road[i + 1]), Color(0.86, 0.78, 0.60, 0.95), 4.0, true)

		for rail_var in WorldMapData.get_rail_lines():
			var rail: PackedVector2Array = rail_var
			for i in range(rail.size() - 1):
				draw_line(_grid_to_px(mr, rail[i]), _grid_to_px(mr, rail[i + 1]), Color(0.22, 0.18, 0.14, 0.92), 2.5, true)

		for lnk_var in WorldMapData.get_underground_links():
			var lnk: Dictionary = lnk_var
			var wpts: PackedVector2Array = lnk.get("waypoints", PackedVector2Array())
			if wpts.size() >= 2:
				for wi in range(wpts.size() - 1):
					_draw_dashed(_grid_to_px(mr, wpts[wi]), _grid_to_px(mr, wpts[wi + 1]), Color(0.98, 0.96, 0.90, 0.90), 2.2)
			else:
				var z_a: Dictionary = WorldMapData.get_zone(str(lnk["from"]))
				var z_b: Dictionary = WorldMapData.get_zone(str(lnk["to"]))
				if not z_a.is_empty() and not z_b.is_empty():
					var ga: Vector2 = z_a["grid"]
					var gb: Vector2 = z_b["grid"]
					_draw_dashed(_grid_to_px(mr, ga), _grid_to_px(mr, gb), Color(0.98, 0.96, 0.90, 0.90), 2.2)

		for lm_var in WorldMapData.get_landmarks():
			var lm: Dictionary = lm_var
			var lg: Vector2 = lm["grid"]
			var lp: Vector2 = _grid_to_px(mr, lg)
			draw_circle(lp, 4.0, Color(0.25, 0.20, 0.15, 0.85))
			draw_string(font, lp + Vector2(6.0, 4.0), str(lm["name"]), HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.14, 0.12, 0.08))

		for cf_var in WorldMapData.get_campfires():
			var cf: Dictionary = cf_var
			var cg: Vector2 = cf["grid"]
			var cp: Vector2 = _grid_to_px(mr, cg)
			draw_colored_polygon(PackedVector2Array([
				cp + Vector2(0, -6),
				cp + Vector2(5, 0),
				cp + Vector2(0, 6),
				cp + Vector2(-5, 0),
			]), Color(1.0, 0.45, 0.08))

		for fm_var in WorldMapData.get_fuse_markers():
			var fm: Dictionary = fm_var
			var fg: Vector2 = fm["grid"]
			var fp: Vector2 = _grid_to_px(mr, fg)
			draw_rect(Rect2(fp + Vector2(-5, -14), Vector2(10, 10)), Color(1.0, 0.86, 0.18))
			draw_string(font, fp + Vector2(-3, -5), "F", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.1, 0.08, 0.02))

		for z_var in WorldMapData.get_zones():
			var z: Dictionary = z_var
			var zid: String = str(z["id"])
			var zg: Vector2 = z["grid"]
			var zp: Vector2 = _grid_to_px(mr, zg)
			var is_sel: bool = (zid == selected_zone_id)
			var is_cur: bool = (zid == GameManager.current_zone_id)
			var r: float = 15.0 if is_sel else 12.5
			var fill_c: Color = z["color"]
			if not GameManager.discovered_zones.has(zid) and zid != "Z10":
				fill_c = fill_c.darkened(0.28)
			draw_circle(zp, r + (3.0 if is_sel else 1.5), Color(0.10, 0.95, 1.0) if is_cur else Color(0.12, 0.10, 0.08))
			draw_circle(zp, r, fill_c)
			draw_string(font, zp + Vector2(-7.0, 4.0), zid, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.08, 0.07, 0.05))
			draw_string(font, zp + Vector2(-28.0, r + 12.0), str(z["short"]), HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.12, 0.10, 0.06))

		var wp_grid: Vector2 = WorldMapData.xz_to_grid(GameManager.active_waypoint_xz)
		var wp_px: Vector2 = _grid_to_px(mr, wp_grid)
		draw_arc(wp_px, 18.0, 0.0, TAU, 24, Color(0.15, 1.0, 0.45), 2.5)

		var p_grid: Vector2 = WorldMapData.xz_to_grid(Vector2(GameManager.player_world_pos.x, GameManager.player_world_pos.z))
		if GameManager.inside_tunnel:
			var cz: Dictionary = WorldMapData.get_zone(GameManager.current_zone_id)
			if not cz.is_empty():
				p_grid = cz["grid"]
		var pp: Vector2 = _grid_to_px(mr, p_grid)
		var ang: float = -GameManager.player_yaw
		var dir: Vector2 = Vector2(sin(ang), -cos(ang))
		var side_v: Vector2 = Vector2(-dir.y, dir.x)
		draw_colored_polygon(PackedVector2Array([
			pp + dir * 13.0,
			pp - dir * 8.0 + side_v * 7.5,
			pp - dir * 8.0 - side_v * 7.5,
		]), Color(1.0, 0.94, 0.25))
		draw_arc(pp, 14.0, 0.0, TAU, 20, Color(0.08, 0.08, 0.08), 1.5)

		draw_rect(mr, Color(0.28, 0.22, 0.14), false, 2.5)

	func _draw_dashed(a: Vector2, b: Vector2, col: Color, width: float) -> void:
		var total: float = a.distance_to(b)
		if total < 1.0:
			return
		var d: Vector2 = (b - a) / total
		var pos: float = 0.0
		while pos < total:
			var seg_end: float = minf(pos + 7.0, total)
			draw_line(a + d * pos, a + d * seg_end, col, width)
			pos += 13.0
