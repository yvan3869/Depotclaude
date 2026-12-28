"""Courts : petites sequences video simples, hors du format en cinq temps. Une fiche = un personnage, une image de depart
(le lieu, la situation, la pose : une description), puis un a trois clips de 5 s qui se suivent sans coupe, avec les LoRA
choisies. La fiche est ecrite par le proprietaire ou par son agent (telecommande) ; le studio fabrique et range.

Donnees : data/courts/<id>/ (fiche.json, job.json, log.txt, media/). Les textes d'une fiche sont l'affaire du proprietaire
et de son agent : l'assistant ne les lit pas (la telecommande n'affiche que des faits neutres)."""
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

CLIPS_MAX, LORAS_MAX, EPREUVES_MAX = 3, 4, 8


def _c(x, n):
    return str(x or "").strip()[:n]


class Courts:
    def __init__(self, data, repo, studio, atelier):
        self.d, self.repo, self.studio, self.at = data / "courts", repo, studio, atelier
        self.verrou = threading.Lock()
        self.prevenir = None  # depot d'un message dans la boite (branche par triage.py)

    def _dir(self, cid):
        if not re.fullmatch(r"k\d{4}", str(cid)):
            raise ValueError("identifiant invalide")
        d = self.d / str(cid)
        if not d.is_dir():
            raise FileNotFoundError(cid)
        return d

    def _lire(self, d):
        return json.loads((d / "fiche.json").read_text(encoding="utf-8"))

    def _ecrire(self, d, f):
        (d / "fiche.json").write_text(json.dumps(f, ensure_ascii=False, indent=1), encoding="utf-8")

    # --- lancer -------------------------------------------------------------------------------------------------
    def lancer(self, b):
        """Fiche : {personnage, titre, image, clips: [mouvement, ...], loras: ["nom:force", ...], adultes, hd, force, par}."""
        src = None
        if b.get("depart"):  # animer une epreuve : "k0007/2" = la deuxieme image du court k0007 ; personnage et image viennent de sa fiche
            mb = re.fullmatch(r"([a-z0-9_]{1,40})/(c_\d{1,4}_\d{1,3})", _c(b.get("depart"), 60))
            if mb:  # une image deja faite de la bibliotheque d'un personnage du casting (ses planches) : "luz/c_131_03"
                self.at.perso(mb.group(1))
                src = Path("personnages") / mb.group(1) / f"{mb.group(2)}.png"
                if not (self.d.parent / src).is_file():
                    raise ValueError(f"« depart » : l'image {mb.group(0)} n'existe pas")
                b = {**b, "personnage": mb.group(1), "libre": None, "image": "photo of her", "epreuves": 0}
            m = None if mb else re.fullmatch(r"(k\d{4})/(\d)", _c(b.get("depart"), 12))
            if mb:
                pass
            elif not m:
                raise ValueError("« depart » : une épreuve (exemple : k0007/2) ou une image de la bibliothèque d'un personnage (exemple : luz/c_131_03)")
            if m:
              fs = self._lire(self._dir(m.group(1)))
              src = Path("courts") / m.group(1) / "media" / f"{m.group(1)}_e{m.group(2)}.png"
              if not fs.get("epreuves") or not (self.d.parent / src).is_file():
                  raise ValueError(f"« depart » : l'épreuve {m.group(0)} n'existe pas")
              b = {**b, "personnage": fs.get("personnage"), "libre": fs.get("libre"), "image": fs.get("image"), "adultes": fs.get("adultes"),
                   "force": fs.get("force"), "epreuves": 0}
        refs, mouv = [], None
        if b.get("refs"):  # MiniMax H3 « par references » : le personnage vient d'images de sa bibliotheque (9 au plus), la scene est decrite par « image »
            for x in (b.get("refs") if isinstance(b.get("refs"), list) else [])[:9]:
                mr = re.fullmatch(r"([a-z0-9_]{1,40})/(c_\d{1,4}_\d{1,3})", _c(x, 60))
                if not mr or (refs and mr.group(1) != refs[0].parts[1]) or not (self.d.parent / "personnages" / mr.group(1) / f"{mr.group(2)}.png").is_file():
                    raise ValueError(f"« refs » : images de la bibliothèque d'un seul personnage (exemple : luz/c_131_03) ; refusé : {_c(x, 60)}")
                refs.append(Path("personnages") / mr.group(1) / f"{mr.group(2)}.png")
            if not refs or src:
                raise ValueError("« refs » : une à neuf images, et pas de « depart » en même temps")
            if b.get("mouvement"):  # video modele du mouvement : un clip fabrique par le studio lui-meme (un court termine), jamais une video venue d'ailleurs
                mm = re.fullmatch(r"k\d{4}|mouv_\d{3}", _c(b.get("mouvement"), 8))
                mouv = mm and next(iter(sorted((self.d / "mouvements").glob(f"{mm.group(0)}.*") if mm.group(0)[0] == "m" else (self.d / mm.group(0) / "media").glob(f"{mm.group(0)}_c*.mp4"))), None)
                if not mouv:
                    raise ValueError("« mouvement » : un court terminé du studio (exemple : k0015) ou une vidéo de mouvement déposée par le propriétaire (exemple : mouv_001)")
            b = {**b, "personnage": refs[0].parts[1], "libre": None, "moteur": "h3", "epreuves": 0}
        try:
            n_ep = max(0, min(int(b.get("epreuves") or 0), EPREUVES_MAX))
        except (TypeError, ValueError):
            n_ep = 0
        libre = b.get("libre") if isinstance(b.get("libre"), dict) else None
        if libre:  # personnage d'un jour, hors casting : invente, adulte, decrit par la fiche ; pas de LoRA, il change d'un court a l'autre
            try:
                age = int(libre.get("age") or 0)
            except (TypeError, ValueError):
                age = 0
            desc = _c(libre.get("description"), 500).strip(" ,.")
            if not 21 <= age <= 70 or not desc:
                raise ValueError("personnage libre : « age » (21 ans au moins) et « description » (son physique, en anglais) sont obligatoires")
            nom = re.sub(r"[^a-z0-9_]", "", _c(libre.get("nom"), 30).lower()) or "libre"
            p = {"slug": f"libre_{nom}", "nom": nom}
        else:
            p = self.at.perso(_c(b.get("personnage"), 40))
        image = _c(b.get("image"), 900).strip(" ,.")
        clips = [x for x in (_c(y, 400) for y in b.get("clips") or []) if x][:CLIPS_MAX]
        moteur = "h3" if _c(b.get("moteur"), 10) == "h3" else "wan"
        if moteur == "h3":  # MiniMax H3 (essai) : un seul clip avec son, 5 s par mouvement, depuis une epreuve ; modele pose sur le disque temporaire du pod
            if not src and not refs:
                raise ValueError("MiniMax H3 : il anime une image existante. Choisir une épreuve (« Animer ») ou une image de la bibliothèque du personnage")
            clips = clips[:3]  # 15 s : la limite de ce que le modele a appris (124 a 362 images)
        if n_ep:
            clips = []
        if not image or not (clips or n_ep):
            raise ValueError("il faut une description d'image (« image ») et au moins un mouvement (« clips »), ou un nombre d'« epreuves »")
        loras = [x for x in (_c(y, 80) for y in b.get("loras") or []) if re.fullmatch(r"[a-z0-9_]+(:\d(\.\d+)?)?", x)][:LORAS_MAX]
        if len(loras) != len([y for y in b.get("loras") or [] if str(y).strip()][:LORAS_MAX]):
            raise ValueError("LoRA : « nom_court » ou « nom_court:force » (exemple : ma_lora:0.6), quatre au plus")
        if self.studio.running():
            raise ValueError("un calcul est déjà en cours : attendre sa fin, puis relancer")
        if not self.studio.can_run():
            raise ValueError("clé RunPod absente : lancement impossible")
        with self.verrou:
            self.d.mkdir(parents=True, exist_ok=True)
            cid = f"k{max([int(x.name[1:]) for x in self.d.glob('k[0-9][0-9][0-9][0-9]')] or [0]) + 1:04d}"
            d = self.d / cid
            (d / "media").mkdir(parents=True)
        lp = [({"name": n, "strength": float(f)} if f else n) for n, _, f in (x.partition(":") for x in loras)]
        char = ({"name": p["nom"], "zimage_prefix": f"a {age} year old adult {'man' if libre.get('genre') == 'homme' else 'woman'}, {desc}, ",
                 "lora_still_zimage": "", "lora_still_zimage_strength": 1.0, "zimage_tattoos": "", "zimage_body": ""} if libre else self.at.char_override(p))
        if b.get("force") and not libre:
            char["lora_still_zimage_strength"] = max(0.5, min(float(b["force"]), 2.0))
        shots = [{"name": f"e{i + 1}", "still": image + (", nsfw" if b.get("adultes") else ""), "loras": lp, "same_seed": True,
                  "seed": (int(b.get("seed") or int(time.time()) % 100000) + 7919 * i) % 1000000} for i in range(n_ep)]
        for i, m in enumerate(clips):
            sh = {"name": f"c{i + 1}", "motion": m, "loras": lp, "seed": int(b.get("seed") or int(time.time()) % 100000)}
            if i == 0 and src:
                sh["image"] = str(src)
            if i == 0:
                sh["still"] = image + (", nsfw" if b.get("adultes") else "")
            else:
                sh["suite_de"] = f"c{i}"
            shots.append(sh)
        job = {"name": cid, "character": char,
               "defaults": {"still_size": [720, 1280], "clip_size": [720, 1280] if b.get("hd") else [480, 832], "mode": "natural", "smooth": True,
                            "grain": True, "same_seed": True, "loras": []},
               "shots": shots}
        (d / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
        son = _c(b.get("son"), 300)
        joints = []
        if moteur == "h3" and refs:
            for i, r in enumerate(refs):
                shutil.copy(self.d.parent / r, d / "media" / f"{cid}_r{i + 1}.png")
                joints.append(d / "media" / f"{cid}_r{i + 1}.png")
            if mouv:
                # mise au format attendu par le modele : 24 images par seconde, 15 s au plus, sans son, grand cote de 832 points
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mouv), "-t", "15", "-an", "-r", "24", "-vf", "scale=832:832:force_original_aspect_ratio=decrease:force_divisible_by=2",
                                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(d / f"{cid}_mouvement.mp4")], check=True, timeout=300)
                joints.append(d / f"{cid}_mouvement.mp4")
            large = _c(b.get("format"), 10) == "large"
            qui = "The person from " + (" and ".join(f"<Picture {i + 1}>" for i in range(len(refs))) if len(refs) < 3 else ", ".join(f"<Picture {i + 1}>" for i in range(len(refs) - 1)) + f" and <Picture {len(refs)}>")
            texte = (f"{qui}, {image}" + (", nsfw" if b.get("adultes") else "") + "."
                     + (" The person performs the same body movement, with the same timing, as the person in <Video 1>." if mouv else "")
                     + "\n\nTimeline:\n" + "\n".join(f"[{5 * i}s-{5 * i + 5}s] {m}" for i, m in enumerate(clips))
                     + f"\n\nAudio: {son or 'natural ambience of the place, no music'}")
            (d / "essais.json").write_text(json.dumps([{"nom": f"{cid}_c1", "refs": [x.name for x in joints if x.suffix == ".png"], "prompt": texte,
                                                        "largeur": 832 if large else 480, "hauteur": 480 if large else 832, "secondes": 5 * len(clips),
                                                        "ref_taille": "max" if b.get("fidele") else "match", "turbo": bool(b.get("rapide")),
                                                        "graine": int(b.get("seed") or int(time.time()) % 100000)}
                                                       | ({"ref_video": f"{cid}_mouvement.mp4"} if mouv else {})], ensure_ascii=False), encoding="utf-8")
        elif moteur == "h3":
            shutil.copy(self.d.parent / src, d / "media" / f"{cid}_c1.png")
            import struct
            pw, ph = struct.unpack(">II", (d / "media" / f"{cid}_c1.png").read_bytes()[16:24])  # le clip garde les proportions de l'image de depart, pour environ 0,4 million de points
            lw = max(256, min(round((399360 * pw / ph) ** 0.5 / 32) * 32, 1024))
            lh = max(256, min(round(399360 / lw / 32) * 32, 1024))
            texte = ("Natural smartphone video. The person from <Picture 1>, same place, same light.\n\nTimeline:\n"
                     + "\n".join(f"[{5 * i}s-{5 * i + 5}s] {m}" for i, m in enumerate(clips))
                     + f"\n\nAudio: {son or 'natural ambience of the place, no music'}")
            (d / "essais.json").write_text(json.dumps([{"nom": f"{cid}_c1", "image": f"{cid}_c1.png", "prompt": texte, "largeur": lw, "hauteur": lh, "secondes": 5 * len(clips),
                                                        "turbo": not b.get("lent"), "graine": int(b.get("seed") or int(time.time()) % 100000)}], ensure_ascii=False), encoding="utf-8")
        self._ecrire(d, {"id": cid, "date": time.strftime("%d/%m/%Y %H:%M"), "t": int(time.time()), "personnage": p["slug"], "libre": {"nom": p["nom"], "age": age, "description": desc, "genre": libre.get("genre") or "femme"} if libre else None, "titre": _c(b.get("titre"), 80),
                         "image": image, "clips": clips, "epreuves": n_ep, "depart_de": _c(b.get("depart"), 60) if src else "", "moteur": moteur, "son": son if moteur == "h3" else "", "refs": [f"{x.parts[1]}/{x.stem}" for x in refs], "mouvement": _c(b.get("mouvement"), 8) if mouv else "", "format": "large" if _c(b.get("format"), 10) == "large" else "", "loras": [] if moteur == "h3" else loras, "adultes": bool(b.get("adultes")), "hd": bool(b.get("hd")),
                         "force": char["lora_still_zimage_strength"], "par": _c(b.get("par"), 20) or "proprietaire", "note": 0, "garde": False, "avis": ""})
        cmd = [sys.executable, "-m", "pilot", "run", str(d / "job.json"), "--data", str(self.d.parent), "--out", str(d / "media")] + (["--stills-only"] if n_ep else [])
        if moteur == "h3":
            cmd = [sys.executable, "-m", "pilot", "labo", str(self.repo / "tools" / "labo" / "h3_essai.sh"), "--out", str(d / "media"), "--disque", "100", "--delai", "40",
                   "--cartes", "NVIDIA RTX PRO 5000 Blackwell,NVIDIA RTX PRO 4500 Blackwell,NVIDIA GeForce RTX 5090",
                   "--fichier", str(d / "essais.json")] + [y for x in (joints or [d / "media" / f"{cid}_c1.png"]) for y in ("--fichier", str(x))]
        self.studio.proc = subprocess.Popen(cmd, cwd=str(self.repo / "server"), stdout=open(d / "log.txt", "w"), stderr=subprocess.STDOUT)
        self.studio.poser(f"Court {cid}")
        if _c(b.get("par"), 20) == "bot" and self.prevenir:  # l'agent n'attend pas devant le calcul : il est prevenu (et sonne) a la fin
            def fin(proc=self.studio.proc):
                try:
                    proc.wait()
                    e = self._etat(d, self._lire(d))
                    quoi = f"epreuves, {len(e['images'])} image(s) sur {n_ep}" if n_ep else f"{len(e['clips_faits'])} clip(s) sur {len(clips)}"
                    self.prevenir({"de": "assistant", "pour": "bot", "sujet": f"{cid} : calcul fini (message automatique)",
                                   "texte": f"{cid} : {e['etat']} ({quoi}). Regarde le resultat : python3 tools/girls_ai_bot.py courts {cid} . Puis montre-le au proprietaire "
                                            "dans votre conversation, avec ton avis, et attends sa reponse avant toute suite. Un echec ou un defaut technique : ecris-le a l'assistant ici. Classe ce message."})
                except Exception:
                    pass
            threading.Thread(target=fin, daemon=True).start()
        return {"id": cid, "clips": len(clips), "epreuves": n_ep}

    # --- lire ---------------------------------------------------------------------------------------------------
    def _etat(self, d, f):
        try:
            log = (d / "log.txt").read_text(encoding="utf-8", errors="replace")
        except OSError:
            log = ""
        fini = "rapport :" in log
        vid = [x.name for x in sorted((d / "media").glob("*.mp4")) if x.name != "sequence.mp4"]
        if fini and len(vid) > 1 and not (d / "media" / "sequence.mp4").exists():  # les clips bout a bout, une fois
            try:
                (d / "media" / "liste.txt").write_text("".join(f"file '{x}'\n" for x in vid), encoding="utf-8")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "liste.txt", "-c:v", "libx264", "-crf", "18",
                                "-pix_fmt", "yuv420p", "-an", "sequence.mp4"], cwd=str(d / "media"), timeout=120, check=True)
            except (OSError, subprocess.SubprocessError):
                (d / "media" / "sequence.mp4").unlink(missing_ok=True)
        m = re.search(r'"cost_usd": ([0-9.]+)', log)
        ep = [x.name for x in sorted((d / "media").glob("*_e[0-9].png"))] if f.get("epreuves") else []
        return {"images": ep, "etat": "terminé" if fini and (vid or ep) else "échec" if fini or "ARRET" in log else "en cours" if self.studio.running() else "interrompu",
                "depart": next((x.name for x in sorted((d / "media").glob("*.png"))), ""), "clips_faits": vid,
                "sequence": "sequence.mp4" if (d / "media" / "sequence.mp4").exists() else (vid[0] if len(vid) == 1 else ""),
                "usd": float(m.group(1)) if m else 0, "suivi": [l[:160] for l in log.strip().splitlines()[-3:] if "token" not in l.lower()]}

    def liste(self, textes=True):
        out = []
        for d in sorted(self.d.glob("k[0-9][0-9][0-9][0-9]"), reverse=True)[:80] if self.d.is_dir() else []:
            try:
                f = self._lire(d)
            except (OSError, ValueError):
                continue
            if not textes:  # telecommande et assistant : faits neutres, aucun texte de la fiche
                f = {k: f.get(k) for k in ("id", "date", "personnage", "adultes", "hd", "force", "par", "note", "garde", "epreuves", "depart_de", "moteur", "mouvement")} | {"refs": len(f.get("refs") or [])} | {"libre": bool(f.get("libre"))} | {"clips": len(f.get("clips") or []), "loras": len(f.get("loras") or [])}
            out.append(f | self._etat(d, f))
        return out

    def noter(self, b):
        d = self._dir(b.get("id"))
        f = self._lire(d)
        if "note" in b:
            f["note"] = max(0, min(int(b["note"] or 0), 5))
        if "garde" in b:
            f["garde"] = bool(b["garde"])
        if "avis" in b:
            f["avis"] = _c(b["avis"], 600)
        self._ecrire(d, f)
        return {"ok": True}

    def fichier(self, chemin):
        cid, _, nom = chemin.partition("/")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}\.(png|mp4|jpg)", nom):
            raise ValueError("nom invalide")
        p = self._dir(cid) / "media" / nom
        if nom == "planche.jpg" and not p.is_file():  # le deroule de la sequence en douze images, pour l'agent (il lit des images, pas des videos)
            src = next((x for x in (p.with_name("sequence.mp4"), *sorted(p.parent.glob("*.mp4"))) if x.is_file()), None)
            if src:
                try:
                    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                                             capture_output=True, text=True, timeout=30).stdout.strip() or 0)
                    cmd = ["ffmpeg", "-v", "error", "-y"]
                    for i in range(12):
                        cmd += ["-ss", f"{d * (i + 0.5) / 12:.2f}", "-i", str(src)]
                    cmd += ["-filter_complex", "".join(f"[{i}:v]scale=-2:480[v{i}];" for i in range(12))
                            + "".join(f"[v{4 * r}][v{4 * r + 1}][v{4 * r + 2}][v{4 * r + 3}]hstack=inputs=4[r{r}];" for r in range(3)) + "[r0][r1][r2]vstack=inputs=3",
                            "-frames:v", "1", "-q:v", "5", str(p)]
                    subprocess.run(cmd, capture_output=True, timeout=120)
                except (OSError, ValueError, subprocess.SubprocessError):
                    pass
        if not p.is_file():
            raise FileNotFoundError(nom)
        return p

    # --- routes -------------------------------------------------------------------------------------------------
    def mouvements(self):
        d = self.d / "mouvements"
        return [{"nom": x.stem, "mo": round(x.stat().st_size / 2**20, 1)} for x in sorted(d.glob("mouv_*.*"))] if d.is_dir() else []

    def get(self, path, q):
        if path == "/api/c/etat":
            ps = [{"slug": k, "nom": v.get("nom") or k} for k, v in self.at.persos().items()]
            return {"courts": self.liste(), "personnages": ps, "occupe": self.studio.running(), "can_run": self.studio.can_run(), "clips_max": CLIPS_MAX, "epreuves_max": EPREUVES_MAX, "mouvements": self.mouvements()}
        if path == "/api/c/faits":
            return {"courts": self.liste(textes=False), "occupe": self.studio.running(), "mouvements": self.mouvements()}
        return None

    def post(self, path, b):
        f = {"/api/c/lancer": self.lancer, "/api/c/noter": self.noter}.get(path)
        return f(b) if f else None
