extends Node3D

enum CreatureType {
	TUNNEL_RAT,
	GIANT_SPIDER,
	CAVE_BAT,
	JUNGLE_VIPER,
	SHADOW_CREATURE,
}

@export var kind: CreatureType = CreatureType.GIANT_SPIDER
@export var patrol_radius: float = 4.2
@export var move_speed: float = 2.2
@export var attack_damage: float = 16.0

var _origin: Vector3
var _phase: float = 0.0
var _attack_cd: float = 0.0
var _body_node: Node3D
var _eyes: OmniLight3D


func _ready() -> void:
	_origin = global_position
	_phase = randf() * TAU
	_build_creature_mesh()


func _build_creature_mesh() -> void:
	_body_node = Node3D.new()
	add_child(_body_node)

	var mat := StandardMaterial3D.new()
	match kind:
		CreatureType.SHADOW_CREATURE:
			mat.albedo_color = Color(0.03, 0.04, 0.06)
			mat.roughness = 0.92
			var torso := MeshInstance3D.new()
			var cm := CapsuleMesh.new()
			cm.radius = 0.32
			cm.height = 1.75
			torso.mesh = cm
			torso.position = Vector3(0.0, 1.0, 0.0)
			torso.material_override = mat
			_body_node.add_child(torso)

			# Glowing eerie white-cyan shadow eyes
			var eye_m := StandardMaterial3D.new()
			eye_m.albedo_color = Color(0.8, 0.98, 1.0)
			eye_m.emission_enabled = true
			eye_m.emission = Color(0.65, 0.95, 1.0)
			eye_m.emission_energy_multiplier = 4.5
			for ex in [-0.09, 0.09]:
				var e := MeshInstance3D.new()
				var sm := SphereMesh.new()
				sm.radius = 0.04
				e.mesh = sm
				e.position = Vector3(ex, 1.62, -0.26)
				e.material_override = eye_m
				_body_node.add_child(e)

		CreatureType.GIANT_SPIDER:
			mat.albedo_color = Color(0.18, 0.14, 0.11)
			mat.roughness = 0.78
			var abd := MeshInstance3D.new()
			var am := SphereMesh.new()
			am.radius = 0.36
			abd.mesh = am
			abd.position = Vector3(0.0, 0.32, 0.15)
			abd.material_override = mat
			_body_node.add_child(abd)
			for side in [-1.0, 1.0]:
				for idx in range(4):
					var leg := MeshInstance3D.new()
					var lm := CylinderMesh.new()
					lm.top_radius = 0.028
					lm.bottom_radius = 0.014
					lm.height = 0.78
					leg.mesh = lm
					leg.position = Vector3(side * 0.42, 0.25, -0.24 + float(idx) * 0.18)
					leg.rotation_degrees = Vector3(0.0, 0.0, side * -52.0)
					leg.material_override = mat
					_body_node.add_child(leg)

		CreatureType.CAVE_BAT:
			mat.albedo_color = Color(0.22, 0.16, 0.14)
			var body := MeshInstance3D.new()
			var bm := SphereMesh.new()
			bm.radius = 0.14
			body.mesh = bm
			body.position = Vector3(0.0, 2.35, 0.0)
			body.material_override = mat
			_body_node.add_child(body)
			for side in [-1.0, 1.0]:
				var wing := MeshInstance3D.new()
				var wm := BoxMesh.new()
				wm.size = Vector3(0.42, 0.02, 0.18)
				wing.mesh = wm
				wing.position = Vector3(side * 0.24, 2.35, 0.0)
				wing.material_override = mat
				_body_node.add_child(wing)

		_:
			mat.albedo_color = Color(0.28, 0.24, 0.18) if kind == CreatureType.TUNNEL_RAT else Color(0.32, 0.42, 0.18)
			var bod := MeshInstance3D.new()
			var sm := CapsuleMesh.new()
			sm.radius = 0.11
			sm.height = 0.45
			bod.mesh = sm
			bod.rotation_degrees = Vector3(90.0, 0.0, 0.0)
			bod.position = Vector3(0.0, 0.14, 0.0)
			bod.material_override = mat
			_body_node.add_child(bod)


func _process(delta: float) -> void:
	_phase += delta * move_speed
	if _attack_cd > 0.0:
		_attack_cd -= delta

	var p_pos := GameManager.player_world_pos
	var dist := global_position.distance_to(p_pos)

	if kind == CreatureType.SHADOW_CREATURE and dist < 13.0 and dist > 1.4:
		var dir := (p_pos - global_position)
		dir.y = 0.0
		if dir.length() > 0.1:
			global_position += dir.normalized() * move_speed * 0.9 * delta
			look_at(global_position + dir.normalized(), Vector3.UP)
	elif kind == CreatureType.CAVE_BAT:
		global_position.x = _origin.x + cos(_phase * 1.4) * patrol_radius
		global_position.z = _origin.z + sin(_phase * 1.4) * patrol_radius
		global_position.y = _origin.y + sin(_phase * 4.5) * 0.35
	else:
		global_position.x = _origin.x + sin(_phase * 0.8) * (patrol_radius * 0.5)
		global_position.z = _origin.z + cos(_phase * 0.6) * patrol_radius

	if dist < 1.35 and _attack_cd <= 0.0:
		_attack_cd = 2.2
		var cname: String = str(CreatureType.keys()[kind]).replace("_", " ").capitalize()
		GameManager.damage_player(attack_damage, cname + " Attack!")
