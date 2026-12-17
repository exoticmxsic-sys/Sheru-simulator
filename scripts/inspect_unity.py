#!/usr/bin/env python3
"""Deep inspection of characters, dialogues/audio, HUD buttons/joysticks, and map buildings."""

import json
import re
import subprocess
from pathlib import Path
import UnityPy


def read_safe(obj):
    try:
        return obj.read()
    except Exception:
        return None


def inspect_resources_map(env, out):
    out.append("=== RESOURCE MANAGER (globalgamemanagers) ===")
    ggm = env.file.files.get("globalgamemanagers")
    if not ggm:
        out.append("  globalgamemanagers not found")
        return
    for pid, obj in ggm.objects.items():
        if obj.type.name == "ResourceManager":
            d = obj.read()
            cnt = 0
            for path, pptr in getattr(d, "m_Container", []):
                p = getattr(pptr, "path_id", None)
                af = getattr(getattr(pptr, "assets_file", None), "name", "?")
                pl = path.lower()
                if any(k in pl for k in (
                    "voice", "audio", "sheru", "chhot", "family", "look", "suit",
                    "papa", "guard", "dialogue", "sfx", "ui", "joystick", "btn"
                )):
                    out.append(f"  RES: {path!r} -> {af}[{p}]")
                cnt += 1
            out.append(f"  Total ResourceManager entries: {cnt}")


def inspect_audioclips(env, out):
    out.append("=== AUDIOCLIPS ===")
    for fname, af in env.file.files.items():
        if not hasattr(af, "objects"):
            continue
        clips = []
        for pid, obj in af.objects.items():
            if obj.type.name == "AudioClip":
                d = read_safe(obj)
                if not d:
                    continue
                res = getattr(d, "m_Resource", None)
                src = getattr(res, "m_Source", "") if res else ""
                off = getattr(res, "m_Offset", 0) if res else 0
                sz = getattr(res, "m_Size", 0) if res else 0
                clips.append((
                    pid,
                    d.m_Name,
                    round(getattr(d, "m_Length", 0.0), 2),
                    getattr(d, "m_Frequency", 0),
                    getattr(d, "m_Channels", 0),
                    getattr(d, "m_CompressionFormat", -1),
                    src,
                    off,
                    sz,
                ))
        if clips:
            out.append(f"  [{fname}] count={len(clips)}")
            for pid, name, ln, hz, ch, fmt, src, off, sz in sorted(clips, key=lambda x: x[1].lower()):
                out.append(f"    pid={pid} name={name!r} len={ln}s {hz}Hz ch={ch} fmt={fmt} src={src!r} off={off} sz={sz}")


def inspect_textures_and_sprites(env, out, preview_dir: Path):
    out.append("=== TEXTURES (characters / HUD / buildings) ===")
    preview_dir.mkdir(parents=True, exist_ok=True)
    target_files = ("resources.assets", "sharedassets1.assets", "sharedassets2.assets", "level1", "level2", "globalgamemanagers.assets")
    char_kw = ("sheru", "chhot", "wife", "sherni", "gorilla", "monkey", "suit", "fur", "lion", "tiger", "eye", "patch", "patti", "mask", "glass", "shade", "hat", "cap", "crown", "skin", "cloth", "jacket", "pant", "face", "head", "hair", "body", "character", "tps", "enemy", "police", "gangster")
    hud_kw = ("joystick", "joy", "pad", "thumb", "knob", "stick", "btn", "button", "shoot", "fire", "punch", "kick", "jump", "sprint", "run", "fly", "car", "bike", "tank", "jet", "nos", "brake", "wheelie", "pickup", "throw", "talk", "phone", "map", "radar", "hud", "weapon", "aim", "crosshair", "health", "stamina", "icon", "control", "pause", "setting")
    bld_kw = ("build", "house", "home", "sheru", "city", "town", "road", "street", "shop", "mall", "police", "airport", "villa", "mansion", "wall", "roof", "window", "door", "brick", "concrete", "grass", "ground", "terrain", "atlas", "env", "sky", "prop", "billboard", "sign", "hospital", "hotel", "tower", "bridge")

    for fname in target_files:
        af = env.file.files.get(fname)
        if not af:
            continue
        texs = []
        for pid, obj in af.objects.items():
            if obj.type.name == "Texture2D":
                d = read_safe(obj)
                if not d:
                    continue
                texs.append((pid, d))
        out.append(f"  [{fname}] total Texture2D={len(texs)}")
        for pid, d in sorted(texs, key=lambda x: (x[1].m_Name or "").lower()):
            nl = (d.m_Name or "").lower()
            cats = []
            if any(k in nl for k in char_kw):
                cats.append("CHAR")
            if any(k in nl for k in hud_kw):
                cats.append("HUD")
            if any(k in nl for k in bld_kw):
                cats.append("BLD")
            cat_str = ",".join(cats) if cats else "OTHER"
            fmt = getattr(d, "m_TextureFormat", "?")
            out.append(f"    [{cat_str}] pid={pid} {d.m_Width}x{d.m_Height} fmt={fmt} name={d.m_Name!r}")
            # Save small preview PNGs for CHAR / HUD / BLD textures
            if cats and d.m_Width <= 2048 and d.m_Height <= 2048:
                try:
                    sub = preview_dir / cats[0].lower()
                    sub.mkdir(parents=True, exist_ok=True)
                    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in (d.m_Name or "noname"))[:45]
                    img = d.image
                    if max(img.size) > 512:
                        img.thumbnail((512, 512))
                    img.save(sub / f"{fname}_{pid}_{d.m_Width}x{d.m_Height}_{safe}.png")
                except Exception:
                    pass


def build_scene_graph(af):
    """Build Transform hierarchy & component maps for an AssetFile."""
    gos = {}
    transforms = {}
    comp_map = {}
    for pid, obj in af.objects.items():
        tname = obj.type.name
        if tname == "GameObject":
            d = read_safe(obj)
            if d:
                gos[pid] = d
        elif tname in ("Transform", "RectTransform"):
            d = read_safe(obj)
            if d:
                transforms[pid] = d
        elif tname in ("MeshRenderer", "SkinnedMeshRenderer", "MeshFilter", "BoxCollider", "MeshCollider"):
            comp_map[pid] = (tname, obj)

    go_to_tf = {}
    tf_children = {}
    tf_roots = []
    for tpid, tf in transforms.items():
        go_pid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
        if go_pid:
            go_to_tf[go_pid] = tpid
        par_pid = getattr(getattr(tf, "m_Father", None), "path_id", 0)
        if par_pid:
            tf_children.setdefault(par_pid, []).append(tpid)
        else:
            tf_roots.append(tpid)
    return gos, transforms, comp_map, go_to_tf, tf_children, tf_roots


def describe_go(go, comp_map):
    comps = []
    for cpptr in getattr(go, "m_Component", []):
        cobj = cpptr.assets_file.objects.get(cpptr.path_id) if hasattr(cpptr, "assets_file") and cpptr.assets_file else None
        if cobj is None:
            continue
        tn = cobj.type.name
        extra = ""
        if tn in ("MeshRenderer", "SkinnedMeshRenderer"):
            cd = read_safe(cobj)
            if cd:
                mats = []
                for mp in getattr(cd, "m_Materials", []):
                    md = read_safe(mp) if mp and mp.path_id else None
                    if md:
                        mats.append(md.m_Name)
                sb = getattr(cd, "m_StaticBatchInfo", None)
                subcnt = getattr(sb, "subMeshCount", 0) if sb else 0
                en = getattr(cd, "m_Enabled", 1)
                extra = f"(en={en},mats={mats[:3]},staticSub={subcnt})"
                if tn == "SkinnedMeshRenderer":
                    msh = getattr(cd, "m_Mesh", None)
                    mshd = read_safe(msh) if msh and msh.path_id else None
                    if mshd:
                        extra += f"[mesh={mshd.m_Name}]"
        elif tn == "MeshFilter":
            cd = read_safe(cobj)
            if cd:
                msh = getattr(cd, "m_Mesh", None)
                mshd = read_safe(msh) if msh and msh.path_id else None
                if mshd:
                    extra = f"(mesh={mshd.m_Name})"
        comps.append(f"{tn}{extra}")
    return comps


def dump_subtree(tpid, gos, transforms, comp_map, tf_children, out, depth=0, max_depth=4, max_nodes=120, counter=None):
    if counter is None:
        counter = [0]
    if depth > max_depth or counter[0] >= max_nodes:
        return
    tf = transforms.get(tpid)
    if not tf:
        return
    go_pid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
    go = gos.get(go_pid)
    gname = getattr(go, "m_Name", "?") if go else "?"
    active = getattr(go, "m_IsActive", "?") if go else "?"
    pos = getattr(tf, "m_LocalPosition", None)
    pos_s = f"({pos.x:.1f},{pos.y:.1f},{pos.z:.1f})" if pos else ""
    comps = describe_go(go, comp_map) if go else []
    # Keep line concise
    comp_s = ", ".join(c for c in comps if not c.startswith("Transform"))
    indent = "  " * depth
    out.append(f"  {indent}- {gname!r} [go={go_pid},tf={tpid},act={active},pos={pos_s}] {comp_s}")
    counter[0] += 1
    for c_tpid in tf_children.get(tpid, []):
        dump_subtree(c_tpid, gos, transforms, comp_map, tf_children, out, depth + 1, max_depth, max_nodes, counter)


def inspect_scene_characters_and_buildings(env, out):
    for sname in ("level1", "level2"):
        af = env.file.files.get(sname)
        if not af:
            continue
        out.append(f"=== SCENE HIERARCHY: {sname} (objects={len(af.objects)}) ===")
        gos, transforms, comp_map, go_to_tf, tf_children, tf_roots = build_scene_graph(af)

        out.append(f"  Root GameObjects ({len(tf_roots)}):")
        for rt in tf_roots[:80]:
            tf = transforms[rt]
            go_pid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
            go = gos.get(go_pid)
            gname = getattr(go, "m_Name", "?") if go else "?"
            ch_cnt = len(tf_children.get(rt, []))
            pos = getattr(tf, "m_LocalPosition", None)
            pos_s = f"({pos.x:.1f},{pos.y:.1f},{pos.z:.1f})" if pos else ""
            out.append(f"    ROOT {gname!r} go={go_pid} tf={rt} children={ch_cnt} pos={pos_s}")

        # Character / Sheru / Eyepatch / Glasses / Mask / Chhotu / Family trees
        out.append(f"  [{sname}] Character & Eyepatch/Accessory search:")
        char_roots = []
        eyepatch_hits = []
        for gpid, go in gos.items():
            nl = (go.m_Name or "").lower()
            if any(k in nl for k in ("patti", "patch", "eye", "glass", "shade", "mask", "blind", "goggle", "cap", "hat", "crown")):
                eyepatch_hits.append((gpid, go.m_Name, getattr(go, "m_IsActive", "?")))
            if nl in ("sheru", "player", "vthirdpersoncamera", "tps", "chhotu", "wife", "sherni", "family", "sherupreview", "tpsselection", "sherulook"):
                char_roots.append((gpid, go.m_Name))
            elif any(k in nl for k in ("sheru", "chhotu", "sherni")) and len(tf_children.get(go_to_tf.get(gpid, 0), [])) > 0:
                char_roots.append((gpid, go.m_Name))

        out.append(f"    Eyepatch/Mask/Glass/Cap/Eye GO hits ({len(eyepatch_hits)}):")
        for gpid, gn, act in eyepatch_hits[:80]:
            comps = describe_go(gos[gpid], comp_map)
            # Get parent name too
            tpid = go_to_tf.get(gpid, 0)
            par_tpid = getattr(getattr(transforms.get(tpid), "m_Father", None), "path_id", 0) if tpid else 0
            par_gpid = getattr(getattr(transforms.get(par_tpid), "m_GameObject", None), "path_id", 0) if par_tpid else 0
            par_name = getattr(gos.get(par_gpid), "m_Name", "?") if par_gpid else "ROOT"
            out.append(f"      go={gpid} name={gn!r} (parent={par_name!r}) act={act} comps={[c for c in comps if 'Transform' not in c]}")

        seen_tf = set()
        for gpid, gn in char_roots[:15]:
            tpid = go_to_tf.get(gpid)
            if tpid and tpid not in seen_tf:
                seen_tf.add(tpid)
                out.append(f"    Subtree for {gn!r} (go={gpid}):")
                dump_subtree(tpid, gos, transforms, comp_map, tf_children, out, depth=1, max_depth=6, max_nodes=90)

        # In level2, inspect Buildings / City / Map containers & StaticBatchInfo
        if sname == "level2":
            out.append("  [level2] Map & Buildings analysis:")
            for rt in tf_roots:
                tf = transforms[rt]
                go_pid = getattr(getattr(tf, "m_GameObject", None), "path_id", 0)
                go = gos.get(go_pid)
                gname = getattr(go, "m_Name", "?") if go else "?"
                nl = gname.lower()
                if any(k in nl for k in ("city", "env", "build", "map", "town", "world", "road", "house", "sheru", "traffic", "gangster")):
                    out.append(f"    City/Env ROOT {gname!r} (go={go_pid}, children={len(tf_children.get(rt, []))}):")
                    dump_subtree(rt, gos, transforms, comp_map, tf_children, out, depth=2, max_depth=4, max_nodes=80)

            # Check how many building-like MeshRenderers are static-batched vs non-batched
            bld_static = 0
            bld_movable = 0
            bld_samples = []
            for gpid, go in gos.items():
                nl = (go.m_Name or "").lower()
                if any(k in nl for k in ("build", "house", "shop", "tower", "villa", "apartment", "hotel", "mall", "hospital", "police")):
                    has_mr = False
                    is_static = False
                    for cpptr in getattr(go, "m_Component", []):
                        cobj = cpptr.assets_file.objects.get(cpptr.path_id) if hasattr(cpptr, "assets_file") and cpptr.assets_file else None
                        if cobj and cobj.type.name == "MeshRenderer":
                            has_mr = True
                            cd = read_safe(cobj)
                            sb = getattr(cd, "m_StaticBatchInfo", None) if cd else None
                            if sb and getattr(sb, "subMeshCount", 0) > 0:
                                is_static = True
                    if has_mr:
                        if is_static:
                            bld_static += 1
                        else:
                            bld_movable += 1
                        if len(bld_samples) < 30:
                            tpid = go_to_tf.get(gpid, 0)
                            pos = getattr(transforms.get(tpid), "m_LocalPosition", None) if tpid else None
                            pos_s = f"({pos.x:.1f},{pos.y:.1f},{pos.z:.1f})" if pos else ""
                            bld_samples.append(f"{go.m_Name!r} go={gpid} static={is_static} pos={pos_s}")
            out.append(f"    Building MeshRenderers: static_batched={bld_static}, non_batched={bld_movable}")
            for bs in bld_samples:
                out.append(f"      {bs}")

            # Check UnityPy roundtrip safety check on level2 in memory!
            try:
                raw_orig = len(af.save())
                out.append(f"    [UnityPy level2.save() check] succeeded! saved_bytes={raw_orig}")
            except Exception as e:
                out.append(f"    [UnityPy level2.save() check] FAILED: {e}")


def inspect_il2cpp_methods(out):
    so_path = Path("input_data/libil2cpp.so")
    sj_path = Path("il2cpp_dump/script.json")
    sl_path = Path("il2cpp_dump/stringliteral.json")
    if not so_path.exists() or not sj_path.exists():
        out.append("Missing libil2cpp.so or script.json")
        return

    sj = json.loads(sj_path.read_text(encoding="utf-8", errors="replace"))
    addr_to_name = {}
    for m in sj.get("ScriptMethod", []):
        addr_to_name[m["Address"]] = m["Name"]
    for s in sj.get("ScriptString", []):
        addr_to_name[s["Address"]] = f"STR:{s['Value']!r}"

    ranges = [
        ("FamilyDialogueLibrary$$VoiceFor", "0x1766a4c", "0x1766b84"),
        ("FamilyDialogueLibrary$$.cctor", "0x176897c", "0x17692a4"),
        ("FamilyDialogueLibrary$$BuildChild", "0x1766cb8", "0x1767cf0"),
        ("FamilyDialogueLibrary$$BuildWife", "0x1767cf0", "0x176897c"),
        ("GuardVoice$$.cctor", "0x14e53b8", "0x14e55cc"),
        ("GuardVoice$$Load", "0x14e4f48", "0x14e51dc"),
        ("SheruLook$$.cctor", "0x1567670", "0x1567dcc"),
        ("Tps_Customization$$Start", "0x15a92d0", "0x15a94a8"),
        ("Tps_Customization$$ClickonGlasses", "0x15a950c", "0x15a964c"),
        ("Tps_Customization$$ClickonMask", "0x15a9c68", "0x15a9d94"),
        ("ImplCustomization_Tps$$ApplayCustomization", "0x1589f60", "0x158a034"),
    ]
    out.append("=== IL2CPP DISASSEMBLY (Dialogue/Voices/Looks/Customization) ===")
    for label, start, stop in ranges:
        out.append(f"--- {label} ({start}..{stop}) ---")
        cmd = ["aarch64-linux-gnu-objdump", "-d", f"--start-address={start}", f"--stop-address={stop}", str(so_path)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        # Track ADRP per register to resolve ADRP+LDR ScriptString / Metadata refs!
        adrp_pages = {}
        for line in res.stdout.splitlines():
            m_adrp = re.search(r"\badrp\s+(x\d+),\s+([0-9a-fA-F]+)", line)
            if m_adrp:
                adrp_pages[m_adrp.group(1)] = int(m_adrp.group(2), 16)
            m_ldr = re.search(r"\bldr\s+(x\d+),\s+\[(x\d+),\s+#(\d+)\]", line)
            if m_ldr and m_ldr.group(2) in adrp_pages:
                ea = adrp_pages[m_ldr.group(2)] + int(m_ldr.group(3))
                sym = addr_to_name.get(ea, "")
                if sym:
                    line = f"{line}   ; @{hex(ea)} {sym}"
            m_bl = re.search(r"\bbl\s+([0-9a-fA-F]+)", line)
            if m_bl:
                sym = addr_to_name.get(int(m_bl.group(1), 16), "")
                if sym:
                    line = f"{line}   ; {sym}"
            if ";" in line or "adrp" in line or "mov" in line and "w" in line:
                out.append("  " + line.strip())


def main():
    out = []
    env = UnityPy.load("input_data/data.unity3d")
    inspect_resources_map(env, out)
    inspect_audioclips(env, out)
    inspect_textures_and_sprites(env, out, Path("inspect_out/previews"))
    inspect_scene_characters_and_buildings(env, out)
    inspect_il2cpp_methods(out)
    text = "\n".join(out)
    Path("inspect_out/deep_inspect.txt").write_text(text, encoding="utf-8")
    print(f"Wrote inspect_out/deep_inspect.txt ({len(text)} bytes, {len(out)} lines)")


if __name__ == "__main__":
    main()
