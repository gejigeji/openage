#version 330 core
// total basic standard texture drawing fragment shader

// the texture data
uniform sampler2D tex;

// interpolated texture coordinates received from vertex shader
in vec2 tex_position;

// output color
out vec4 frag_color;

void main (void) {
	// this sets the fragment color to the corresponding texel.
	frag_color = texture(tex, tex_position);
}
