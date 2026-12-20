extends Node3D

enum TrapKind {
	BEAR_TRAP,
	SPIKED_PIT,
	FRAGILE_FLOOR,
	ELECTRIC_WIRES,
	TOXIC_GAS,
	TRIPWIRE,
	HANGING_ROCK,
}

@export var trap_kind: TrapKind = TrapKind.BEAR_TRAP
@export var damage: float = 22.0
@export var stun_seconds: float = 1.2

var _triggered: bool = false
var _cooldown: float = 0.0
var _visual: Node3D
var _jaw_l: Node3D
var _jaw_r: Node3D
var _spark_light: OmniLight3D


func _ready() -> void:
	_build_trap_geometry()
	var area := Area3D.new()
	var cs := CollisionShape3D.new()
	var bx := BoxShape3D.new()
	bx.size = _get_trigger_size()
	cs.shape = bx
	cs.position = Vector3(0.0, 0.45, 0.0)
	area.add_child(cs)
	area.body_entered.connect(_on_body_entered)
	add_child(area)


func _get_trigger_size() -> Vector3:
	match trap_kind:
		TrapKind.SPIKED_PIT, TrapKind.FRAGILE_FLOOR:
			return Vector3(2.2, 0.9, 2.2)
		TrapKind.TOXIC_GAS:
			return Vector3(2.6, 1.8, 2.6)
		TrapKind.TRIPWIRE:
			return Vector3(3.2, 1.2, 0.45)
		_:
			return Vector3(1.1, 0.8, 1.1)


func _pbr_mat(stem: String, metallic: float, rough: float, tint: Color = Color.WHITE) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = tint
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


func _build_trap_geometry() -> void:
	_visual = Node3D.new()
	add_child(_visual)

	var iron: StandardMaterial3D = _pbr_mat("rust_metal", 0.78, 0.56)
	var rock_mat: StandardMaterial3D = _pbr_mat("cavern_rock", 0.0, 0.88)
	var wood_mat: StandardMaterial3D = _pbr_mat("wood_plank", 0.0, 0.88)

	match trap_kind:
		TrapKind.BEAR_TRAP:
			var glb := "res://assets_generated/starter/bear_trap.glb"
			if ResourceLoader.exists(glb):
				var inst := (load(glb) as PackedScene).instantiate()
				_visual.add_child(inst)
			else:
				var m := MeshInstance3D.new()
				var b := BoxMesh.new()
				b.size = Vector3(0.65, 0.08, 0.65)
				m.mesh = b
				m.material_override = iron
				_visual.add_child(m)

		TrapKind.ELECTRIC_WIRES:
			var box := MeshInstance3D.new()
			var bm := BoxMesh.new()
			bm.size = Vector3(0.45, 0.65, 0.22)
			box.mesh = bm
			box.position = Vector3(0.0, 1.2, 0.0)
			box.material_override = iron
			_visual.add_child(box)

			_spark_light = OmniLight3D.new()
			_spark_light.position = Vector3(0.0, 0.9, 0.25)
			_spark_light.light_color = Color(0.45, 0.85, 1.0)
			_spark_light.omni_range = 4.5
			_spark_light.light_energy = 2.4
			_visual.add_child(_spark_light)

		TrapKind.TOXIC_GAS:
			var g_mat := StandardMaterial3D.new()
			g_mat.albedo_color = Color(0.32, 0.72, 0.22, 0.45)
			g_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			g_mat.emission_enabled = true
			g_mat.emission = Color(0.35, 0.85, 0.2)
			g_mat.emission_energy_multiplier = 1.2
			var vent := MeshInstance3D.new()
			var vm := BoxMesh.new()
			vm.size = Vector3(1.1, 0.08, 1.1)
			vent.mesh = vm
			vent.material_override = iron
			_visual.add_child(vent)
			var cloud := MeshInstance3D.new()
			var sm := SphereMesh.new()
			sm.radius = 0.95
			cloud.mesh = sm
			cloud.position = Vector3(0.0, 0.85, 0.0)
			cloud.material_override = g_mat
			_visual.add_child(cloud)

		TrapKind.FRAGILE_FLOOR:
			for i in range(-1, 2):
				var plank := MeshInstance3D.new()
				var pm := BoxMesh.new()
				pm.size = Vector3(2.1, 0.09, 0.55)
				plank.mesh = pm
				plank.position = Vector3(0.0, 0.05, float(i) * 0.65)
				plank.material_override = wood_mat
				_visual.add_child(plank)

		TrapKind.TRIPWIRE:
			for sx: float in [-1.4, 1.4]:
				var post := MeshInstance3D.new()
				var pm := CylinderMesh.new()
				pm.top_radius = 0.045
				pm.bottom_radius = 0.05
				pm.height = 0.95
				post.mesh = pm
				post.position = Vector3(sx, 0.47, 0.0)
				post.material_override = wood_mat
				_visual.add_child(post)
			var wire := MeshInstance3D.new()
			var wm := CylinderMesh.new()
			wm.top_radius = 0.01
			wm.bottom_radius = 0.01
			wm.height = 2.8
			wire.mesh = wm
			wire.rotation_degrees = Vector3(0.0, 0.0, 90.0)
			wire.position = Vector3(0.0, 0.45, 0.0)
			_visual.add_child(wire)

		_:
			var rock := MeshInstance3D.new()
			var rm := BoxMesh.new()
			rm.size = Vector3(1.2, 0.6, 1.2)
			rock.mesh = rm
			rock.position = Vector3(0.0, 3.2 if trap_kind == TrapKind.HANGING_ROCK else 0.15, 0.0)
			rock.material_override = rock_mat if trap_kind == TrapKind.HANGING_ROCK else iron
			_visual.add_child(rock)


func _process(delta: float) -> void:
	if _cooldown > 0.0:
		_cooldown -= delta
	if trap_kind == TrapKind.ELECTRIC_WIRES and _spark_light:
		var t := Time.get_ticks_msec() * 0.015
		_spark_light.light_energy = 3.6 if sin(t) > 0.45 else 0.15


func _on_body_entered(body: Node) -> void:
	if _cooldown > 0.0:
		return
	if not body.has_method("apply_trap_snare"):
		return
	_cooldown = 2.5

	match trap_kind:
		TrapKind.BEAR_TRAP:
			GameManager.damage_player(damage, "Bear Trap Snapped!")
			body.apply_trap_snare(stun_seconds)
		TrapKind.ELECTRIC_WIRES:
			GameManager.damage_player(18.0, "High-Voltage Shock!")
			body.apply_trap_snare(0.75)
		TrapKind.TOXIC_GAS:
			GameManager.damage_player(14.0, "Toxic Gas Leak!")
		TrapKind.FRAGILE_FLOOR:
			_visual.visible = false
			GameManager.damage_player(20.0, "Floor Collapsed!")
		TrapKind.TRIPWIRE:
			GameManager.emit_signal("status_message", "Tripwire Alarm Triggered! Creatures Alerted!")
		TrapKind.HANGING_ROCK:
			if not _triggered:
				_triggered = true
				_visual.position.y = -2.8
				GameManager.damage_player(28.0, "Falling Cave Rock!")
		_:
			GameManager.damage_player(damage, "Spiked Pit Hazard!")
