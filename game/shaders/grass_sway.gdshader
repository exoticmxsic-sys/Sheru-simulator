shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley;

uniform sampler2D grass_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform float wind_strength = 0.18;
uniform float wind_speed = 2.1;
uniform vec3 tint_color : source_color = vec3(0.88, 0.96, 0.84);

void vertex() {
	float tip = clamp(1.0 - UV.y, 0.0, 1.0);
	vec3 world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float gust = sin(TIME * wind_speed + world_pos.x * 0.45 + world_pos.z * 0.38);
	VERTEX.x += gust * wind_strength * tip * tip;
	VERTEX.z += cos(TIME * wind_speed * 0.8 + world_pos.z * 0.4) * wind_strength * 0.45 * tip * tip;
}

void fragment() {
	vec4 c = texture(grass_tex, UV);
	ALPHA = c.a;
	ALPHA_SCISSOR_THRESHOLD = 0.42;
	ALBEDO = c.rgb * tint_color;
	ROUGHNESS = 0.82;
	SPECULAR = 0.12;
}
