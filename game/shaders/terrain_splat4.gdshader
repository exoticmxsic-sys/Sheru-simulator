shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

uniform vec2 terrain_size = vec2(2000.0, 2000.0);
uniform sampler2D splatmap : hint_default_black, filter_linear;

uniform sampler2D tex_0 : source_color, filter_linear_mipmap, repeat_enable; // R: forest earth loam
uniform sampler2D tex_1 : source_color, filter_linear_mipmap, repeat_enable; // G: dark slate rock
uniform sampler2D tex_2 : source_color, filter_linear_mipmap, repeat_enable; // B: worn dirt trail / quarry
uniform sampler2D tex_3 : source_color, filter_linear_mipmap, repeat_enable; // A: wet mud / swamp / bank

uniform sampler2D norm_0 : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D norm_1 : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D norm_2 : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D norm_3 : hint_normal, filter_linear_mipmap, repeat_enable;

uniform vec4 tile_repeats = vec4(160.0, 110.0, 140.0, 130.0);

varying vec2 v_world_xz;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

void vertex() {
	v_world_xz = VERTEX.xz;
}

void fragment() {
	vec2 base_uv = clamp(v_world_xz / max(vec2(1.0), terrain_size), vec2(0.0), vec2(1.0));
	// Splatmap row 0 (V=0) corresponds to North (Z=0) matching sculpt_blueprint_terrain.py PNG
	vec4 w = texture(splatmap, base_uv);
	float w_sum = w.r + w.g + w.b + w.a;
	if (w_sum < 0.01) {
		w = vec4(1.0, 0.0, 0.0, 0.0);
		w_sum = 1.0;
	}
	vec4 wn = w / w_sum;

	vec2 uv0 = base_uv * tile_repeats.x;
	vec2 uv1 = base_uv * tile_repeats.y;
	vec2 uv2 = base_uv * tile_repeats.z;
	vec2 uv3 = base_uv * tile_repeats.w;

	vec3 c0 = texture(tex_0, uv0).rgb;
	vec3 c1 = texture(tex_1, uv1).rgb;
	vec3 c2 = texture(tex_2, uv2).rgb;
	vec3 c3 = texture(tex_3, uv3).rgb;

	// Subtle macro tonal variation kills tiling repetition across 2km x 2km vistas
	float macro_a = sin(v_world_xz.x * 0.017) * cos(v_world_xz.y * 0.015);
	float macro_b = sin(v_world_xz.x * 0.006 + v_world_xz.y * 0.008);
	float var_mul = clamp(0.92 + macro_a * 0.08 + macro_b * 0.07, 0.78, 1.12);

	vec3 alb = c0 * wn.r + c1 * wn.g + c2 * wn.b + c3 * wn.a;
	ALBEDO = alb * var_mul;

	vec3 n0 = texture(norm_0, uv0).rgb;
	vec3 n1 = texture(norm_1, uv1).rgb;
	vec3 n2 = texture(norm_2, uv2).rgb;
	vec3 n3 = texture(norm_3, uv3).rgb;
	NORMAL_MAP = normalize(n0 * wn.r + n1 * wn.g + n2 * wn.b + n3 * wn.a);
	NORMAL_MAP_DEPTH = 0.95;

	// Wet dark mud/riverbank gets natural specular sheen while earth/rock stay matte
	ROUGHNESS = clamp(0.92 * (wn.r + wn.b) + 0.85 * wn.g + 0.36 * wn.a, 0.32, 0.96);
	SPECULAR = mix(0.18, 0.55, wn.a);
}
