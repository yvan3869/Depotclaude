"""Mesures des videos de reference du proprietaire (data/vie/references) : `python -m pilot.refs --data /data`.

Deux passes, chacune sur les seules videos pas encore mesurees :
1. ffmpeg, sans GPU : duree, format, plans, mouvement, lumiere, son -> mesures.json ;
2. cadrage : huit images par video, questions fermees (oui/non) au modele de vision du controleur, sur un pod loue le temps
   du lot et supprime a la fin -> mesures_cadrage.json. Seuls des nombres sont gardes ; les images tirees sont effacees.
Personne ne regarde les videos : l'assistant et l'agent du proprietaire ne lisent que ces nombres."""
import argparse
import json
import re
import signal
import statistics as st
import subprocess
import tempfile
import time
from pathlib import Path

EXT = ("mp4", "mov", "webm", "mkv", "m4v")
Q = {"gros_plan": "her face fills most of the frame (close-up)", "buste": "she is framed from the chest or the waist up",
     "en_pied": "her whole body is visible, from head to feet", "regard": "she is looking straight at the camera",
     "selfie": "she is holding the camera or phone herself, at arm's length", "miroir": "she is filming herself in a mirror",
     "debout": "she is standing", "assise": "she is sitting", "allongee": "she is lying down", "de_dos": "she is seen from behind",
     "interieur": "she is indoors", "lit": "she is on a bed", "plongee": "the camera looks down at her from above",
     "contre_plongee": "the camera looks up at her from below", "jour": "the scene is lit by natural daylight", "seule": "she is alone in the image"}
N = 8


def log(m):
    print(time.strftime("%H:%M:%S"), m, flush=True)


def _lire(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def mesurer(f):
    p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)], capture_output=True, text=True, timeout=120).stdout)
    v = next(s for s in p["streams"] if s["codec_type"] == "video")
    au = [s for s in p["streams"] if s["codec_type"] == "audio"]
    d = float(p["format"]["duration"])
    a, b = v["r_frame_rate"].split("/")
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-an", "-vf", "scale=320:-2,fps=6,signalstats,select='gte(scene,0)',metadata=print:file=-", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=900).stdout
    sc = [float(x) for x in re.findall(r"scene_score=([\d.]+)", r)]
    y = [float(x) for x in re.findall(r"YAVG=([\d.]+)", r)] or [0]
    sat = [float(x) for x in re.findall(r"SATAVG=([\d.]+)", r)] or [0]
    cuts = [i / 6 for i, s in enumerate(sc) if s > 0.30]
    bornes = [0] + cuts + [d]
    plans = [round(bornes[i + 1] - bornes[i], 1) for i in range(len(bornes) - 1) if bornes[i + 1] - bornes[i] > 0.3] or [round(d, 1)]
    calme = [s for s in sc if s <= 0.30]
    vol = ""
    if au:
        e = subprocess.run(["ffmpeg", "-v", "info", "-i", str(f), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=600).stderr
        m = re.search(r"mean_volume: ([-\d.]+)", e)
        vol = float(m.group(1)) if m else ""
    return {"duree_s": round(d, 1), "format": f"{v['width']}x{v['height']}", "images_par_s": round(float(a) / float(b)), "plans": len(plans),
            "plan_median_s": st.median(plans), "plan_min_s": min(plans), "plan_max_s": max(plans), "mouvement": round(1000 * st.mean(calme)) if calme else 0,
            "lumiere": round(st.mean(y)), "lumiere_ecart": round(st.pstdev(y)), "couleur": round(st.mean(sat)), "son": bool(au), "volume_db": vol}


def cadrer(refs, cfg, data):
    from . import __main__ as pm
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        lot, fichiers = [], {}
        for f in refs:
            d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, timeout=60).stdout.strip() or 0)
            for i in range(N):
                nom = f"{f.stem}_{i}.jpg"
                o = Path(tmp) / nom
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{d * (i + 0.5) / N:.2f}", "-i", str(f), "-frames:v", "1", "-vf", "scale='min(1280,iw)':-2", "-q:v", "3", str(o)],
                               capture_output=True, timeout=120)
                if o.exists() and o.stat().st_size:
                    lot.append({"image": nom, "desc": "A woman.", "perso": f.stem, "champs": Q})
                    fichiers[nom] = o
        log(f"cadrage : {len(lot)} images de {len(refs)} video(s)")
        c, res = pm.Controleur(cfg, data), {}
        try:
            c.ouvrir()
            res = c.noter(lot, fichiers, delai_min=25)
        finally:
            c.fermer()
        log(f"cadrage : cout {c.cout()}")
    for f in refs:
        rs = [r for k, r in res.items() if k.startswith(f.stem + "_")]
        ch = [r["champs"] for r in rs if r.get("champs")]
        tv = [r["taille_visage"] for r in rs if "taille_visage" in r]
        if ch:
            out[f.name] = {"images": len(rs), "lues": len(ch), **{k: round(sum(1 for x in ch if x.get(k, 0) > 0.5) / max(1, len(ch)), 2) for k in Q},
                           "visage_vu": len(tv), "taille_visage": round(st.median(tv), 2) if tv else None,
                           "personnes": st.median([r["people"] for r in rs if r.get("people", -1) >= 0] or [-1])}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/data")
    ap.add_argument("--config", default=str(Path(__file__).resolve().parents[2] / "persona" / "production.yaml"))
    ap.add_argument("--sans-gpu", action="store_true")
    a = ap.parse_args()

    def _arret(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _arret)
    data = Path(a.data)
    d = data / "vie" / "references"
    refs = sorted(p for p in d.glob("ref_*.*") if p.suffix[1:] in EXT)
    m = _lire(d / "mesures.json")
    for f in [x for x in refs if x.name not in m]:
        try:
            m[f.name] = mesurer(f)
            log(f"{f.name} : mesuree")
        except Exception as e:  # une video illisible n'arrete pas les autres
            m[f.name] = {"erreur": type(e).__name__}
            log(f"{f.name} : illisible ({type(e).__name__})")
        (d / "mesures.json").write_text(json.dumps({k: v for k, v in m.items() if (d / k).exists()}, indent=1), encoding="utf-8")
    c = _lire(d / "mesures_cadrage.json")
    reste = [x for x in refs if x.name not in c and "erreur" not in m.get(x.name, {})][:12]
    if reste and not a.sans_gpu:
        from . import __main__ as pm
        c |= cadrer(reste, pm.load_config(argparse.Namespace(config=a.config, data=str(data))), data)
        for x in reste:  # une video sans reponse n'est pas retentee sans fin
            c.setdefault(x.name, {"images": 0, "lues": 0})
        (d / "mesures_cadrage.json").write_text(json.dumps({k: v for k, v in c.items() if (d / k).exists()}, indent=1), encoding="utf-8")
    log("rapport : mesures des videos de reference terminees")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
