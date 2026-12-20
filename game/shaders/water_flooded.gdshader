shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

uniform vec4 shallow_color : source_color = vec4(0.05, 0.14, 0.16, 0.78);
uniform vec4 deep_color : source_color = vec4(0.015, 0.04, 0.06, 0.90);
uniform float wave_speed = 0.85;
uniform float wave_scale = 2.4;

void fragment() {
	vec2 uv = UV * wave_scale;
	float w1 = sin(uv.x * 7.0 + TIME * wave_speed) * cos(uv.y * 6.5 - TIME * wave_speed * 0.8);
	float w2 = sin(uv.x * 13.0 - TIME * wave_speed * 1.4 + uv.y * 9.0);
	float ripple = 0.5 + 0.25 * w1 + 0.25 * w2;
	vec3 col = mix(deep_color.rgb, shallow_color.rgb, ripple);
	ALBEDO = col;
	METALLIC = 0.15;
	ROUGHNESS = 0.08 + 0.07 * ripple;
	SPECULAR = 0.85;
	ALPHA = mix(deep_color.a, shallow_color.a, ripple);
	NORMAL_MAP = vec3(0.5 + 0.12 * w1, 0.5 + 0.12 * w2, 1.0);
	NORMAL_MAP_DEPTH = 0.7;
}
