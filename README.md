# Servier Tunnel Survival (`servier-game` branch)

Godot 4.7 Mobile Vulkan + Headless Blender 4.2 pipeline built 100% in the cloud via GitHub Actions.

- `assets_raw/`: Drop recovered `.obj` / `.fbx` / `.glb` maps, tunnels, traps, unrigged characters & AI HD surface images.
- `tools/texture_synth.py`: Converts AI images / procedural surfaces into seamless 1024x1024 Albedo + Normal + Roughness PBR trios.
- `tools/blender_process_assets.py`: Cleans scales/normals/UVs, binds PBR textures, generates `-col` tunnel colliders, and auto-rigs unrigged characters.
- `game/`: Clean text-based Godot 4.7 project with FPS/TPS camera switch, headlamp/torch, traps, creatures, maze chalk markers, mobile touch controls & minimap.
