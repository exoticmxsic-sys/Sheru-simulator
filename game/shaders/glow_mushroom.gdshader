shader_type spatial;
render_mode blend_mix, cull_back;

uniform vec4 base_col : source_color = vec4(0.08, 0.42, 0.48, 1.0);
uniform vec4 glow_col : source_color = vec4(0.32, 0.94, 1.0, 1.0);
uniform float pulse_speed = 1.6;
uniform float emission_power = 2.4;

void fragment() {
	float pulse = 0.78 + 0.22 * sin(TIME * pulse_speed + VERTEX.x * 3.0 + VERTEX.z * 2.5);
	ALBEDO = base_col.rgb;
	ROUGHNESS = 0.35;
	EMISSION = glow_col.rgb * emission_power * pulse;
}
