# Drop Raw Recovered Assets Here (`assets_raw/`)

All heavy 3D cleaning, UV generation, PBR texture binding, collision extraction, and skeletal auto-rigging runs **on GitHub Actions via Headless Blender 4.2** (zero load on your Android phone).

Drop your `.obj`, `.fbx`, `.glb`, `.gltf`, `.blend`, or `.png`/`.jpg` textures into the matching subfolder:

| Folder | What Goes Here | Automated Blender Pipeline Action |
| :--- | :--- | :--- |
| `map_environment/` | Recovered open-world terrain, skybox panoramas, jungle trees, rocks, watchtower, log bridge | Scale standardize (1 unit = 1m), normals fix, `-col` terrain/prop colliders, PBR foliage/stone shading |
| `tunnels_maze/` | `.obj` tunnel segments (brick, concrete, curved, T-junction), rails, subway portals, bunker doors, catacombs | Smart UV unwrap (if missing UVs), brick/concrete/rock Normal+Roughness PBR, hollow `-col` trimesh tunnel colliders |
| `traps/` | Bear traps, spiked pits, fragile wooden planks, electric switch boxes, tripwires, gas vents, hanging rocks | Scale & pivot clean, metallic rust/wood PBR, trigger-ready collision export |
| `props_tools/` | Oil barrels, crates, subway metro car, ore carts, locomotives, lanterns, buttons, fuses, flashlight, torch | Center pivot, smart UV + iron/wood/emissive PBR, crisp `.glb` |
| `characters_creatures/` | **Kabir** explorer mesh, **Shadow Creature**, **Giant Spider**, **Cave Bat**, **Tunnel Rat**, **Jungle Viper** (even WITHOUT bones/textures!) | Humanoid/creature proportion detection, auto-armature + automatic bone weights for unrigged meshes, skin/fur/scale PBR |
| `textures_ai/` | High-res AI surface photos (name them clearly: `brick_wall.jpg`, `tunnel_concrete.jpg`, `cave_rock.jpg`, `rust_metal.jpg`, `jungle_moss.jpg`, `plank_wood.jpg`, etc.) | Automatically converts each photo into **seamless 1024x1024 Albedo + Tangent Normal Map + Roughness Map** |
