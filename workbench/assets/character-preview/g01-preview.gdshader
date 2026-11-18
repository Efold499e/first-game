shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;

uniform sampler2D design_board : source_color, filter_linear, repeat_disable;
uniform vec4 reference_region;
uniform vec4 background_color : source_color = vec4(0.8784, 0.8706, 0.8824, 1.0);

void fragment() {
	vec3 paint = texture(design_board, reference_region.xy + UV * reference_region.zw).rgb;
	// This key is specific to the neutral gray on the approved design board.
	float opacity = smoothstep(0.020, 0.047, length(paint - background_color.rgb));
	if (opacity < 0.025) {
		discard;
	}
	ALBEDO = paint;
	ALPHA = opacity;
}
