#!/usr/bin/env python3
"""Download, filter, optimize, and stage DeerAssetsFactory Packs 01-04 into game/assets/
and /tmp/deer_raw_glbs/ for Headless Blender 4.2 cleanup.

Keeps Git lightweight (< 5 MB) while caching the heavy upstream ZIPs on GitHub Actions.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.request
import zipfile
from io import BytesIO
from pathlib import Path
from PIL import Image

RELEASE_BASE = "https://github.com/razpreetwander/DeerAssetsFactory/releases/download/v1-godot-packs"
PACK_NAMES = [
    "01_Map_Terrain_And_Ground.zip",
    "02_Trees_Rocks_And_Mountains.zip",
    "03_Skyboxes_And_Weather.zip",
    "04_Controls_And_HUD_Buttons.zip",
]

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = Path(os.environ.get("DEER_PACKS_CACHE", "/tmp/deer_packs_cache"))
RAW_GLB_DIR = Path(os.environ.get("DEER_RAW_GLB_DIR", "/tmp/deer_raw_glbs"))
ASSETS_DIR = ROOT / "game" / "assets"

TERRAINS_KEEP = {
    "ColoradoTerrain",
    "AlaskaTerrain",
    "ArizonaTerrain",
    "GeneratorTerrain",
    "BackgroundTerrain",
}

PANORAMAS_KEEP = {
    "Day Sun Peak Summersky_panorama.png",
    "Day Sun Mid Overcast1_panorama.png",
    "RainyForestCubemap_panorama.png",
    "AlaskaBiomeCubemap_panorama.png",
    "Haze_ColdIncomingSnow_EquiRect_panorama.png",
    "DesertBiomeCubemap_panorama.png",
    "Epic Sunset B Equirect_panorama.png",
    "Pink Sunset 2_panorama.png",
    "MountainsCubemap_panorama.png",
    "rocky_ridge_16k_panorama.png",
}

TREES_MODELS_KEEP = {
    "BigPine_Menu_Colorado.glb",
    "BigPine_Menu_Arkansas.glb",
    "Spruce_Menu_Colorado.glb",
    "BiggerPine_Menu_Colorado.glb",
    "BiggerPine_Snowy.glb",
    "ForestPine.glb",
    "DesertTree.glb",
    "Cactus.glb",
    "Juniper.glb",
}

TREES_STANDALONE_RENAME = {
    "oak_2_LOD1.glb": "OakBigger.glb",
    "beech_1_LOD2.glb": "Beech.glb",
    "acacia_LOD1.glb": "Acacia.glb",
}

ROCKS_KEEP = {
    "MountainRock0_Grey.glb",
    "MountainRock0_Mossy.glb",
    "MountainRock2_Grey.glb",
    "MountainRock2_Mossy.glb",
    "MountainRock4_Mossy.glb",
    "MountainRock5_Red.glb",
    "MountainRock7_Grey.glb",
    "MountainRock8_Mossy.glb",
    "MountainRock10.glb",
    "Rock0_desert.glb",
    "Rock1_desert.glb",
    "Rock2_desert.glb",
}

MOUNTAINS_KEEP = {
    "BackgroundMountainsGrassy.glb",
    "BackgroundMountainsSnowy.glb",
    "BackgroundMountainsDesert0.glb",
    "BackgroundMountainsDesert1.glb",
    "BackgroundMountainsSandy.glb",
}

HUD_CONTROLS_KEEP = {
    "JoystickBG.png",
    "Atlas_JoystickHandle.png",
    "Atlas_ButtonRound1.png",
    "Atlas_ButtonRound2.png",
    "Atlas_ButtonRound3.png",
    "Atlas_ButtonRound4.png",
    "Atlas_ButtonRound5.png",
    "Atlas_Jump.png",
    "Atlas_Crouch.png",
    "Atlas_Run.png",
    "Atlas_Aim.png",
    "Atlas_Eye.png",
    "Atlas_Hand.png",
    "Atlas_Mark.png",
    "Atlas_Binoculars.png",
    "Atlas_Radio.png",
    "Atlas_Sound.png",
    "Atlas_Bar.png",
    "Atlas_Blood.png",
    "BloodSplatter.png",
    "CompassSpinningWheelBg.png",
    "CompassSpinningWheelSideArrow.png",
    "CompassSpinningWheelSideElement.png",
    "Btn_Close1.png",
}

WEATHER_VFX_KEEP = {
    "DAX_Rain_0.png",
    "RainEmitCircle.png",
    "SnowParticle.png",
    "GroundFogPuff.png",
    "CloudsMask.png",
    "T_particle_cloud_01_M.png",
    "wind_compass.png",
    "wind_arrow.png",
    "DiffuseMap_Snow.png",
}

WEATHER_AUDIO_KEEP = {
    "ForestAmbince.wav",
    "RainAmbience.wav",
    "SnowAmbience.wav",
    "WinterAmbience.wav",
    "DesertAmbience.wav",
    "Gaia Ambient Audio Night.wav",
    "IndoorAmbience.wav",
}

UI_AUDIO_KEEP = {
    "ShortBeep.wav",
    "Swoosh1.wav",
    "Success 6.wav",
    "Error 4.wav",
    "Footsteps Concrete Running.wav",
    "Footsteps Concrete Running 2.wav",
    "Footsteps Concrete Running 3.wav",
    "Footsteps Concrete Running 4.wav",
}


def ensure_downloads() -> dict[str, Path]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for name in PACK_NAMES:
        dest = CACHE_DIR / name
        if not dest.exists() or dest.stat().st_size < 1024 * 1024:
            url = f"{RELEASE_BASE}/{name}"
            print(f"[PackFetch] Downloading {name} ...")
            with urllib.request.urlopen(url, timeout=180) as resp, open(dest, "wb") as fh:
                shutil.copyfileobj(resp, fh)
        else:
            print(f"[PackFetch] Cached {name} ({dest.stat().st_size / 1048576:.1f} MB)")
        paths[name] = dest
    return paths


def save_resized_png(raw_bytes: bytes, out_path: Path, max_dim: int = 512, fix_zero_alpha: bool = False) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(BytesIO(raw_bytes))
    if fix_zero_alpha and im.mode in ("RGBA", "LA"):
        rgba = im.convert("RGBA")
        # Splatmaps with unused 4th layer have A=0 everywhere; setting A=255 stops mipmap/ETC2 RGB wiping.
        extrema = rgba.getextrema()
        if extrema[3] == (0, 0):
            r, g, b, _ = rgba.split()
            rgba = Image.merge("RGBA", (r, g, b, Image.new("L", rgba.size, 255)))
        im = rgba
    if max(im.size) > max_dim:
        scale = max_dim / float(max(im.size))
        nw = max(4, int(round(im.size[0] * scale)))
        nh = max(4, int(round(im.size[1] * scale)))
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    im.save(out_path, optimize=True)


def wav_to_ogg(wav_bytes: bytes, out_ogg: Path, tmp_dir: Path) -> None:
    out_ogg.parent.mkdir(parents=True, exist_ok=True)
    tmp_wav = tmp_dir / "temp_in.wav"
    tmp_wav.write_bytes(wav_bytes)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_wav), "-c:a", "libvorbis", "-q:a", "3", str(out_ogg)],
        check=True,
    )
    tmp_wav.unlink(missing_ok=True)


def stage_pack_01(zip_path: Path) -> None:
    out_p1 = ASSETS_DIR / "01_map_terrain"
    raw_terr = RAW_GLB_DIR / "terrains"
    raw_terr.mkdir(parents=True, exist_ok=True)
    needed_layers: set[str] = set()

    with zipfile.ZipFile(zip_path) as zf:
        # 1. Terrains metadata, splatmaps, raw GLBs for Blender UV+Normal enrichment
        for tn in sorted(TERRAINS_KEEP):
            base = f"01_Map_Terrain_And_Ground/terrains/{tn}/{tn}"
            t_out = out_p1 / "terrains" / tn
            t_out.mkdir(parents=True, exist_ok=True)

            info_p = f"{base}_terrain_info.json"
            if info_p in zf.namelist():
                raw_info = zf.read(info_p)
                (t_out / f"{tn}_terrain_info.json").write_bytes(raw_info)
                info = json.loads(raw_info)
                for lyr in info.get("terrain_layers", []):
                    needed_layers.add(lyr)

            trees_p = f"{base}_trees.json"
            if trees_p in zf.namelist():
                (t_out / f"{tn}_trees.json").write_bytes(zf.read(trees_p))

            splat_p = f"{base}_splatmap_0.png"
            if splat_p in zf.namelist():
                save_resized_png(zf.read(splat_p), t_out / f"{tn}_splatmap_0.png", max_dim=512, fix_zero_alpha=True)

            glb_p = f"{base}_mesh.glb"
            if glb_p in zf.namelist():
                (raw_terr / f"{tn}_mesh.glb").write_bytes(zf.read(glb_p))

        # 2. Ground textures referenced by active terrain layers (plus Layer JSONs)
        gtex_out = out_p1 / "ground_textures"
        gtex_out.mkdir(parents=True, exist_ok=True)
        for n in sorted(zf.namelist()):
            if not n.startswith("01_Map_Terrain_And_Ground/ground_textures/") or not n.endswith("_layer.json"):
                continue
            lj = json.loads(zf.read(n))
            if lj.get("name") not in needed_layers:
                continue
            (gtex_out / Path(n).name).write_bytes(zf.read(n))
            for key in ("albedo", "normal"):
                fname = lj.get(key)
                if fname:
                    z_img = f"01_Map_Terrain_And_Ground/ground_textures/{fname}"
                    if z_img in zf.namelist():
                        save_resized_png(zf.read(z_img), gtex_out / fname, max_dim=512, fix_zero_alpha=False)

        # 3. Grass foliage cards
        grass_out = out_p1 / "grass_and_foliage"
        grass_out.mkdir(parents=True, exist_ok=True)
        for gf in ("GrassFrond01AlbedoAlpha 1.png", "Grass01a_AlbedoTransparency.png", "Grass01c_AlbedoTransparency.png"):
            zp = f"01_Map_Terrain_And_Ground/grass_and_foliage/{gf}"
            if zp in zf.namelist():
                save_resized_png(zf.read(zp), grass_out / gf.replace(" ", "_"), max_dim=512)
    print(f"[PackFetch] Staged Pack 01 terrains ({len(TERRAINS_KEEP)}) & layers ({len(needed_layers)})")


def stage_pack_02(zip_path: Path) -> None:
    for sub in ("trees", "rocks", "distant_mountains", "tree_textures"):
        (RAW_GLB_DIR / sub).mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as zf:
        for nm in sorted(TREES_MODELS_KEEP):
            zp = f"02_Trees_Rocks_And_Mountains/trees/models_3d/{nm}"
            if zp in zf.namelist():
                (RAW_GLB_DIR / "trees" / nm).write_bytes(zf.read(zp))

        for src_nm, dst_nm in TREES_STANDALONE_RENAME.items():
            zp = f"02_Trees_Rocks_And_Mountains/trees/standalone_meshes/{src_nm}"
            if zp in zf.namelist():
                (RAW_GLB_DIR / "trees" / dst_nm).write_bytes(zf.read(zp))

        for nm in sorted(ROCKS_KEEP):
            zp = f"02_Trees_Rocks_And_Mountains/rocks/models_3d/{nm}"
            if zp in zf.namelist():
                (RAW_GLB_DIR / "rocks" / nm).write_bytes(zf.read(zp))

        for nm in sorted(MOUNTAINS_KEEP):
            zp = f"02_Trees_Rocks_And_Mountains/distant_mountains/models_3d/{nm}"
            if zp in zf.namelist():
                (RAW_GLB_DIR / "distant_mountains" / nm).write_bytes(zf.read(zp))

        # Support leaf/bark textures for Oak & Beech standalone meshes
        for tex_nm in ("oak_leaves_color.png", "oak_bark_color.png", "beech_leaves_2_color.png", "beech_bark_color.png", "acacia_leaves_color.png", "acacia_bark_color.png"):
            zp = f"02_Trees_Rocks_And_Mountains/trees/textures/{tex_nm}"
            if zp in zf.namelist():
                save_resized_png(zf.read(zp), RAW_GLB_DIR / "tree_textures" / tex_nm, max_dim=512)
    print("[PackFetch] Staged Pack 02 raw GLBs for Blender normalization.")


def stage_pack_03(zip_path: Path, tmp_dir: Path) -> None:
    out_p3 = ASSETS_DIR / "03_skybox_weather"
    (out_p3 / "skyboxes").mkdir(parents=True, exist_ok=True)
    (out_p3 / "weather_vfx").mkdir(parents=True, exist_ok=True)
    (out_p3 / "weather_audio").mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as zf:
        for nm in sorted(PANORAMAS_KEEP):
            zp = f"03_Skyboxes_And_Weather/skyboxes_panorama_godot/{nm}"
            if zp in zf.namelist():
                (out_p3 / "skyboxes" / nm).write_bytes(zf.read(zp))

        for nm in sorted(WEATHER_VFX_KEEP):
            zp = f"03_Skyboxes_And_Weather/weather_vfx/{nm}"
            if zp in zf.namelist():
                save_resized_png(zf.read(zp), out_p3 / "weather_vfx" / nm, max_dim=512)

        for nm in sorted(WEATHER_AUDIO_KEEP):
            zp = f"03_Skyboxes_And_Weather/weather_audio/{nm}"
            if zp in zf.namelist():
                wav_to_ogg(zf.read(zp), out_p3 / "weather_audio" / f"{Path(nm).stem}.ogg", tmp_dir)
    print(f"[PackFetch] Staged Pack 03 panoramas ({len(PANORAMAS_KEEP)}), VFX & OGG audio.")


def stage_pack_04(zip_path: Path, tmp_dir: Path) -> None:
    out_p4 = ASSETS_DIR / "04_controls_hud"
    (out_p4 / "controls").mkdir(parents=True, exist_ok=True)
    (out_p4 / "audio").mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as zf:
        for nm in sorted(HUD_CONTROLS_KEEP):
            zp = f"04_Controls_And_HUD_Buttons/gameplay_controls/{nm}"
            if zp in zf.namelist():
                save_resized_png(zf.read(zp), out_p4 / "controls" / nm, max_dim=512)

        for nm in sorted(UI_AUDIO_KEEP):
            zp = f"04_Controls_And_HUD_Buttons/ui_audio/{nm}"
            if zp in zf.namelist():
                safe_stem = Path(nm).stem.replace(" ", "_")
                wav_to_ogg(zf.read(zp), out_p4 / "audio" / f"{safe_stem}.ogg", tmp_dir)
    print("[PackFetch] Staged Pack 04 HUD controls & OGG SFX.")


def main() -> None:
    tmp_dir = Path("/tmp/deer_pack_work")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    zips = ensure_downloads()
    stage_pack_01(zips["01_Map_Terrain_And_Ground.zip"])
    stage_pack_02(zips["02_Trees_Rocks_And_Mountains.zip"])
    stage_pack_03(zips["03_Skyboxes_And_Weather.zip"], tmp_dir)
    stage_pack_04(zips["04_Controls_And_HUD_Buttons.zip"], tmp_dir)
    print("[PackFetch] All 4 DeerAssetsFactory packs staged cleanly!")


if __name__ == "__main__":
    main()
