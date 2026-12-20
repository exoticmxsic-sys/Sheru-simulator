extends StaticBody3D

enum ItemKind {
	FUSE_ITEM,
	MEDKIT,
	BATTERY,
	SWITCH_BOX,
	BUNKER_DOOR,
	CAMPFIRE,
	PORTAL_ENTER,
	PORTAL_EXIT,
	RESCUE_RADIO,
}

@export var kind: ItemKind = ItemKind.FUSE_ITEM
@export var target_zone_id: String = "Z2"
@export var item_id: String = ""
@export var label_text: String = ""

var linked_door: Node3D = null
var _used: bool = false
var _mesh: Node3D = null
var _indicator: OmniLight3D = null
var _flame_mesh: MeshInstance3D = null


func _ready() -> void:
	add_to_group("interactable")
	_build_visual()


func _build_visual() -> void:
	var cs := CollisionShape3D.new()
	var bx := BoxShape3D.new()

	match kind:
		ItemKind.BUNKER_DOOR:
			bx.size = Vector3(3.0, 3.2, 0.35)
			cs.position = Vector3(0.0, 1.6, 0.0)
		ItemKind.PORTAL_ENTER, ItemKind.PORTAL_EXIT:
			bx.size = Vector3(3.6, 3.6, 1.6)
			cs.position = Vector3(0.0, 1.8, 0.0)
			cs.disabled = true
		ItemKind.CAMPFIRE:
			bx.size = Vector3(1.5, 0.8, 1.5)
			cs.position = Vector3(0.0, 0.4, 0.0)
		ItemKind.RESCUE_RADIO:
			bx.size = Vector3(1.2, 1.5, 0.7)
			cs.position = Vector3(0.0, 0.75, 0.0)
		_:
			bx.size = Vector3(0.68, 0.68, 0.68)
			cs.position = Vector3(0.0, 0.35, 0.0)
	cs.shape = bx
	add_child(cs)

	if kind == ItemKind.PORTAL_ENTER or kind == ItemKind.PORTAL_EXIT:
		var glow := MeshInstance3D.new()
		var gm := BoxMesh.new()
		gm.size = Vector3(3.2, 3.2, 0.16)
		glow.mesh = gm
		glow.position = Vector3(0.0, 1.65, 0.0)
		var gmat := StandardMaterial3D.new()
		var is_exit: bool = (kind == ItemKind.PORTAL_EXIT)
		gmat.albedo_color = Color(0.18, 0.92, 0.56, 0.32) if is_exit else Color(0.95, 0.62, 0.18, 0.28)
		gmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		gmat.emission_enabled = true
		gmat.emission = Color(0.22, 0.98, 0.62) if is_exit else Color(1.0, 0.62, 0.18)
		gmat.emission_energy_multiplier = 2.0
		gmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		glow.material_override = gmat
		add_child(glow)
		_mesh = glow

		_indicator = OmniLight3D.new()
		_indicator.position = Vector3(0.0, 2.0, 0.4)
		_indicator.omni_range = 9.0
		_indicator.light_energy = 2.1
		_indicator.light_color = Color(0.25, 0.98, 0.65) if is_exit else Color(1.0, 0.66, 0.20)
		add_child(_indicator)

		var trig := Area3D.new()
		var tcs := CollisionShape3D.new()
		var tbx := BoxShape3D.new()
		tbx.size = Vector3(3.4, 3.2, 1.8)
		tcs.shape = tbx
		tcs.position = Vector3(0.0, 1.6, 0.0)
		trig.add_child(tcs)
		trig.body_entered.connect(_on_portal_body_entered)
		add_child(trig)
		return

	if kind == ItemKind.CAMPFIRE:
		var stone_mat := _apply_pbr_tex(StandardMaterial3D.new(), "cavern_rock", 0.0, 0.92)
		for i in range(8):
			var ang: float = (float(i) / 8.0) * TAU
			var st_m := MeshInstance3D.new()
			var sm := SphereMesh.new()
			sm.radius = 0.19
			sm.height = 0.22
			st_m.mesh = sm
			st_m.position = Vector3(cos(ang) * 0.62, 0.10, sin(ang) * 0.62)
			st_m.material_override = stone_mat
			add_child(st_m)

		var log_mat := _apply_pbr_tex(StandardMaterial3D.new(), "wood_plank", 0.0, 0.88)
		for la: float in [0.0, 1.05, 2.10]:
			var lg := MeshInstance3D.new()
			var lm := CylinderMesh.new()
			lm.top_radius = 0.08
			lm.bottom_radius = 0.09
			lm.height = 0.95
			lg.mesh = lm
			lg.position = Vector3(0.0, 0.16, 0.0)
			lg.rotation = Vector3(0.0, la, PI * 0.42)
			lg.material_override = log_mat
			add_child(lg)

		_flame_mesh = MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.04
		cm.bottom_radius = 0.28
		cm.height = 0.72
		_flame_mesh.mesh = cm
		_flame_mesh.position = Vector3(0.0, 0.48, 0.0)
		var fmat := StandardMaterial3D.new()
		fmat.albedo_color = Color(1.0, 0.58, 0.12, 0.92)
		fmat.emission_enabled = true
		fmat.emission = Color(1.0, 0.48, 0.08)
		fmat.emission_energy_multiplier = 4.2
		_flame_mesh.material_override = fmat
		add_child(_flame_mesh)
		_mesh = _flame_mesh

		_indicator = OmniLight3D.new()
		_indicator.position = Vector3(0.0, 1.15, 0.0)
		_indicator.omni_range = 16.0
		_indicator.light_energy = 3.2
		_indicator.light_color = Color(1.0, 0.60, 0.20)
		add_child(_indicator)
		return

	var mat := StandardMaterial3D.new()
	match kind:
		ItemKind.FUSE_ITEM:
			_apply_pbr_tex(mat, "rust_metal", 0.72, 0.42)
			mat.albedo_color = Color(1.0, 0.82, 0.28)
			mat.emission_enabled = true
			mat.emission = Color(1.0, 0.78, 0.22)
			mat.emission_energy_multiplier = 2.4
		ItemKind.MEDKIT:
			_apply_pbr_tex(mat, "fabric_khaki", 0.05, 0.55)
			mat.albedo_color = Color(0.92, 0.22, 0.22)
		ItemKind.BATTERY:
			_apply_pbr_tex(mat, "concrete_tunnel", 0.60, 0.45)
			mat.albedo_color = Color(0.24, 0.76, 1.0)
			mat.emission_enabled = true
			mat.emission = Color(0.20, 0.84, 1.0)
			mat.emission_energy_multiplier = 1.6
		ItemKind.SWITCH_BOX:
			_apply_pbr_tex(mat, "rust_metal", 0.75, 0.52)
			mat.albedo_color = Color(0.76, 0.82, 0.78)
		ItemKind.BUNKER_DOOR:
			_apply_pbr_tex(mat, "rust_metal", 0.82, 0.48)
			mat.albedo_color = Color(0.66, 0.70, 0.72)
		ItemKind.RESCUE_RADIO:
			_apply_pbr_tex(mat, "rust_metal", 0.65, 0.50)
			mat.albedo_color = Color(0.35, 0.72, 0.46)
			mat.emission_enabled = true
			mat.emission = Color(0.22, 0.95, 0.52)
			mat.emission_energy_multiplier = 1.4

	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = bx.size
	mi.mesh = bm
	mi.position = cs.position
	mi.material_override = mat
	add_child(mi)
	_mesh = mi

	if kind in [ItemKind.FUSE_ITEM, ItemKind.MEDKIT, ItemKind.BATTERY, ItemKind.SWITCH_BOX, ItemKind.RESCUE_RADIO]:
		_indicator = OmniLight3D.new()
		_indicator.position = cs.position + Vector3(0.0, 0.45, 0.25)
		_indicator.omni_range = 6.0 if kind == ItemKind.RESCUE_RADIO else 4.2
		_indicator.light_energy = 1.6
		if kind == ItemKind.FUSE_ITEM:
			_indicator.light_color = Color(1.0, 0.82, 0.25)
		elif kind == ItemKind.RESCUE_RADIO:
			_indicator.light_color = Color(0.25, 1.0, 0.52)
		elif kind == ItemKind.MEDKIT:
			_indicator.light_color = Color(1.0, 0.28, 0.25)
		else:
			_indicator.light_color = Color(0.3, 0.9, 1.0)
		add_child(_indicator)


func _process(_delta: float) -> void:
	if kind == ItemKind.CAMPFIRE and _flame_mesh and _indicator:
		var t: float = Time.get_ticks_msec() * 0.001
		var pulse: float = 0.92 + 0.16 * sin(t * 9.5) + 0.08 * cos(t * 17.0)
		_flame_mesh.scale = Vector3(1.0, pulse, 1.0)
		_indicator.light_energy = 2.9 + 0.75 * sin(t * 11.0)


func _on_portal_body_entered(body: Node) -> void:
	if body is CharacterBody3D and body.name == "Kabir":
		if kind == ItemKind.PORTAL_ENTER:
			GameManager.enter_underground(target_zone_id)
		elif kind == ItemKind.PORTAL_EXIT:
			GameManager.exit_to_surface(target_zone_id)


func interact(_player: Node) -> void:
	if kind == ItemKind.PORTAL_ENTER:
		GameManager.enter_underground(target_zone_id)
		return
	if kind == ItemKind.PORTAL_EXIT:
		GameManager.exit_to_surface(target_zone_id)
		return
	if kind == ItemKind.CAMPFIRE:
		var save_pos: Vector3 = global_position + Vector3(0.0, 0.9, 2.2)
		var cname: String = label_text if label_text != "" else "Campfire"
		GameManager.save_campfire(item_id if item_id != "" else "camp_misc", cname, save_pos)
		return
	if kind == ItemKind.RESCUE_RADIO:
		GameManager.complete_extraction()
		return
	if _used and kind != ItemKind.BUNKER_DOOR:
		return
	match kind:
		ItemKind.FUSE_ITEM:
			_used = true
			visible = false
			GameManager.collect_fuse(label_text)
		ItemKind.MEDKIT:
			_used = true
			visible = false
			GameManager.heal_player(40.0)
		ItemKind.BATTERY:
			_used = true
			visible = false
			GameManager.recharge_battery(45.0)
		ItemKind.SWITCH_BOX:
			if GameManager.fuse_collected >= GameManager.fuse_required:
				_used = true
				GameManager.bunker_powered = true
				if _indicator:
					_indicator.light_color = Color(0.2, 1.0, 0.35)
				GameManager.emit_signal("status_message", "Generator Online! Bunker Blast Door Unlocked!")
				if linked_door and linked_door.has_method("open_door"):
					linked_door.open_door()
			else:
				GameManager.emit_signal("status_message", "Need Fuse (%d/%d) to Power Switch!" % [GameManager.fuse_collected, GameManager.fuse_required])
		ItemKind.BUNKER_DOOR:
			if GameManager.bunker_powered or GameManager.fuse_collected >= 2:
				open_door()
			else:
				GameManager.emit_signal("status_message", "Blast Door Locked — Collect Fuses or Power Switch!")


func open_door() -> void:
	if not _used:
		_used = true
		var tw: Tween = create_tween()
		tw.tween_property(self, "position:x", position.x + 2.8, 1.1)


func _apply_pbr_tex(mat: StandardMaterial3D, stem: String, metallic: float, rough: float) -> StandardMaterial3D:
	mat.metallic = metallic
	mat.roughness = rough
	var base: String = "res://assets_generated/textures/" + stem
	if ResourceLoader.exists(base + "_albedo.png"):
		mat.albedo_texture = load(base + "_albedo.png")
	if ResourceLoader.exists(base + "_normal.png"):
		mat.normal_enabled = true
		mat.normal_texture = load(base + "_normal.png")
	if ResourceLoader.exists(base + "_roughness.png"):
		mat.roughness_texture = load(base + "_roughness.png")
	return mat
