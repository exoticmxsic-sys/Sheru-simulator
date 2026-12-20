shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform vec2 terrain_size = vec2(1000.0, 1000.0);
uniform sampler2D splatmap : hint_default_black;

uniform sampler2D tex_0 : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D tex_1 : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D tex_2 : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D tex_3 : source_color, filter_linear_mipmap, repeat_enable;

uniform sampler2D norm_0 : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D norm_1 : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D norm_2 : hint_normal, filter_linear_mipmap, repeat_enable;
uniform vec3 has_norm = vec3(0.0, 0.0, 0.0);

uniform vec4 tile_repeats = vec4(100.0, 32.0, 100.0, 100.0);

varying vec2 v_world_xz;

void vertex() {
	v_world_xz = VERTEX.xz;
}

void fragment() {
	// Derive UV cleanly from terrain local XZ matching PNG Y-order (z=0 -> bottom V=1)
	vec2 suv = clamp(vec2(v_world_xz.x / max(1.0, terrain_size.x), 1.0 - (v_world_xz.y / max(1.0, terrain_size.y))), 0.0, 1.0);
	vec2 base_uv = vec2(v_world_xz.x / max(1.0, terrain_size.x), v_world_xz.y / max(1.0, terrain_size.y));

	vec4 w = texture(splatmap, suv);
	float w_sum = w.r + w.g + w.b;
	if (w_sum < 0.01) {
		w = vec4(1.0, 0.0, 0.0, 1.0);
		w_sum = 1.0;
	}
	vec3 wn = w.rgb / w_sum;

	vec2 uv0 = base_uv * tile_repeats.x;
	vec2 uv1 = base_uv * tile_repeats.y;
	vec2 uv2 = base_uv * tile_repeats.z;

	vec3 c0 = texture(tex_0, uv0).rgb;
	vec3 c1 = texture(tex_1, uv1).rgb;
	vec3 c2 = texture(tex_2, uv2).rgb;
	ALBEDO = c0 * wn.r + c1 * wn.g + c2 * wn.b;

	vec3 flat_n = vec3(0.5, 0.5, 1.0);
	vec3 n0 = mix(flat_n, texture(norm_0, uv0).rgb, has_norm.x);
	vec3 n1 = mix(flat_n, texture(norm_1, uv1).rgb, has_norm.y);
	vec3 n2 = mix(flat_n, texture(norm_2, uv2).rgb, has_norm.z);
	NORMAL_MAP = normalize(n0 * wn.r + n1 * wn.g + n2 * wn.b);
	NORMAL_MAP_DEPTH = 0.85;
	ROUGHNESS = 0.88;
	SPECULAR = 0.15;
}
