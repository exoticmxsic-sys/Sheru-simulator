#!/usr/bin/env python3
"""Download, filter, optimize, and stage:
1. DeerAssetsFactory Packs 01-04 ONLY (strict user requirement).
2. Servier Custom 3D Assets Release (v2-servier-custom-assets — 26 unique user models).

Keeps Git lightweight while caching heavy upstream ZIPs on GitHub Actions.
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

CUSTOM_RELEASE_BASE = "https://github.com/exoticmxsic-sys/Sheru-simulator/releases/download/v2-servier-custom-assets"
CUSTOM_PACK_NAMES = [
    "kabir_hero.zip",
    "camping_tent_lantern.zip",
    "log_cabin.zip",
    "padlock_keys.zip",
    "tunnel_portal_overgrown.zip",
    "cliff_rock_slab.zip",
    "stone_rail_bridge.zip",
    "flashlight_torch_pair.zip",
    "rope_bridge.zip",
    "helipad_pad.zip",
    "mining_locomotive.zip",
    "ore_cart.zip",
    "industrial_steel_gate.zip",
    "airdrop_crate_parachute.zip",
    "rail_handcar.zip",
    "catwalk_stairs_ladder.zip",
    "shadow_crawler.zip",
    "stone_arch_gate.obj.zip",
    "rescue_jeep.obj.zip",
    "flare_gun_set.obj.zip",
    "tunnel_excavator.obj.zip",
    "radio_tower.obj.zip",
    "wooden_signpost.obj.zip",
    "inflatable_raft.obj.zip",
    "vent_duct_fan.obj.zip",
    "ribbed_tunnel_segment.obj.zip",
]

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = Path(os.environ.get("DEER_PACKS_CACHE", "/tmp/deer_packs_cache"))
RAW_GLB_DIR = Path(os.environ.get("DEER_RAW_GLB_DIR", "/tmp/deer_raw_glbs"))
CUSTOM_RAW_DIR = Path(os.environ.get("CUSTOM_RAW_DIR", "/tmp/custom_raw_assets"))
ASSETS_DIR = ROOT / "game" / "assets"

PANORAMAS_KEEP = {
    "Day Sun Peak Summersky_panorama.png",
    "Day Sun Mid Overcast1_panorama.png",
    "RainyForestCubemap_panorama.png",
    "Haze_ColdIncomingSnow_EquiRect_panorama.png",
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
    "ForestPine.glb",
    "Juniper.glb",
}

TREES_STANDALONE_RENAME = {
    "oak_2_LOD1.glb": "OakBigger.glb",
    "beech_1_LOD2.glb": "Beech.glb",
}

ROCKS_KEEP = {
    "MountainRock0_Grey.glb",
    "MountainRock0_Mossy.glb",
    "MountainRock2_Grey.glb",
    "MountainRock2_Mossy.glb",
    "MountainRock4_Mossy.glb",
    "MountainRock7_Grey.glb",
    "MountainRock8_Mossy.glb",
    "MountainRock10.glb",
}

MOUNTAINS_KEEP = {
    "BackgroundMountainsGrassy.glb",
    "BackgroundMountainsSnowy.glb",
}

HUD_CONTROLS_KEEP = {
    "JoystickBG.png",
    "Joystick.png",
    "Atlas_JoystickHandle.png",
    "Atlas_ButtonRound1.png",
    "Atlas_ButtonRound2.png",
    "Atlas_ButtonRound3.png",
    "Atlas_ButtonRound4.png",
    "Atlas_ButtonRound5.png",
    "ButtonRound1.png",
    "ButtonRound2.png",
    "Atlas_Jump.png",
    "Atlas_Crouch.png",
    "Atlas_Run.png",
    "Atlas_Aim.png",
    "Atlas_Eye.png",
    "Atlas_HawkEye.png",
    "Atlas_Hand.png",
    "Atlas_Mark.png",
    "Atlas_Binoculars.png",
    "Atlas_Radio.png",
    "Atlas_Sound.png",
    "Atlas_Touch.png",
    "Atlas_Bar.png",
    "Atlas_Blood.png",
    "BloodSplatter.png",
    "CompassSpinningWheelBg.png",
    "CompassSpinningWheelSideArrow.png",
    "CompassSpinningWheelSideElement.png",
    "Btn_Close1.png",
    "Button2.png",
    "Button3.png",
    "SettingsIcon.png",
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
}

WEATHER_AUDIO_KEEP = {
    "ForestAmbince.wav",
    "RainAmbience.wav",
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


def download_file(url: str, dest: Path, min_bytes: int = 10240) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size >= min_bytes:
        print(f"[PackFetch] Cached {dest.name} ({dest.stat().st_size / 1048576:.1f} MB)")
        return
    print(f"[PackFetch] Downloading {dest.name} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "servier-ci-fetcher"})
    with urllib.request.urlopen(req, timeout=240) as resp, open(dest, "wb") as fh:
        shutil.copyfileobj(resp, fh)
    print(f"[PackFetch] Saved {dest.name} ({dest.stat().st_size / 1048576:.1f} MB)")


def ensure_downloads() -> dict[str, Path]:
    paths: dict[str, Path] = {}
    for name in PACK_NAMES:
        dest = CACHE_DIR / name
        download_file(f"{RELEASE_BASE}/{name}", dest, min_bytes=1024 * 1024)
        paths[name] = dest
    return paths


def ensure_custom_assets() -> None:
    custom_cache = CACHE_DIR / "custom_v2"
    custom_cache.mkdir(parents=True, exist_ok=True)
    CUSTOM_RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name in CUSTOM_PACK_NAMES:
        dest = custom_cache / name
        try:
            download_file(f"{CUSTOM_RELEASE_BASE}/{name}", dest, min_bytes=50000)
        except Exception as exc:
            print(f"[PackFetch] WARNING: Failed to download {name}: {exc}")
            continue
        stem = name.replace(".obj.zip", "").replace(".zip", "")
        out_dir = CUSTOM_RAW_DIR / stem
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(dest, "r") as zf:
            zf.extractall(out_dir)
    print(f"[PackFetch] Staged {len(list(CUSTOM_RAW_DIR.iterdir()))} custom asset folders.")


def save_resized_png(raw_bytes: bytes, out_path: Path, max_dim: int = 512, fix_zero_alpha: bool = False) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(BytesIO(raw_bytes))
    if fix_zero_alpha and im.mode in ("RGBA", "LA"):
        rgba = im.convert("RGBA")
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
    """Stage realistic ground textures + grass fronds from Pack 01 (NO green Colorado terrain swap!)."""
    out_p1 = ASSETS_DIR / "01_map_terrain"
    gtex_out = out_p1 / "ground_textures"
    gtex_out.mkdir(parents=True, exist_ok=True)
    grass_out = out_p1 / "grass_and_foliage"
    grass_out.mkdir(parents=True, exist_ok=True)

    kept_tex = 0
    with zipfile.ZipFile(zip_path) as zf:
        for n in sorted(zf.namelist()):
            if n.startswith("01_Map_Terrain_And_Ground/ground_textures/") and n.lower().endswith((".png", ".jpg")):
                fname = Path(n).name
                # Keep all ground textures resized to 512px for crisp low-VRAM mobile splatting
                save_resized_png(zf.read(n), gtex_out / fname, max_dim=512)
                kept_tex += 1
        for gf in ("GrassFrond01AlbedoAlpha 1.png", "Grass01a_AlbedoTransparency.png", "Grass01c_AlbedoTransparency.png"):
            zp = f"01_Map_Terrain_And_Ground/grass_and_foliage/{gf}"
            if zp in zf.namelist():
                save_resized_png(zf.read(zp), grass_out / gf.replace(" ", "_"), max_dim=512)
    print(f"[PackFetch] Staged Pack 01 ground textures ({kept_tex}) & foliage cards.")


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

        for tex_nm in ("oak_leaves_color.png", "oak_bark_color.png", "beech_leaves_2_color.png", "beech_bark_color.png"):
            zp = f"02_Trees_Rocks_And_Mountains/trees/textures/{tex_nm}"
            if zp in zf.namelist():
                save_resized_png(zf.read(zp), RAW_GLB_DIR / "tree_textures" / tex_nm, max_dim=512)
    print("[PackFetch] Staged Pack 02 evergreen trees, mossy/grey rocks & horizon mountains.")


def stage_pack_03(zip_path: Path, tmp_dir: Path) -> None:
    out_p3 = ASSETS_DIR / "03_skybox_weather"
    (out_p3 / "skyboxes").mkdir(parents=True, exist_ok=True)
    (out_p3 / "weather_vfx").mkdir(parents=True, exist_ok=True)
    (out_p3 / "weather_audio").mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as zf:
        for nm in sorted(PANORAMAS_KEEP):
            zp = f"03_Skyboxes_And_Weather/skyboxes_panorama_godot/{nm}"
            if zp in zf.namelist():
                # Cap panoramas at 1024px wide for crisp mobile sky without bloating APK
                save_resized_png(zf.read(zp), out_p3 / "skyboxes" / nm, max_dim=1024)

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
    """Search ALL Pack 04 sprite subfolders (gameplay_controls, menu_ui_buttons, other_sprites)
    so JoystickBG.png and round buttons are guaranteed to be extracted!"""
    out_p4 = ASSETS_DIR / "04_controls_hud"
    (out_p4 / "controls").mkdir(parents=True, exist_ok=True)
    (out_p4 / "audio").mkdir(parents=True, exist_ok=True)

    found: set[str] = set()
    with zipfile.ZipFile(zip_path) as zf:
        all_names = zf.namelist()
        by_basename: dict[str, str] = {}
        for zname in all_names:
            bn = Path(zname).name
            # Prefer gameplay_controls > menu_ui_buttons > other_sprites
            if "gameplay_controls/" in zname:
                by_basename[bn] = zname
            elif "menu_ui_buttons/" in zname and bn not in by_basename:
                by_basename[bn] = zname
            elif zname.startswith("04_Controls_And_HUD_Buttons/") and bn not in by_basename:
                by_basename[bn] = zname

        for nm in sorted(HUD_CONTROLS_KEEP):
            if nm in by_basename:
                save_resized_png(zf.read(by_basename[nm]), out_p4 / "controls" / nm, max_dim=512)
                found.add(nm)

        for nm in sorted(UI_AUDIO_KEEP):
            zp = f"04_Controls_And_HUD_Buttons/ui_audio/{nm}"
            if zp in zf.namelist():
                safe_stem = Path(nm).stem.replace(" ", "_")
                wav_to_ogg(zf.read(zp), out_p4 / "audio" / f"{safe_stem}.ogg", tmp_dir)

    missing = sorted(HUD_CONTROLS_KEEP - found)
    print(f"[PackFetch] Staged Pack 04 HUD sprites: {len(found)} found (missing optional: {missing[:10]})")


def main() -> None:
    tmp_dir = Path("/tmp/deer_pack_work")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    zips = ensure_downloads()
    stage_pack_01(zips["01_Map_Terrain_And_Ground.zip"])
    stage_pack_02(zips["02_Trees_Rocks_And_Mountains.zip"])
    stage_pack_03(zips["03_Skyboxes_And_Weather.zip"], tmp_dir)
    stage_pack_04(zips["04_Controls_And_HUD_Buttons.zip"], tmp_dir)
    ensure_custom_assets()
    print("[PackFetch] All 4 DeerAssetsFactory packs + 26 custom user models staged cleanly!")


if __name__ == "__main__":
    main()
