# Servier Tunnel Survival (`servier-game` branch)

Godot 4.7 Mobile Vulkan + Headless Blender 4.2 pipeline built 100% in the cloud via GitHub Actions.

## 2km x 2km Tactical Map Blueprint (`v0.2.0-map-alpha`)
Reference blueprint: `docs/tactical_map_blueprint.jpg` (`A1–J10`, 1 grid square = 200m).
- **Zones Z1–Z10**: Collapsed Start Tunnel, Central Mega Subway Hub, Flooded Cavern & Sunken River, Ancient Catacombs & Temple Ruins, Military Bunker & Bio-Lab, Deep Mining Shaft & Drill Quarry, Toxic Sewer & Chemical Vault, Underground Crystal Cave, Secret Root Maze, and Grand Exit Archway & Rescue Hill.
- **Landmarks**: Waterfall, Winding River, Swamp Marsh, Abandoned Logging Village, Crashed Rescue Helicopter, Ruined & South Rail Bridges, Ranger Outpost & Pond, Watchtower, and Campfire Save Points.
- **Core Loop**: Explore surface trails/railways + connected underground tunnel network (`Y = -65m`), drop chalk markers in the Root Maze, collect **3 Fuses** (`Z6 Quarry`, `Z5 Bio-Lab`, `Z9 Root Maze`), and activate the **Z10 Rescue Hill Radio**.
- **Interactive Tactical Map**: Tap the minimap, `MAP [M]` button, or press `M` to inspect all 10 zones, set waypoints, and fast travel.

## Pipeline Layout
- `assets_raw/`: Drop recovered `.obj` / `.fbx` / `.glb` maps, tunnels, traps, unrigged characters & AI HD surface images.
- `tools/texture_synth.py`: Converts AI images / procedural surfaces into seamless 1024x1024 Albedo + Normal + Roughness PBR trios.
- `tools/blender_process_assets.py`: Cleans scales/normals/UVs, binds PBR textures, generates `-col` tunnel colliders, and auto-rigs unrigged characters.
- `game/`: Clean text-based Godot 4.7 project (`world_map_data.gd`, `world_landmarks.gd`, `underground_network.gd`, `tactical_map_overlay.gd`, FPS/TPS camera, headlamp/torch, traps, creatures, mobile touch HUD).
