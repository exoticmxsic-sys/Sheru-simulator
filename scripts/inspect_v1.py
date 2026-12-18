#!/usr/bin/env python3
"""Quick 35s probe: dump level0[1298] AdsManager fields, level0 YouTube/Links MBs, resources.assets[24199] settings, all resources.assets AudioClips, and Mansion sign children/meshes."""

from pathlib import Path
import UnityPy


def main():
    out_dir = Path("inspect_v1_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []

    env_d = UnityPy.load("v1_data/data.unity3d")
    ggm = env_d.file.files.get("globalgamemanagers")
    if ggm:
        for pid, o in ggm.objects.items():
            if o.type.name == "PlayerSettings":
                raw = o.get_raw_data()
                out.append(f"PlayerSettings pid={pid} len={len(raw)} buildNumber={raw.find(b'Sheru')} raw_strings_sample={[s.decode('ascii','ignore') for s in __import__('re').findall(rb'[A-Za-z0-9_. -]{4,60}', raw)[:25]]}")
                # Find m_SplashScreenBackgroundColor (near end or check raw)
                try:
                    d = o.read()
                    out.append("  PlayerSettings attrs: " + str({k: getattr(d, k, None) for k in dir(d) if 'splash' in k.lower() or 'product' in k.lower() or 'company' in k.lower()}))
                except Exception as e:
                    out.append(f"  PS read err: {e}")

    l0 = env_d.file.files.get("level0")
    if l0:
        out.append("\n=== LEVEL0[1298] ADS MANAGER & LINK MONOBEHAVIOURS ===")
        for pid, o in l0.objects.items():
            if o.type.name == "MonoBehaviour":
                try:
                    tt = o.read_typetree()
                    s = str(tt)
                    if pid == 1298 or any(k in s.lower() for k in ("ca-app-pub", "youtube", "skorax", "shubhamm", "privacy", "t.me", "instagram", "play.google", "adunit", "appopen", "rewarded")):
                        out.append(f"  L0 MB[{pid}] tt={tt}")
                except Exception:
                    raw = o.get_raw_data()
                    if b"ca-app-pub" in raw or b"http" in raw or b"Skorax" in raw:
                        out.append(f"  L0 MB[{pid}] RAW hits={__import__('re').findall(rb'[ -~]{5,120}', raw)}")

    env_dp = UnityPy.load("v1_data/datapack.unity3d")
    res_f = env_dp.file.files.get("resources.assets")
    sa1 = env_dp.file.files.get("sharedassets1.assets")
    l1 = env_dp.file.files.get("level1")

    if res_f:
        out.append("\n=== RESOURCES.ASSETS[24199] & LINK/AD MBs ===")
        for pid, o in res_f.objects.items():
            if o.type.name == "MonoBehaviour":
                try:
                    raw = o.get_raw_data()
                    if pid == 24199 or b"ca-app-pub" in raw or b"http" in raw or b"Skorax" in raw:
                        try:
                            out.append(f"  res[{pid}] tt={o.read_typetree()}")
                        except Exception:
                            out.append(f"  res[{pid}] raw_strings={__import__('re').findall(rb'[ -~]{5,100}', raw)}")
                except Exception:
                    pass
        res_acs = []
        for pid, o in res_f.objects.items():
            if o.type.name == "AudioClip":
                try:
                    ac = o.read()
                    res_acs.append((pid, ac.m_Name, round(ac.m_Length, 2), ac.m_Channels, ac.m_Frequency))
                except Exception:
                    pass
        out.append(f"\n=== ALL {len(res_acs)} RESOURCES.ASSETS AUDIOCLIPS ===")
        for item in sorted(res_acs, key=lambda x: x[1].lower()):
            out.append(f"  res[{item[0]}] {item[1]!r} len={item[2]}s ch={item[3]} hz={item[4]}")

    if l1:
        gos = {pid: o.read() for pid, o in l1.objects.items() if o.type.name == "GameObject"}
        tfs = {pid: o.read() for pid, o in l1.objects.items() if o.type.name in ("Transform", "RectTransform")}
        out.append("\n=== MANSION CHILDREN WITH 'SIGN/NAME/TEXT/BANNER/BOARD/LION/GATE' ===")
        q = [17041]
        seen = set()
        g2t = {getattr(getattr(t, "m_GameObject", None), "path_id", 0): pid for pid, t in tfs.items()}
        while q:
            gid = q.pop(0)
            if gid in seen or gid not in gos: continue
            seen.add(gid)
            g = gos[gid]
            nm = g.m_Name
            if any(w in nm.lower() for w in ("sign", "name", "text", "board", "banner", "logo", "title", "gate", "front", "sheru", "wall")):
                out.append(f"  Mansion child GO[{gid}] {nm!r} lp={getattr(tfs.get(g2t.get(gid,0)), 'm_LocalPosition', None)}")
            tfo = tfs.get(g2t.get(gid, 0))
            if tfo:
                for cp in getattr(tfo, "m_Children", []):
                    ctfo = tfs.get(getattr(cp, "path_id", 0))
                    if ctfo:
                        cg = getattr(getattr(ctfo, "m_GameObject", None), "path_id", 0)
                        if cg: q.append(cg)

        out.append("\n=== L1 MONOBEHAVIOURS WITH AD/URL/AUDIO FIELDS ===")
        for pid, o in l1.objects.items():
            if o.type.name == "MonoBehaviour":
                try:
                    raw = o.get_raw_data()
                    if b"ca-app-pub" in raw or b"http" in raw or b"Skorax" in raw or b"youtube" in raw.lower():
                        out.append(f"  L1 MB[{pid}] strings={__import__('re').findall(rb'[ -~]{5,120}', raw)[:20]}")
                except Exception:
                    pass

    (out_dir / "b7_probe.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote b7_probe.txt ({len(out)} lines)")


if __name__ == "__main__":
    main()
