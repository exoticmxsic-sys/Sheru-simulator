extends Control

# Cinematic 6-Scene Storyboard Intro ("Sector 7 Crash — THE ENDLESS TUNNELS")
# Hinglish subtitles matching VID_20261220_134053.mp4. Fully skippable & replayable from HUD.

const SCENES: Array = [
	{
		"tag": "SCENE 1 / 6  •  PRE-FLIGHT BASE",
		"title": "SECTOR 7 SURVEY FLIGHT",
		"caption": "Kala toofan pahadon pe utar chuka hai. Ground crew signal de raha hai — Mission: Sector 7 Tunnel Survey.",
		"accent": Color(0.95, 0.72, 0.28),
		"bg": Color(0.08, 0.11, 0.14),
	},
	{
		"tag": "SCENE 2 / 6  •  STORM FRONT",
		"title": "BLACK RIDGE & LIGHTNING",
		"caption": "Unche pine jungle aur kaali chattaano ke upar bijli chamak rahi hai. Radar signal achanak gayab ho gaya...",
		"accent": Color(0.46, 0.74, 0.96),
		"bg": Color(0.05, 0.08, 0.13),
	},
	{
		"tag": "SCENE 3 / 6  •  COCKPIT FAILURE",
		"title": "MAYDAY! MAYDAY!",
		"caption": "Engine spark kar raha hai! Warning sirens baj rahe hain — LEFT ROTOR FAIL! Controls lock ho gaye!",
		"accent": Color(0.98, 0.30, 0.20),
		"bg": Color(0.14, 0.06, 0.06),
	},
	{
		"tag": "SCENE 4 / 6  •  CANOPY IMPACT",
		"title": "CRASH THROUGH THE PINES",
		"caption": "Dhuan aur aag! Helicopter ghane devdar pedon ko todta hua neeche pahadi ghati me gir raha hai...",
		"accent": Color(1.0, 0.56, 0.18),
		"bg": Color(0.12, 0.08, 0.05),
	},
	{
		"tag": "SCENE 5 / 6  •  GROUND COLLAPSE",
		"title": "FALL INTO THE CAVERN",
		"caption": "Zameen dhas gayi! Surang ki chhat toot gayi aur ujala upar ek chhote skylight hole se aa raha hai...",
		"accent": Color(0.54, 0.84, 0.92),
		"bg": Color(0.05, 0.07, 0.09),
	},
	{
		"tag": "SCENE 6 / 6  •  THE ENDLESS TUNNELS",
		"title": "SURVIVE & REACH Z10 HELIPAD",
		"caption": "Kabir uthta hai — sirf ek Flashlight, Gas Mask aur ye band rail tunnel. 3 Fuses dhoondho (Z6, Z5, Z9) aur Rescue Hill (Z10) pahuncho!",
		"accent": Color(0.32, 0.94, 0.58),
		"bg": Color(0.04, 0.08, 0.06),
	},
]

var _idx: int = 0
var _auto_timer: float = 0.0
var _bg_rect: ColorRect
var _accent_bar: ColorRect
var _tag_lbl: Label
var _title_lbl: Label
var _cap_lbl: Label
var _prog_lbl: Label
var _next_btn: Button


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_build_ui()
	_show_scene(0)


func open_story() -> void:
	_idx = 0
	_auto_timer = 0.0
	visible = true
	GameManager.story_open = true
	_show_scene(0)


func close_story() -> void:
	visible = false
	GameManager.story_open = false
	GameManager.play_ui_sfx("swoosh")


func _build_ui() -> void:
	_bg_rect = ColorRect.new()
	_bg_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_bg_rect.color = Color(0.05, 0.07, 0.10, 0.92)
	add_child(_bg_rect)

	var frame := PanelContainer.new()
	frame.anchor_left = 0.5
	frame.anchor_top = 0.5
	frame.anchor_right = 0.5
	frame.anchor_bottom = 0.5
	frame.offset_left = -380
	frame.offset_top = -175
	frame.offset_right = 380
	frame.offset_bottom = 175
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.04, 0.05, 0.08, 0.94)
	sb.border_color = Color(0.88, 0.68, 0.28, 0.85)
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(16)
	sb.content_margin_left = 28
	sb.content_margin_right = 28
	sb.content_margin_top = 24
	sb.content_margin_bottom = 24
	frame.add_theme_stylebox_override("panel", sb)
	add_child(frame)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 14)
	frame.add_child(vb)

	_accent_bar = ColorRect.new()
	_accent_bar.custom_minimum_size = Vector2(0, 5)
	vb.add_child(_accent_bar)

	var head_hb := HBoxContainer.new()
	head_hb.add_theme_constant_override("separation", 18)
	vb.add_child(head_hb)

	if ResourceLoader.exists("res://icon.png"):
		var logo_rect := TextureRect.new()
		logo_rect.texture = load("res://icon.png") as Texture2D
		logo_rect.custom_minimum_size = Vector2(88, 88)
		logo_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		logo_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		head_hb.add_child(logo_rect)

	var title_vb := VBoxContainer.new()
	title_vb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title_vb.add_theme_constant_override("separation", 4)
	head_hb.add_child(title_vb)

	_tag_lbl = Label.new()
	_tag_lbl.add_theme_font_size_override("font_size", 13)
	_tag_lbl.add_theme_color_override("font_color", Color(0.75, 0.80, 0.86))
	title_vb.add_child(_tag_lbl)

	_title_lbl = Label.new()
	_title_lbl.add_theme_font_size_override("font_size", 30)
	_title_lbl.add_theme_color_override("font_color", Color(1.0, 0.94, 0.82))
	title_vb.add_child(_title_lbl)

	_cap_lbl = Label.new()
	_cap_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_cap_lbl.custom_minimum_size = Vector2(0, 96)
	_cap_lbl.add_theme_font_size_override("font_size", 19)
	_cap_lbl.add_theme_color_override("font_color", Color(0.90, 0.92, 0.95))
	vb.add_child(_cap_lbl)

	var hb := HBoxContainer.new()
	hb.add_theme_constant_override("separation", 14)
	vb.add_child(hb)

	_prog_lbl = Label.new()
	_prog_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_prog_lbl.add_theme_font_size_override("font_size", 13)
	_prog_lbl.add_theme_color_override("font_color", Color(0.70, 0.74, 0.78))
	hb.add_child(_prog_lbl)

	var skip_btn := Button.new()
	skip_btn.text = "SKIP INTRO"
	skip_btn.custom_minimum_size = Vector2(130, 44)
	skip_btn.pressed.connect(close_story)
	hb.add_child(skip_btn)

	_next_btn = Button.new()
	_next_btn.text = "NEXT >"
	_next_btn.custom_minimum_size = Vector2(140, 44)
	_next_btn.pressed.connect(func(): _advance())
	hb.add_child(_next_btn)


func _show_scene(i: int) -> void:
	var sc: Dictionary = SCENES[i]
	var acc: Color = sc["accent"]
	var bgc: Color = sc["bg"]
	_bg_rect.color = Color(bgc.r, bgc.g, bgc.b, 0.90)
	_accent_bar.color = acc
	_tag_lbl.text = str(sc["tag"])
	_title_lbl.text = str(sc["title"])
	_title_lbl.add_theme_color_override("font_color", acc.lerp(Color.WHITE, 0.35))
	_cap_lbl.text = str(sc["caption"])
	_prog_lbl.text = "● ".repeat(i + 1) + "○ ".repeat(SCENES.size() - i - 1)
	_next_btn.text = "PLAY GAME" if i == SCENES.size() - 1 else "NEXT >"
	_auto_timer = 0.0


func _advance() -> void:
	GameManager.play_ui_sfx("beep")
	if _idx + 1 < SCENES.size():
		_idx += 1
		_show_scene(_idx)
	else:
		close_story()


func _process(delta: float) -> void:
	if not visible:
		return
	_auto_timer += delta
	if _auto_timer >= 6.5:
		_advance()
