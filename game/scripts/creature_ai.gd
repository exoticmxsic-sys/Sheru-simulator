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
			var real_p: String = "res://assets_generated/custom/characters_creatures/shadow_crawler.glb"
			if ResourceLoader.exists(real_p):
				var ps: PackedScene = load(real_p) as PackedScene
				if ps:
					var inst: Node3D = ps.instantiate() as Node3D
					if inst:
						inst.scale = Vector3.ONE * 1.15
						_body_node.add_child(inst)
						return
			mat.albedo_color = Color(0.06, 0.07, 0.09)
			mat.roughness = 0.92
			var torso := MeshInstance3D.new()
			var cm := CapsuleMesh.new()
			cm.radius = 0.34
			cm.height = 1.65
			torso.mesh = cm
			torso.position = Vector3(0.0, 0.95, 0.0)
			torso.material_override = mat
			_body_node.add_child(torso)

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
			for side: float in [-1.0, 1.0]:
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
			for side: float in [-1.0, 1.0]:
				var wing := MeshInstance3D.new()
				var wm := BoxMesh.new()
				wm.size = Vector3(0.42, 0.02, 0.18)
				wing.mesh = wm
				wing.position = Vector3(side * 0.24, 2.35, 0.0)
				wing.material_override = mat
				_body_node.add_child(wing)

		_:
			mat.albedo_color = Color(0.28, 0.24, 0.18) if kind == CreatureType.TUNNEL_RAT else Color(0.32, 0.40, 0.20)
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
	if GameManager.map_open or GameManager.story_open:
		return
	var p_pos: Vector3 = GameManager.player_world_pos
	var dist: float = global_position.distance_to(p_pos)
	if dist > 95.0:
		return

	_phase += delta * move_speed
	if _attack_cd > 0.0:
		_attack_cd -= delta

	if kind == CreatureType.SHADOW_CREATURE and dist < 14.0 and dist > 1.4:
		var dir: Vector3 = p_pos - global_position
		dir.y = 0.0
		if dir.length() > 0.1:
			global_position += dir.normalized() * move_speed * 0.92 * delta
			look_at(global_position + dir.normalized(), Vector3.UP)
			_body_node.position.y = absf(sin(_phase * 3.8)) * 0.09
			_body_node.rotation.z = sin(_phase * 3.8) * 0.06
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
