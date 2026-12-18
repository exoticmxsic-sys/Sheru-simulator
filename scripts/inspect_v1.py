#!/usr/bin/env python3
"""Focused Build-4 inspection:
1. Full Building City (sa1[568]) gridded PNG + UV/slot mapping + GunShop Screen
2. AudioClip/AudioSource/MonoBehaviour wiring for Ambient, Talk, Chhotu, Sherni, Car, Story Narration
3. Full Sheru Bhai Mansion (17041) hierarchy (sofas, gate objects, middle divider wall)
4. Standalone sb=0 buildings/landmarks/Mystery Place objects + Showroom/Vehicle prefabs/spots
5. Street NPCs, Guards, Bodyguards, Weapon NPCs & textures
"""

from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import UnityPy


def read_safe(obj):
    try:
        return obj.read()
    except Exception:
        return None


def deref_pptr(p):
    if not p or not getattr(p, "path_id", 0):
        return None
    try:
        return p.deref()
    except Exception:
        return None


def dump_tree_dict(val, depth=0):
    if depth > 4:
        return "..."
    if isinstance(val, dict):
        if "m_FileID" in val and "m_PathID" in val:
            return f"PPtr(f={val['m_FileID']},pid={val['m_PathID']})"
        return {k: dump_tree_dict(v, depth + 1) for k, v in val.items()}
    if isinstance(val, list):
        return [dump_tree_dict(v, depth + 1) for v in val[:25]]
    if isinstance(val, (bytes, bytearray)):
        return f"<bytes:{len(val)}>"
    return val


def main():
    out_dir = Path("inspect_v1_out")
    tex_dir = out_dir / "b4_textures"
    tex_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env = UnityPy.load("v1_data/datapack.unity3d")
    l1 = env.file.files.get("level1")
    sa1 = env.file.files.get("sharedassets1.assets")
    res = env.file.files.get("resources.assets")

    # 1. Export full 2048x2048 Building City (sa1[568]) with 128px numbered grid + Building Town GPT + GunShop Screen
    for pid, fname in [(568, "building_city_grid.png"), (435, "building_town_gpt.png"), (357, "gunshop_screen.png")]:
        o = sa1.objects.get(pid)
        if o:
            d = read_safe(o)
            if d:
                im = d.image.convert("RGBA")
                if pid == 568:
                    draw = ImageDraw.Draw(im)
                    w, h = im.size
                    for x in range(0, w, 128):
                        draw.line([(x, 0), (x, h)], fill=(255, 40, 40, 220), width=2)
                        draw.text((x + 4, 4), str(x), fill=(255, 255, 0, 255))
                        draw.text((x + 4, h // 2 + 4), str(x), fill=(255, 255, 0, 255))
                    for y in range(0, h, 128):
                        draw.line([(0, y), (w, y)], fill=(40, 255, 40, 220), width=2)
                        draw.text((4, y + 4), str(y), fill=(255, 255, 0, 255))
                        draw.text((w // 2 + 4, y + 4), str(y), fill=(255, 255, 0, 255))
                im.save(tex_dir / fname)

    # Index level1 GameObjects & Transforms
    gos = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name == "GameObject"}
    tfs = {pid: read_safe(o) for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
    go_to_tf = {}
    tf_parent = {}
    tf_children = {}
    for pid, td in tfs.items():
        if not td:
            continue
        gp = getattr(getattr(td, "m_GameObject", None), "path_id", 0)
        if gp:
            go_to_tf[gp] = pid
        par = getattr(getattr(td, "m_Father", None), "path_id", 0)
        tf_parent[pid] = par
        tf_children[pid] = [getattr(c, "path_id", 0) for c in getattr(td, "m_Children", [])]

    def go_name(gid):
        g = gos.get(gid)
        return getattr(g, "m_Name", f"?{gid}") if g else f"?{gid}"

    def world_pos(tf_pid):
        x, y, z = 0.0, 0.0, 0.0
        cur = tf_pid
        seen = set()
        while cur and cur in tfs and cur not in seen:
            seen.add(cur)
            lp = getattr(tfs[cur], "m_LocalPosition", None)
            if lp:
                x += float(getattr(lp, "x", 0.0))
                y += float(getattr(lp, "y", 0.0))
                z += float(getattr(lp, "z", 0.0))
            cur = tf_parent.get(cur, 0)
        return (round(x, 2), round(y, 2), round(z, 2))

    # 2. AudioClips & MonoBehaviours + AudioSources check
    out.append("=== AUDIO CLIPS IN SA1 ===")
    for pid, o in sa1.objects.items():
        if o.type.name == "AudioClip":
            tt = o.read_typetree()
            mr = tt.get("m_Resource", {})
            out.append(
                f"  sa1[{pid}] '{tt.get('m_Name')}' len={tt.get('m_Length', 0):.2f}s "
                f"ch={tt.get('m_Channels')} hz={tt.get('m_Frequency')} bits={tt.get('m_BitsPerSample')} "
                f"fmt={tt.get('m_CompressionFormat')} load={tt.get('m_LoadType')} preload={tt.get('m_PreloadAudioData')} "
                f"off={mr.get('m_Offset')} sz={mr.get('m_Size')}"
            )

    out.append("\n=== AUDIO-RELATED GAMEOBJECTS & MONOBEHAVIOURS IN LEVEL1 ===")
    interesting_names = ("ambient", "talk", "chhotu", "sherni", "greet", "voice", "story", "narration", "car", "guard", "bodyguard", "npc", "player", "gun shop", "gunshop")
    for gid, g in gos.items():
        if not g:
            continue
        nm = getattr(g, "m_Name", "")
        nl = nm.lower()
        if any(k in nl for k in interesting_names):
            comps = []
            for cpptr in getattr(g, "m_Component", []):
                cobj = deref_pptr(getattr(cpptr, "component", cpptr))
                if not cobj:
                    continue
                try:
                    if cobj.type.name == "AudioSource":
                        att = cobj.read_typetree()
                        comps.append(f"AudioSource(clip={att.get('m_audioClip')}, playOnAwake={att.get('m_PlayOnAwake')}, loop={att.get('m_Loop')}, vol={att.get('m_Volume')})")
                    elif cobj.type.name == "MonoBehaviour":
                        scr = deref_pptr(getattr(read_safe(cobj), "m_Script", None))
                        snm = getattr(read_safe(scr), "m_Name", "?") if scr else "?"
                        mtt = cobj.read_typetree()
                        keys = [f"{k}={v}" for k, v in mtt.items() if k not in ("m_ObjectHideFlags", "m_CorrespondingSourceObject", "m_PrefabInstance", "m_PrefabAsset", "m_GameObject", "m_Enabled", "m_Script", "m_EditorHideFlags", "m_EditorClassIdentifier")]
                        comps.append(f"MB[{snm}]: " + ", ".join(keys[:12]))
                except Exception as e:
                    comps.append(f"{cobj.type.name}(err={e})")
            if comps:
                tfp = go_to_tf.get(gid, 0)
                out.append(f"  go={gid} '{nm}' act={getattr(g, 'm_IsActive', True)} pos={world_pos(tfp)}")
                for c in comps:
                    out.append(f"    {c[:240]}")

    # 3. Full Mansion (17041) hierarchy
    out.append("\n=== MANSION (go=17041) FULL HIERARCHY ===")
    def dump_subtree(gid, indent=0, max_depth=5):
        if indent > max_depth or gid not in gos:
            return
        g = gos[gid]
        tfp = go_to_tf.get(gid, 0)
        lp = getattr(tfs[tfp], "m_LocalPosition", None) if tfp in tfs else None
        lps = f"({lp.x:.2f},{lp.y:.2f},{lp.z:.2f})" if lp else "?"
        ctypes = []
        for cpptr in getattr(g, "m_Component", []):
            cobj = deref_pptr(getattr(cpptr, "component", cpptr))
            if cobj and cobj.type.name != "Transform":
                ctypes.append(cobj.type.name)
        out.append(f"{'  '*indent}- go={gid} '{getattr(g,'m_Name','')}' act={getattr(g,'m_IsActive',True)} lpos={lps} wpos={world_pos(tfp)} comps={ctypes}")
        for cp in tf_children.get(tfp, []):
            if cp in tfs:
                cg = getattr(getattr(tfs[cp], "m_GameObject", None), "path_id", 0)
                if cg:
                    dump_subtree(cg, indent + 1, max_depth)

    dump_subtree(17041, max_depth=4)

    # Also World/Sherni Spots, World/Chhota Sheru Spots, Sitting/Chairs/Gates near Mansion
    out.append("\n=== ALL SPOTS / SEATING / DOORS NEAR MANSION (x:990..1120, z:-120..40) ===")
    for gid, g in gos.items():
        if not g:
            continue
        tfp = go_to_tf.get(gid, 0)
        wx, wy, wz = world_pos(tfp)
        if 990 <= wx <= 1120 and -120 <= wz <= 40:
            nm = getattr(g, "m_Name", "")
            if any(k in nm.lower() for k in ("sofa", "chair", "sit", "throne", "bench", "table", "wall", "gate", "door", "pillar", "spot", "car", "guard", "fountain", "bed", "div", "fence", "flower", "pot", "plant")):
                out.append(f"  go={gid} '{nm}' act={getattr(g,'m_IsActive',True)} w=({wx},{wy},{wz})")

    # 4. Standalone vehicles, parked cars, Showroom, Airport, Cave, Mystery Places candidates
    out.append("\n=== VEHICLES & MYSTERY LANDMARK CANDIDATES IN LEVEL1 ===")
    for gid, g in gos.items():
        if not g:
            continue
        nm = getattr(g, "m_Name", "")
        nl = nm.lower()
        if any(k in nl for k in ("rolls", "vagon", "housecarspot", "showroom", "garage", "cave", "stunt", "mega ramp", "wall of death", "aircraft", "helicopter", "jetski", "police", "car ", "car_", "bike", "tank", "bodyguard", "guard", "enemy")):
            tfp = go_to_tf.get(gid, 0)
            ctypes = [cobj.type.name for cpptr in getattr(g, "m_Component", []) if (cobj := deref_pptr(getattr(cpptr, "component", cpptr))) and cobj.type.name != "Transform"]
            out.append(f"  go={gid} '{nm}' act={getattr(g,'m_IsActive',True)} w={world_pos(tfp)} comps={ctypes}")

    # 5. Resources.assets prefabs/vehicles & textures (to see all NPC & car textures + SpawnVehicles/Cars prefabs)
    if res:
        out.append("\n=== RESOURCES.ASSETS GAMEOBJECTS & NPC/CAR TEXTURES ===")
        res_gos = [read_safe(o).m_Name for o in res.objects.values() if o.type.name == "GameObject" and read_safe(o)]
        out.append(f"  Total res GameObjects: {len(res_gos)} sample={res_gos[:80]}")
        for pid, o in res.objects.items():
            if o.type.name == "Texture2D":
                d = read_safe(o)
                if d and any(k in (d.m_Name or "").lower() for k in ("char", "npc", "monkey", "woman", "suit", "lion", "tiger", "fox", "donkey", "poodle", "snake", "elephant", "bear", "panda", "wolf", "rhino", "panther", "guard", "car", "bike", "rolls", "jesco", "hurakan", "svz", "terzio")):
                    out.append(f"  res[{pid}] {d.m_Width}x{d.m_Height} '{d.m_Name}'")

    # 6. Check all textures in sa1 related to NPCs, Characters, Buildings, City
    out.append("\n=== SA1 CHAR / NPC / GUARD / VEHICLE TEXTURES ===")
    for pid, o in sa1.objects.items():
        if o.type.name == "Texture2D":
            d = read_safe(o)
            if d and any(k in (d.m_Name or "").lower() for k in ("npc", "guard", "char", "woman", "monkey", "snake", "panda", "bear", "elephant", "sherni", "tiger", "wolf", "rhino", "panther", "lion", "dress", "building", "gunshop", "poster", "tv", "news")):
                out.append(f"  sa1[{pid}] {d.m_Width}x{d.m_Height} '{d.m_Name}'")

    (out_dir / "b4_deep_inspect.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b4_deep_inspect.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
