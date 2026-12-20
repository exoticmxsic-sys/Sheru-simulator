extends StaticBody3D

enum ItemKind { FUSE_ITEM, MEDKIT, BATTERY, SWITCH_BOX, BUNKER_DOOR }

@export var kind: ItemKind = ItemKind.FUSE_ITEM
var linked_door: Node3D = null
var _used: bool = false
var _mesh: Node3D = null
var _indicator: OmniLight3D = null


func _ready() -> void:
	add_to_group("interactable")
	_build_visual()


func _build_visual() -> void:
	var cs := CollisionShape3D.new()
	var bx := BoxShape3D.new()
	bx.size = Vector3(2.8, 3.2, 0.35) if kind == ItemKind.BUNKER_DOOR else Vector3(0.65, 0.65, 0.65)
	cs.shape = bx
	cs.position = Vector3(0.0, 1.6 if kind == ItemKind.BUNKER_DOOR else 0.35, 0.0)
	add_child(cs)

	var mat := StandardMaterial3D.new()
	match kind:
		ItemKind.FUSE_ITEM:
			mat.albedo_color = Color(0.95, 0.72, 0.15)
			mat.metallic = 0.7
			mat.emission_enabled = true
			mat.emission = Color(1.0, 0.75, 0.2)
			mat.emission_energy_multiplier = 1.8
		ItemKind.MEDKIT:
			mat.albedo_color = Color(0.82, 0.16, 0.16)
			mat.roughness = 0.45
		ItemKind.BATTERY:
			mat.albedo_color = Color(0.18, 0.68, 0.92)
			mat.metallic = 0.6
			mat.emission_enabled = true
			mat.emission = Color(0.2, 0.8, 1.0)
			mat.emission_energy_multiplier = 1.4
		ItemKind.SWITCH_BOX:
			mat.albedo_color = Color(0.25, 0.30, 0.28)
			mat.metallic = 0.75
		ItemKind.BUNKER_DOOR:
			mat.albedo_color = Color(0.22, 0.24, 0.26)
			mat.metallic = 0.82
			mat.roughness = 0.48

	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = bx.size
	mi.mesh = bm
	mi.position = cs.position
	mi.material_override = mat
	add_child(mi)
	_mesh = mi

	if kind in [ItemKind.FUSE_ITEM, ItemKind.MEDKIT, ItemKind.BATTERY, ItemKind.SWITCH_BOX]:
		_indicator = OmniLight3D.new()
		_indicator.position = cs.position + Vector3(0.0, 0.35, 0.2)
		_indicator.omni_range = 3.5
		_indicator.light_energy = 1.3
		_indicator.light_color = Color(1.0, 0.82, 0.25) if kind == ItemKind.FUSE_ITEM else Color(0.3, 0.9, 1.0)
		add_child(_indicator)


func interact(_player: Node) -> void:
	if _used and kind != ItemKind.BUNKER_DOOR:
		return
	match kind:
		ItemKind.FUSE_ITEM:
			_used = true
			visible = false
			GameManager.collect_fuse()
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
			if GameManager.bunker_powered:
				open_door()
			else:
				GameManager.emit_signal("status_message", "Door Locked — Activate Fuse Switch Nearby!")


func open_door() -> void:
	if not _used:
		_used = true
		var tw := create_tween()
		tw.tween_property(self, "position:x", position.x + 2.8, 1.1)
