// The mean of each surface texture (src/Ariel.Godot/Walls, src/Ariel.Godot/Improvements) as a kind shader draws it at
// the game's view distances: linear colour times the joint darkening, mix(joint_shade, 1, height), over the texture's
// 16 x 16 mip (its mips are averaged in sRGB bytes, so a far face samples a little darker than the full image's mean).
// A shader divides a texture by its mean so a textured face still averages to its own colour. Shared by the
// improvement and city_house shaders; the Blender export reads these and checks them against the PNGs
// (tools/art/improvements_blender/surface.py), so a changed texture stops the export until they are updated.
uniform vec3 rubble_mean = vec3(0.328, 0.3196, 0.3145);
uniform vec3 ashlar_mean = vec3(0.7849, 0.7304, 0.666);
uniform vec3 slate_mean = vec3(0.07939, 0.09963, 0.1333);
uniform vec3 wood_mean = vec3(0.1886, 0.1023, 0.05497);
uniform vec3 thatch_mean = vec3(0.5417, 0.2549, 0.02793);
uniform vec3 plaster_mean = vec3(0.7328, 0.6464, 0.5343);
uniform vec3 tile_mean = vec3(0.3783, 0.06175, 0.02031);
uniform float joint_shade = 0.78;
