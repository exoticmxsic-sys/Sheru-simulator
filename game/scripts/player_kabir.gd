extends CharacterBody3D

@export var walk_speed: float = 4.9
@export var sprint_speed: float = 8.2
@export var crouch_speed: float = 2.8
@export var jump_velocity: float = 5.4
@export var mouse_sensitivity: float = 0.0028

enum CameraMode { THIRD_PERSON, FIRST_PERSON }
enum LightMode { FLASHLIGHT, TORCH, OFF }

var cam_mode: int = CameraMode.THIRD_PERSON
var light_mode: int = LightMode.FLASHLIGHT
var is_crouching: bool = false
var is_sprinting: bool = false
var trap_stun_timer: float = 0.0
var checkpoint_pos: Vector3 = Vector3(870.0, 14.0, 1840.0)

var _yaw: float = 0.0
var _pitch: float = -0.14
var _walk_phase: float = 0.0
var _gravity: float = 15.0
var _cam_blend: float = 0.0
var _step_timer: float = 0.0

var body_pivot: Node3D
var visual_root: Node3D
var head_pivot: Node3D
var spring_arm: SpringArm3D
var tps_cam_target: Node3D
var fps_cam_target: Node3D
var main_cam: Camera3D
var spot_light: SpotLight3D
var torch_light: OmniLight3D
var torch_holder: Node3D
var torch_flame_mesh: MeshInstance3D
var torch_model_node: Node3D = null
var flashlight_model_node: Node3D = null
var collider_shape: CollisionShape3D

var _skel: Skeleton3D = null
var _anim_player: AnimationPlayer = null
var _bones: Dictionary = {}
var _bone_rest: Dictionary = {}
var _interact_ray: RayCast3D = null
var _chalk_ray: RayCast3D = null


func _ready() -> void:
	floor_max_angle = deg_to_rad(52.0)
	floor_snap_length = 0.55
	GameManager.register_player(self)
	_build_player_rig()
	_setup_input_actions()
	set_camera_mode(CameraMode.THIRD_PERSON)
	set_light_mode(LightMode.FLASHLIGHT)


func _setup_input_actions() -> void:
	var key_map: Dictionary = {
		"move_forward": KEY_W,
		"move_back": KEY_S,
		"move_left": KEY_A,
		"move_right": KEY_D,
		"jump": KEY_SPACE,
		"sprint": KEY_SHIFT,
		"crouch": KEY_C,
		"toggle_camera": KEY_V,
		"toggle_light": KEY_F,
		"mark_chalk": KEY_Q,
		"interact": KEY_E,
	}
	for act in key_map:
		var act_s: String = str(act)
		if not InputMap.has_action(act_s):
			InputMap.add_action(act_s)
			var ev := InputEventKey.new()
			ev.physical_keycode = int(key_map[act])
			InputMap.action_add_event(act_s, ev)


func _build_player_rig() -> void:
	collider_shape = CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.36
	cap.height = 1.74
	collider_shape.shape = cap
	collider_shape.position = Vector3(0.0, 0.87, 0.0)
	add_child(collider_shape)

	body_pivot = Node3D.new()
	add_child(body_pivot)

	visual_root = Node3D.new()
	body_pivot.add_child(visual_root)

	# Prefer user-provided rigged+animated Kabir if dropped in; otherwise use our auto-rigged real Kabir GLB!
	var rigged_path: String = "res://assets_generated/custom/characters_creatures/kabir_rigged.glb"
	var kabir_path: String = rigged_path if ResourceLoader.exists(rigged_path) else "res://assets_generated/custom/characters_creatures/kabir.glb"
	if ResourceLoader.exists(kabir_path):
		var packed: PackedScene = load(kabir_path) as PackedScene
		if packed:
			var inst: Node3D = packed.instantiate() as Node3D
			visual_root.add_child(inst)
			_anim_player = _find_anim_player(inst)
			_skel = _find_skeleton(inst)
			if _skel:
				for bname: String in ["Hips", "Spine", "Head", "ArmL", "ArmR", "ThighL", "ThighR", "ShinL", "ShinR"]:
					var idx: int = _skel.find_bone(bname)
					if idx >= 0:
						_bones[bname] = idx
						_bone_rest[bname] = _skel.get_bone_rest(idx).basis.get_rotation_quaternion()
	else:
		# Extreme failsafe only if GLB absent
		var mesh_inst := MeshInstance3D.new()
		var cm := CapsuleMesh.new()
		cm.radius = 0.30
		cm.height = 1.65
		mesh_inst.mesh = cm
		mesh_inst.position = Vector3(0.0, 0.84, 0.0)
		visual_root.add_child(mesh_inst)

	# Real Handheld Torch + Flashlight mounted to Kabir's right side
	torch_holder = Node3D.new()
	torch_holder.position = Vector3(0.32, 1.24, -0.34)
	body_pivot.add_child(torch_holder)

	var torch_p: String = "res://assets_generated/custom/props_tools/fire_torch.glb"
	if ResourceLoader.exists(torch_p):
		var t_ps: PackedScene = load(torch_p) as PackedScene
		if t_ps:
			torch_model_node = t_ps.instantiate() as Node3D
			torch_model_node.position = Vector3(0.0, -0.18, 0.0)
			torch_model_node.rotation_degrees = Vector3(-35.0, 0.0, 0.0)
			torch_holder.add_child(torch_model_node)
	else:
		var handle := MeshInstance3D.new()
		var hm := CylinderMesh.new()
		hm.top_radius = 0.024
		hm.bottom_radius = 0.02
		hm.height = 0.44
		handle.mesh = hm
		handle.rotation_degrees = Vector3(-55.0, 0.0, 0.0)
		torch_holder.add_child(handle)
		torch_model_node = handle

	torch_flame_mesh = MeshInstance3D.new()
	var fm := SphereMesh.new()
	fm.radius = 0.068
	fm.height = 0.16
	torch_flame_mesh.mesh = fm
	torch_flame_mesh.position = Vector3(0.0, 0.24, -0.16)
	var flame_mat := StandardMaterial3D.new()
	flame_mat.albedo_color = Color(1.0, 0.65, 0.14)
	flame_mat.emission_enabled = true
	flame_mat.emission = Color(1.0, 0.52, 0.08)
	flame_mat.emission_energy_multiplier = 4.6
	torch_flame_mesh.material_override = flame_mat
	torch_holder.add_child(torch_flame_mesh)

	var flash_p: String = "res://assets_generated/custom/props_tools/flashlight.glb"
	if ResourceLoader.exists(flash_p):
		var f_ps: PackedScene = load(flash_p) as PackedScene
		if f_ps:
			flashlight_model_node = f_ps.instantiate() as Node3D
			flashlight_model_node.rotation_degrees = Vector3(90.0, 0.0, 0.0)
			torch_holder.add_child(flashlight_model_node)
	else:
		var fm_cyl := MeshInstance3D.new()
		var flm := CylinderMesh.new()
		flm.top_radius = 0.032
		flm.bottom_radius = 0.026
		flm.height = 0.20
		fm_cyl.mesh = flm
		fm_cyl.rotation_degrees = Vector3(90.0, 0.0, 0.0)
		torch_holder.add_child(fm_cyl)
		flashlight_model_node = fm_cyl

	# Head & Camera Pivot
	head_pivot = Node3D.new()
	head_pivot.position = Vector3(0.0, 1.62, 0.0)
	add_child(head_pivot)

	fps_cam_target = Node3D.new()
	fps_cam_target.position = Vector3(0.0, 0.02, -0.05)
	head_pivot.add_child(fps_cam_target)

	spring_arm = SpringArm3D.new()
	spring_arm.position = Vector3(0.38, 0.18, 0.0)
	spring_arm.spring_length = 2.85
	spring_arm.collision_mask = 1
	spring_arm.margin = 0.25
	head_pivot.add_child(spring_arm)

	tps_cam_target = Node3D.new()
	spring_arm.add_child(tps_cam_target)

	main_cam = Camera3D.new()
	main_cam.fov = 72.0
	main_cam.near = 0.08
	main_cam.far = 6500.0
	main_cam.current = true
	head_pivot.add_child(main_cam)

	# Headlamp + Torch Lights attached to head_pivot
	spot_light = SpotLight3D.new()
	spot_light.position = Vector3(0.0, 0.05, -0.15)
	spot_light.light_color = Color(1.0, 0.96, 0.88)
	spot_light.light_energy = 4.6
	spot_light.spot_range = 42.0
	spot_light.spot_angle = 38.0
	spot_light.spot_attenuation = 1.15
	spot_light.shadow_enabled = false
	head_pivot.add_child(spot_light)

	torch_light = OmniLight3D.new()
	torch_light.position = Vector3(0.28, -0.18, -0.45)
	torch_light.light_color = Color(1.0, 0.60, 0.20)
	torch_light.light_energy = 3.4
	torch_light.omni_range = 16.0
	torch_light.omni_attenuation = 1.4
	torch_light.shadow_enabled = false
	head_pivot.add_child(torch_light)

	_interact_ray = RayCast3D.new()
	_interact_ray.target_position = Vector3(0.0, 0.0, -3.8)
	_interact_ray.collide_with_areas = true
	head_pivot.add_child(_interact_ray)

	_chalk_ray = RayCast3D.new()
	_chalk_ray.target_position = Vector3(0.0, 0.0, -4.5)
	_chalk_ray.collide_with_areas = false
	head_pivot.add_child(_chalk_ray)


func _find_skeleton(node: Node) -> Skeleton3D:
	if node is Skeleton3D:
		return node
	for ch in node.get_children():
		var res: Skeleton3D = _find_skeleton(ch)
		if res:
			return res
	return null


func _find_anim_player(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node
	for ch in node.get_children():
		var res: AnimationPlayer = _find_anim_player(ch)
		if res:
			return res
	return null


func toggle_camera() -> void:
	var nxt: int = CameraMode.FIRST_PERSON if cam_mode == CameraMode.THIRD_PERSON else CameraMode.THIRD_PERSON
	set_camera_mode(nxt)


func set_camera_mode(mode: int) -> void:
	cam_mode = mode
	var show_body: bool = (mode == CameraMode.THIRD_PERSON)
	if visual_root:
		visual_root.visible = show_body
	GameManager.emit_signal("status_message", "Camera: " + ("3rd Person (TPS)" if show_body else "1st Person (FPS)"))


func cycle_light() -> void:
	set_light_mode((light_mode + 1) % 3)


func set_light_mode(mode: int) -> void:
	light_mode = mode
	spot_light.visible = (mode == LightMode.FLASHLIGHT) and GameManager.battery > 0.5
	torch_light.visible = (mode == LightMode.TORCH)
	torch_flame_mesh.visible = (mode == LightMode.TORCH)
	if torch_model_node:
		torch_model_node.visible = (mode == LightMode.TORCH)
	if flashlight_model_node:
		flashlight_model_node.visible = (mode == LightMode.FLASHLIGHT)
	var labels := PackedStringArray(["LED Headlamp", "Fire Torch", "Lights Off"])
	GameManager.emit_signal("status_message", "Light: " + labels[mode])


func toggle_crouch() -> void:
	is_crouching = not is_crouching
	if collider_shape and collider_shape.shape is CapsuleShape3D:
		var cap := collider_shape.shape as CapsuleShape3D
		cap.height = 1.15 if is_crouching else 1.74
		collider_shape.position.y = 0.58 if is_crouching else 0.87


func trigger_jump() -> void:
	if is_on_floor() and trap_stun_timer <= 0.0:
		velocity.y = jump_velocity


func try_interact() -> void:
	if _interact_ray and _interact_ray.is_colliding():
		var col: Object = _interact_ray.get_collider()
		if col and col.has_method("interact"):
			col.call("interact", self)
			return
		if col is Node and (col as Node).get_parent() and (col as Node).get_parent().has_method("interact"):
			(col as Node).get_parent().call("interact", self)
			return
	for node in get_tree().get_nodes_in_group("interactable"):
		if node is Node3D and (node as Node3D).global_position.distance_to(global_position + Vector3(0, 1.0, 0)) < 3.0:
			if node.has_method("interact"):
				node.call("interact", self)
				return
	GameManager.emit_signal("status_message", "Nothing nearby to activate")


func mark_chalk() -> void:
	var parent_world: Node = get_parent()
	if not parent_world:
		return
	var mark := Node3D.new()
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.88, 0.96, 1.0)
	mat.emission_enabled = true
	mat.emission = Color(0.55, 0.92, 1.0)
	mat.emission_energy_multiplier = 1.4
	mat.roughness = 0.9

	if _chalk_ray and _chalk_ray.is_colliding():
		var hit_pos: Vector3 = _chalk_ray.get_collision_point()
		var hit_n: Vector3 = _chalk_ray.get_collision_normal()
		mark.position = hit_pos + hit_n * 0.03
		if absf(hit_n.y) > 0.8:
			mark.rotation.y = _yaw
		else:
			mark.look_at_from_position(mark.position, mark.position + hit_n, Vector3.UP)
	else:
		var fwd: Vector3 = -body_pivot.global_transform.basis.z
		mark.position = global_position + Vector3(0.0, 0.06, 0.0) + fwd * 0.8
		mark.rotation.y = _yaw

	var shaft := MeshInstance3D.new()
	var sm := BoxMesh.new()
	sm.size = Vector3(0.07, 0.02, 0.42)
	shaft.mesh = sm
	shaft.material_override = mat
	mark.add_child(shaft)

	var tip_l := MeshInstance3D.new()
	var tm := BoxMesh.new()
	tm.size = Vector3(0.06, 0.02, 0.20)
	tip_l.mesh = tm
	tip_l.position = Vector3(-0.07, 0.0, -0.14)
	tip_l.rotation_degrees = Vector3(0.0, -40.0, 0.0)
	tip_l.material_override = mat
	mark.add_child(tip_l)

	var tip_r := MeshInstance3D.new()
	tip_r.mesh = tm
	tip_r.position = Vector3(0.07, 0.0, -0.14)
	tip_r.rotation_degrees = Vector3(0.0, 40.0, 0.0)
	tip_r.material_override = mat
	mark.add_child(tip_r)

	parent_world.add_child(mark)
	GameManager.chalk_marks_count += 1
	GameManager.emit_signal("status_message", "Chalk Mark #%d Placed" % GameManager.chalk_marks_count)


func apply_trap_snare(duration: float) -> void:
	trap_stun_timer = maxf(trap_stun_timer, duration)


func teleport_to_checkpoint() -> void:
	global_position = checkpoint_pos
	velocity = Vector3.ZERO


func _unhandled_input(event: InputEvent) -> void:
	if GameManager.story_open or GameManager.map_open:
		return
	if event is InputEventMouseMotion and Input.get_mouse_mode() == Input.MOUSE_MODE_CAPTURED:
		_apply_look(event.relative)
	elif event.is_action_pressed("toggle_camera"):
		toggle_camera()
	elif event.is_action_pressed("toggle_light"):
		cycle_light()
	elif event.is_action_pressed("crouch"):
		toggle_crouch()
	elif event.is_action_pressed("mark_chalk"):
		mark_chalk()
	elif event.is_action_pressed("interact"):
		try_interact()


func _apply_look(rel: Vector2) -> void:
	_yaw -= rel.x * mouse_sensitivity
	_pitch = clampf(_pitch - rel.y * mouse_sensitivity, -1.15, 0.95)


func _physics_process(delta: float) -> void:
	if GameManager.map_open or GameManager.story_open:
		GameManager.look_delta = Vector2.ZERO
		return
	if GameManager.look_delta.length_squared() > 0.0:
		_apply_look(GameManager.look_delta * 1.35)
		GameManager.look_delta = Vector2.ZERO

	head_pivot.rotation.y = _yaw
	head_pivot.rotation.x = _pitch
	body_pivot.rotation.y = _yaw
	GameManager.player_world_pos = global_position
	GameManager.player_yaw = _yaw

	var target_head_y: float = 1.05 if is_crouching else 1.62
	head_pivot.position.y = lerpf(head_pivot.position.y, target_head_y, minf(1.0, delta * 10.0))

	var goal_blend: float = 1.0 if cam_mode == CameraMode.FIRST_PERSON else 0.0
	_cam_blend = lerpf(_cam_blend, goal_blend, minf(1.0, delta * 11.0))
	visual_root.visible = _cam_blend < 0.82
	main_cam.global_transform = tps_cam_target.global_transform.interpolate_with(fps_cam_target.global_transform, _cam_blend)

	if not is_on_floor():
		velocity.y -= _gravity * delta
	elif Input.is_action_just_pressed("jump"):
		trigger_jump()

	if trap_stun_timer > 0.0:
		trap_stun_timer -= delta

	var kb: Vector2 = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var raw_in: Vector2 = kb if kb.length_squared() > 0.01 else GameManager.virtual_move
	var wants_sprint: bool = Input.is_action_pressed("sprint") or GameManager.sprint_held
	is_sprinting = wants_sprint and not is_crouching and GameManager.stamina > 6.0 and raw_in.length() > 0.35

	var spd: float = crouch_speed if is_crouching else (sprint_speed if is_sprinting else walk_speed)
	if trap_stun_timer > 0.0:
		spd *= 0.22

	var basis_yaw := Basis(Vector3.UP, _yaw)
	var move_dir: Vector3 = basis_yaw * Vector3(raw_in.x, 0.0, raw_in.y)
	move_dir.y = 0.0
	if move_dir.length() > 1.0:
		move_dir = move_dir.normalized()

	velocity.x = lerpf(velocity.x, move_dir.x * spd, minf(1.0, delta * 12.0))
	velocity.z = lerpf(velocity.z, move_dir.z * spd, minf(1.0, delta * 12.0))
	move_and_slide()

	if global_position.y < -120.0:
		teleport_to_checkpoint()

	var horiz_speed: float = Vector2(velocity.x, velocity.z).length()
	if horiz_speed > 0.65 and is_on_floor():
		_step_timer -= delta * (1.55 if is_sprinting else 1.0)
		if _step_timer <= 0.0:
			_step_timer = 0.44
			GameManager.emit_signal("footstep_triggered", is_sprinting)
	else:
		_step_timer = 0.08

	if is_sprinting and horiz_speed > 1.0:
		GameManager.stamina = maxf(0.0, GameManager.stamina - 14.0 * delta)
	else:
		GameManager.stamina = minf(GameManager.max_stamina, GameManager.stamina + 9.0 * delta)

	if light_mode == LightMode.FLASHLIGHT:
		GameManager.battery = maxf(0.0, GameManager.battery - 0.35 * delta)
		if GameManager.battery <= 0.1:
			set_light_mode(LightMode.TORCH)
	elif light_mode == LightMode.TORCH:
		var t: float = float(Time.get_ticks_msec()) * 0.001
		torch_light.light_energy = 3.1 + 0.55 * sin(t * 13.0) + 0.30 * cos(t * 21.0)
		torch_flame_mesh.scale = Vector3.ONE * (0.9 + 0.2 * sin(t * 16.0))

	_animate_character(horiz_speed, delta)


func _animate_character(horiz_speed: float, delta: float) -> void:
	if horiz_speed > 0.25 and is_on_floor():
		_walk_phase += delta * (4.2 + horiz_speed * 1.45)
	else:
		_walk_phase = lerpf(_walk_phase, 0.0, minf(1.0, delta * 8.0))

	var sw: float = sin(_walk_phase) * minf(1.0, horiz_speed / 4.2)
	torch_holder.position.y = 1.24 + sin(_walk_phase * 2.0) * 0.02
	if cam_mode == CameraMode.FIRST_PERSON:
		fps_cam_target.position.y = 0.02 + absf(sin(_walk_phase)) * 0.032 * minf(1.0, horiz_speed / 4.5)

	if _anim_player:
		var clips: PackedStringArray = _anim_player.get_animation_list()
		var desired: PackedStringArray
		if not is_on_floor():
			desired = PackedStringArray(["jump", "Jump", "fall", "Fall"])
		elif horiz_speed > 5.8:
			desired = PackedStringArray(["run", "Run", "sprint", "Sprint", "walk", "Walk"])
		elif is_crouching:
			desired = PackedStringArray(["crouch", "Crouch", "walk", "Walk", "idle", "Idle"])
		elif horiz_speed > 0.35:
			desired = PackedStringArray(["walk", "Walk", "run", "Run"])
		else:
			desired = PackedStringArray(["idle", "Idle", "breathing", "Stand"])
		for nm: String in desired:
			if nm in clips:
				if _anim_player.current_animation != nm:
					_anim_player.play(nm, 0.16)
				return

	if _skel and not _bones.is_empty():
		var leg_ang: float = sw * 0.44
		var knee_l: float = maxf(0.0, -sin(_walk_phase)) * 0.45 * minf(1.0, horiz_speed / 4.2)
		var knee_r: float = maxf(0.0, sin(_walk_phase)) * 0.45 * minf(1.0, horiz_speed / 4.2)
		var arm_ang: float = -sw * 0.38
		_pose_bone("ThighL", Vector3.RIGHT, leg_ang)
		_pose_bone("ThighR", Vector3.RIGHT, -leg_ang)
		_pose_bone("ShinL", Vector3.RIGHT, knee_l)
		_pose_bone("ShinR", Vector3.RIGHT, knee_r)
		_pose_bone("ArmL", Vector3.RIGHT, arm_ang)
		var raise: float = -0.35 if light_mode != LightMode.OFF else 0.0
		_pose_bone("ArmR", Vector3.RIGHT, -arm_ang + raise)
		_pose_bone("Spine", Vector3.RIGHT, -0.26 if is_crouching else 0.0)


func _pose_bone(bname: String, axis: Vector3, angle: float) -> void:
	if not _bones.has(bname):
		return
	var rest_q: Quaternion = _bone_rest.get(bname, Quaternion.IDENTITY)
	_skel.set_bone_pose_rotation(int(_bones[bname]), rest_q * Quaternion(axis, angle))
