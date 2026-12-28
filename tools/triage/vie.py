"""Espace « Vie » : le cerveau d'un personnage (docs/cerveau-personnage.md). Fiche de vie, journal, cartes, ecrivain.

Deux familles de routes :
- /api/v/etat et les ecritures : fiche de vie et journal publics, et seulement des comptes pour le reste ;
- /api/v/prive : la consigne de l'ecrivain, le texte des cartes, le volet et le journal intimes, les scenes. Ces
  textes appartiennent au proprietaire : l'assistant n'appelle jamais cette route.
Le calcul (python -m pilot vie) tourne sur un pod a lui, supprime a la fin, annonce dans la file comme les autres.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import date as Date

REF_EXT, REF_MAX = ("mp4", "mov", "webm", "mkv", "m4v"), 600 * 2**20
CATEGORIES = ("pose", "acte", "tenue", "situation", "lieu", "autre")


def _c(x, n):
    return str(x or "").strip()[:n]


class Vie:
    def __init__(self, data, repo, studio, atelier):
        self.data, self.repo, self.studio, self.at = data, repo, studio, atelier
        self.commun = data / "vie"
        self.log = self.commun / "run.log"
        self.proc = None
        srv = str(repo / "server")
        if srv not in sys.path:
            sys.path.insert(0, srv)
        threading.Thread(target=self._veille_mesures, daemon=True).start()

    # --- mesures des videos de reference : lancees toutes seules apres un depot ------------------------------------
    def _veille_mesures(self):
        """Quand des videos de reference n'ont pas leurs mesures, que le dernier depot date de quatre minutes et que rien ne
        tourne : lance `pilot.refs` (ffmpeg, puis cadrage par le modele de vision sur un pod loue le temps du lot, environ
        0,10 $). Deux essais par video au plus. A la fin, un mot dans la boite pour l'agent."""
        d, en_cours = self.commun / "references", None
        while True:
            time.sleep(60)
            try:
                if en_cours:
                    if en_cours[0].poll() is None:
                        continue
                    faites = [n for n in en_cours[1] if n in self._lire("references/mesures_cadrage.json", {})]
                    en_cours = None
                    if faites:
                        self.boite_dire({"de": "assistant", "pour": "bot", "sujet": "Videos modeles mesurees (message automatique)",
                                         "texte": f"{len(faites)} nouvelle(s) video(s) modele(s) mesuree(s) : {', '.join(faites)}. Commande refs pour les chemins, le deroule en images et les mesures."})
                    continue
                refs = [r["nom"] for r in self.refs()]
                cad, essais = self._lire("references/mesures_cadrage.json", {}), self._lire("references/mesures_essais.json", {})
                manque = [n for n in refs if n not in cad and essais.get(n, 0) < 2]
                if not manque or self.studio.running() or not self.studio.can_run():
                    continue
                if max(p.stat().st_mtime for p in d.iterdir() if p.name.startswith(("ref_", "envoi_"))) > time.time() - 240:
                    continue  # un depot est peut-etre encore en cours : attendre que le proprietaire ait fini
                for n in manque:
                    essais[n] = essais.get(n, 0) + 1
                self._ecrire("references/mesures_essais.json", essais)
                proc = subprocess.Popen([sys.executable, "-m", "pilot.refs", "--data", str(self.data)], cwd=str(self.repo / "server"),
                                        stdout=open(self.commun / "mesures.log", "w"), stderr=subprocess.STDOUT)
                self.studio.proc = proc
                self.studio.poser("Mesures des vidéos modèles")
                en_cours = (proc, manque)
            except Exception:  # la veille ne doit jamais tomber
                en_cours = None

    def _cv(self, slug):
        from pilot import cerveau
        return cerveau.Cerveau(self.data, str(slug or ""))

    def _lire(self, nom, defaut):
        try:
            return json.loads((self.commun / nom).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return defaut

    def _ecrire(self, nom, d):
        self.commun.mkdir(parents=True, exist_ok=True)
        (self.commun / nom).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")

    def en_cours(self):
        return self.proc is not None and self.proc.poll() is None

    def personnages(self):
        out = []
        for p in sorted((self.data / "personnages").glob("*.json")):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                out.append({"slug": p.stem, "nom": _c(d.get("nom"), 60) or p.stem, "statut": _c(d.get("statut"), 20)})
            except (OSError, ValueError):
                pass
        return out

    # --- lecture publique -----------------------------------------------------------------------------------
    def etat(self, slug):
        from pilot import cerveau, plume
        ps = self.personnages()
        slug = slug if any(p["slug"] == slug for p in ps) else (ps[0]["slug"] if ps else "")
        e, cartes = self._lire("ecrivain.json", {}), self._lire("cartes.json", [])
        out = {"personnages": ps, "slug": slug, "en_cours": self.en_cours(), "occupe": self.studio.running(),
               "champs": {"socle": cerveau.SOCLE, "vie": cerveau.VIE}, "categories": CATEGORIES, "niveau_max": cerveau.NIVEAU_MAX, "references": self.refs(),
               "plume": {"modele": self._lire("plume.json", {}).get("modele") or plume.MODELE,
                         "claude": bool(self._lire("plume.json", {}).get("claude", "opus")) and plume.PlumeClaude(self.data).vivant()},
               "ecrivain": {"modele": bool(_c(e.get("modele"), 200)), "consigne": len(str(e.get("consigne") or ""))},
               "cartes": {str(n): sum(1 for c in cartes if isinstance(c, dict) and c.get("niveau") == n) for n in range(1, cerveau.NIVEAU_MAX + 1)}}
        out["boite"] = sum(1 for x in self._lire("boite.json", []) if x.get("pour") == "proprietaire" and not x.get("clos"))
        try:
            out["suivi"] = [l for l in self.log.read_text(encoding="utf-8").splitlines() if " vie : " in l or " plume : " in l or "ARRET" in l][-12:]
        except OSError:
            out["suivi"] = []
        if slug:
            c = self._cv(slug)
            d = c.d / "intime"
            out |= {"fiche": c.fiche(), "journal": c.journal()[-60:], "commandes": self.commandes(slug), "lieux": [str(x).split("|")[0].strip() for x in c.casting().get("lieux") or []],
                    "intime": {"socle": (d / "socle.txt").stat().st_size if (d / "socle.txt").exists() else 0,
                               "journal": sum(1 for _ in open(d / "journal.jsonl", encoding="utf-8")) if (d / "journal.jsonl").exists() else 0}}
        return out

    def commandes(self, slug):
        """Etat des commandes de script d'un personnage. Une commande est livree quand un script depose a la Production
        la nomme dans sa note (« commande <id> ») : c'est ainsi que le scenariste repond."""
        out, deps = {}, None
        for f in sorted((self.commun / "commandes").glob(f"{slug}_*.json")):
            try:
                c = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if c.get("etat") == "a_ecrire":
                if deps is None:
                    try:
                        deps = [(str(x.get("note") or ""), x.get("fichier"), x.get("projet") or "", x.get("erreur") or "") for x in self.at.depots()]
                    except Exception:
                        deps = []
                for note, fichier, projet, erreur in deps:
                    if re.search(rf"commande {re.escape(f.stem)}\b", note):
                        c |= {"etat": "livree", "fichier": fichier, "projet": projet, "livree": int(time.time())}
                        try:
                            f.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
                        except OSError:
                            pass
                        break
            out[f.stem] = {"etat": c.get("etat"), "projet": c.get("projet") or ""}
            try:  # question ou refus du scenariste, a la place d'un script
                out[f.stem]["question"] = _c((self.at.dd / f"{f.stem}.question.txt").read_text(encoding="utf-8"), 800)
            except (OSError, ValueError):
                pass
        return out

    # --- videos de reference : deposees par le proprietaire, jamais ouvertes par l'assistant (mesures seulement, plus tard) ---
    def refs(self):
        d = self.commun / "references"
        return [{"nom": p.name, "mo": round(p.stat().st_size / 2**20, 1)} for p in sorted(d.glob("ref_*.*")) if p.suffix[1:] in REF_EXT] if d.is_dir() else []

    def ref_fichier(self, nom):
        """Fichier d'une video de reference, ou une image tiree d'elle par ffmpeg :
        <nom>.jpg (une image, pour l'affiche du lecteur), <nom>.bande.jpg (quatre images reparties sur la duree) ou
        <nom>.planche.jpg (douze images dans l'ordre, quatre par rangee : le deroule, pour l'agent du proprietaire)."""
        base, genre = nom, ""
        for suf, g in ((".planche.jpg", "planche"), (".bande.jpg", "bande"), (".jpg", "affiche")):
            if nom.endswith(suf):
                base, genre = nom[:-len(suf)], g
                break
        if base not in [r["nom"] for r in self.refs()]:
            raise FileNotFoundError(nom)
        src = self.commun / "references" / base
        if not genre:
            return src
        out = self.commun / "references" / "vignettes" / f"{base}.{genre}.jpg"
        if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
            return out
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(f"{out.stem}.{os.getpid()}.{threading.get_ident()}.tmp.jpg")
        try:
            try:
                d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                                         capture_output=True, text=True, timeout=30).stdout.strip() or 0)
            except ValueError:
                d = 0.0
            if genre == "affiche":
                cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{d * 0.15:.2f}", "-i", str(src), "-frames:v", "1", "-vf", "scale=-2:640", "-q:v", "4", str(tmp)]
            elif genre == "planche":
                cmd = ["ffmpeg", "-v", "error", "-y"]
                for i in range(12):
                    cmd += ["-ss", f"{d * (i + 0.5) / 12:.2f}", "-i", str(src)]
                cmd += ["-filter_complex", "".join(f"[{i}:v]scale=-2:480[v{i}];" for i in range(12))
                        + "".join(f"[v{4 * r}][v{4 * r + 1}][v{4 * r + 2}][v{4 * r + 3}]hstack=inputs=4[r{r}];" for r in range(3)) + "[r0][r1][r2]vstack=inputs=3",
                        "-frames:v", "1", "-q:v", "5", str(tmp)]
            else:
                cmd = ["ffmpeg", "-v", "error", "-y"]
                for k in (0.1, 0.35, 0.6, 0.85):
                    cmd += ["-ss", f"{d * k:.2f}", "-i", str(src)]
                cmd += ["-filter_complex", "".join(f"[{i}:v]scale=-2:320[v{i}];" for i in range(4)) + "[v0][v1][v2][v3]hstack=inputs=4",
                        "-frames:v", "1", "-q:v", "5", str(tmp)]
            subprocess.run(cmd, capture_output=True, timeout=180)
            if not tmp.exists() or not tmp.stat().st_size:
                raise FileNotFoundError(nom)
            tmp.replace(out)
        except (OSError, subprocess.SubprocessError) as e:
            raise FileNotFoundError(nom) from e
        finally:
            tmp.unlink(missing_ok=True)
        return out

    def depot(self, q, flux, n):
        """Depot d'une video de reference : le corps de la requete est le fichier. Elle recoit un nom neutre (ref_NNN)."""
        ext = str((q.get("ext") or [""])[0]).lower().lstrip(".")
        if ext not in REF_EXT:
            raise ValueError("vidéo attendue : " + ", ".join(REF_EXT))
        if not 0 < n <= REF_MAX:
            raise ValueError(f"fichier vide ou trop gros ({REF_MAX // 2**20} Mo au plus)")
        mouv = str((q.get("genre") or [""])[0]) == "mouvement"  # video modele de mouvement des Courts : fabriquee par le proprietaire, personnage invente
        pref, d = ("mouv", self.commun.parent / "courts" / "mouvements") if mouv else ("ref", self.commun / "references")
        d.mkdir(parents=True, exist_ok=True)
        ident = str((q.get("id") or [""])[0])
        if ident:  # envoi par morceaux (reseau de telephone) : chaque morceau dit sa position, un morceau renvoye remplace le sien
            if not re.fullmatch(r"[a-z0-9]{8,20}", ident):
                raise ValueError("identifiant d'envoi invalide")
            for vieux in d.glob("envoi_*.part"):
                if vieux.stat().st_mtime < time.time() - 86400:
                    vieux.unlink(missing_ok=True)
            part, pos = d / f"envoi_{ident}.part", int((q.get("pos") or ["0"])[0])
            taille = part.stat().st_size if part.exists() else 0
            if pos > taille or pos + n > REF_MAX:
                flux.read(n)
                return {"pos": taille, "repris": True}
            bloc = flux.read(n)
            if len(bloc) != n:
                raise ValueError("envoi interrompu")
            with open(part, "r+b" if part.exists() else "wb") as o:
                o.truncate(pos)
                o.seek(pos)
                o.write(bloc)
            if not (q.get("fin") or [""])[0]:
                return {"pos": pos + n}
            k = max([int(m.group(1)) for p in d.glob(f"{pref}_*.*") if (m := re.match(pref + r"_(\d+)\.", p.name))] or [0]) + 1
            part.replace(d / f"{pref}_{k:03d}.{ext}")
            return {"ref": f"{pref}_{k:03d}.{ext}"}
        k = max([int(m.group(1)) for p in d.glob(f"{pref}_*.*") if (m := re.match(pref + r"_(\d+)\.", p.name))] or [0]) + 1
        f, tmp = d / f"{pref}_{k:03d}.{ext}", d / f"{pref}_{k:03d}.tmp"
        try:
            with open(tmp, "wb") as o:
                reste = n
                while reste:
                    bloc = flux.read(min(reste, 1 << 20))
                    if not bloc:
                        raise ValueError("envoi interrompu")
                    o.write(bloc)
                    reste -= len(bloc)
            tmp.replace(f)
        finally:
            tmp.unlink(missing_ok=True)
        return {"ref": f.name}

    def ref_note(self, b):
        nom = str(b.get("nom") or "")
        if nom not in [r["nom"] for r in self.refs()]:
            raise ValueError("vidéo inconnue")
        notes = self._lire("references/notes.json", {})
        if b.get("retirer"):
            (self.commun / "references" / nom).unlink(missing_ok=True)
            for g in ("affiche", "bande"):
                (self.commun / "references" / "vignettes" / f"{nom}.{g}.jpg").unlink(missing_ok=True)
            notes.pop(nom, None)
        else:
            notes[nom] = str(b.get("note") or "")[:2000]
        self._ecrire("references/notes.json", notes)
        return {}

    # --- lecture privee : pour la page du proprietaire seulement --------------------------------------------
    def prive(self, slug):
        e = self._lire("ecrivain.json", {})
        out = {"ecrivain": {"modele": _c(e.get("modele"), 200), "quant": _c(e.get("quant"), 4), "consigne": str(e.get("consigne") or ""),
                            "max": e.get("max") or 1200, "temp": e.get("temp") or 0.9},
               "cartes": [c for c in self._lire("cartes.json", []) if isinstance(c, dict)], "ref_notes": self._lire("references/notes.json", {})}
        if slug:
            d = self._cv(slug).d / "intime"
            try:
                out["socle"] = (d / "socle.txt").read_text(encoding="utf-8")
            except OSError:
                out["socle"] = ""
            try:
                out["journal"] = [json.loads(l) for l in (d / "journal.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            except (OSError, ValueError):
                out["journal"] = []
            out["scenes"] = {p.stem: p.read_text(encoding="utf-8") for p in sorted((d / "scenes").glob("*.txt"))[-40:]} if (d / "scenes").exists() else {}
        return out

    # --- ecritures ------------------------------------------------------------------------------------------
    def fiche(self, b):
        from pilot import cerveau
        c, n = self._cv(b.get("slug")), b.get("fiche") or {}
        f = c.fiche()
        for bloc, cles in (("socle", cerveau.SOCLE), ("vie", cerveau.VIE)):
            f[bloc] = {k: _c((n.get(bloc) or {}).get(k), 1200) for k, _ in cles}
        f["garde_robes"] = {k: _c((n.get("garde_robes") or {}).get(k), 600) for k in ("jours", "achetee")}
        f["ville"], f["pays"] = _c(n.get("ville"), 80), _c(n.get("pays"), 80)
        for k in ("lat", "lon"):
            try:
                f[k] = round(float(str(n.get(k)).replace(",", ".")), 3)
            except (TypeError, ValueError):
                f.pop(k, None)
        f["imprevus"] = [_c(x, 200) for x in n.get("imprevus") or [] if _c(x, 200)][:30]
        f["fetes"] = [{"jour": x["jour"], "nom": _c(x.get("nom"), 80)} for x in n.get("fetes") or [] if isinstance(x, dict) and re.fullmatch(r"\d\d-\d\d", str(x.get("jour")))][:40]
        f["durables"] = [_c(x, 220) for x in n.get("durables") or [] if _c(x, 220)][:40]
        f["niveau_atteint"] = max(1, min(cerveau.NIVEAU_MAX, int(n.get("niveau_atteint") or 1)))
        f["palier"] = max(1, min(50, int(n.get("palier") or 5)))
        c.ecrire_fiche(f)
        return {"fiche": c.fiche()}

    def ecrivain(self, b):
        modele = _c(b.get("modele"), 200)
        if modele and not re.fullmatch(r"[\w.-]+/[\w.-]+", modele):
            raise ValueError("modèle : écrire son nom Hugging Face, sous la forme auteur/modele")
        self._ecrire("ecrivain.json", {"modele": modele, "quant": b.get("quant") if b.get("quant") in ("4bit", "8bit") else "", "consigne": str(b.get("consigne") or "")[:12000],
                                       "max": max(200, min(3000, int(b.get("max") or 1200))), "temp": max(0.1, min(1.5, float(b.get("temp") or 0.9)))})
        return {}

    def cartes(self, b):
        from pilot import cerveau
        vues, out = set(), []
        for c in b.get("cartes") or []:
            if not isinstance(c, dict) or not _c(c.get("texte"), 2000):
                continue
            n = int(c["n"]) if str(c.get("n", "")).isdigit() and int(c["n"]) not in vues else 0
            out.append({"n": n, "niveau": max(1, min(cerveau.NIVEAU_MAX, int(c.get("niveau") or 1))), "categorie": c.get("categorie") if c.get("categorie") in CATEGORIES else "autre",
                        "texte": _c(c.get("texte"), 2000), "actif": c.get("actif", True) is not False})
            vues.add(n)
        suiv = max(vues | {0}) + 1
        for c in out:  # un numero ne change jamais et n'est jamais reutilise par une autre carte de la liste
            if not c["n"]:
                c["n"], suiv = suiv, suiv + 1
        self._ecrire("cartes.json", out)
        return {"cartes": len(out)}

    def intime(self, b):
        d = self._cv(b.get("slug")).d / "intime"
        d.mkdir(parents=True, exist_ok=True)
        if "socle" in b:
            (d / "socle.txt").write_text(str(b.get("socle") or "")[:6000], encoding="utf-8")
        if isinstance(b.get("journal"), list):
            js = [{"date": _c(x.get("date"), 10), "bon": x.get("bon"), "texte": str(x.get("texte") or "")[:6000]} for x in b["journal"] if isinstance(x, dict)]
            (d / "journal.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in js), encoding="utf-8")
        return {}

    def jour(self, b):
        """Retire une journee du journal public (elle pourra etre repensee)."""
        c = self._cv(b.get("slug"))
        js = [j for j in c.journal() if j.get("date") != b.get("date")]
        (c.d / "journal.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in js), encoding="utf-8")
        return {}

    def lancer(self, b):
        c = self._cv(b.get("slug"))
        jours = max(0, min(14, int(b.get("jours") or 0)))
        generer, proposer = bool(b.get("generer")), max(0, min(8, int(b.get("proposer") or 0)))
        if proposer:
            jours, generer = 0, False
        if not jours and not generer and not proposer:
            raise ValueError("rien à lancer")
        debut = Date.fromisoformat(str(b.get("debut"))) if b.get("debut") else Date.today()
        if self.studio.running() or self.en_cours() or self.at.chaine_active():
            raise ValueError("un calcul est déjà en cours : attendre sa fin")
        if not self.studio.can_run():
            raise ValueError("clé RunPod absente : lancement impossible depuis l'interface")
        f = c.fiche()
        if jours and not generer and not (any(f["socle"].values()) and any(f["vie"].values())):
            raise ValueError("fiche de vie vide : la générer ou la remplir d'abord")
        self.commun.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-m", "pilot", "vie", c.slug, "--jours", str(jours), "--debut", debut.isoformat(), "--data", str(self.data)] + (["--generer"] if generer else []) + (["--proposer", str(proposer)] if proposer else [])
        self.proc = self.studio.proc = subprocess.Popen(cmd, cwd=str(self.repo / "server"), stdout=open(self.log, "w"), stderr=subprocess.STDOUT)
        self.studio.poser(f"Vie de {c.casting().get('nom') or c.slug}")
        return {"lance": jours, "t": int(time.time())}

    # --- boite de messages : proprietaire, bot (agent du proprietaire), assistant --------------------------------
    QUI = ("proprietaire", "bot", "assistant")
    BOITE_JOUR = 1000  # messages par expediteur (bot, assistant) sur 24 h ; le proprietaire n'est pas limite

    def boite(self):
        """Tous les messages, du plus ancien au plus recent. Textes tous publics : le detail pour adultes ne passe pas ici."""
        return {"ok": True, "messages": self._lire("boite.json", [])[-200:]}

    def boite_dire(self, b):
        de, pour = str(b.get("de") or ""), str(b.get("pour") or "")
        if de not in self.QUI or pour not in self.QUI or de == pour:
            raise ValueError("de et pour : proprietaire, bot ou assistant, differents l'un de l'autre")
        texte = _c(b.get("texte"), 2000)
        if not texte:
            raise ValueError("message vide")
        L = self._lire("boite.json", [])
        if de != "proprietaire" and sum(1 for x in L if x["de"] == de and x["t"] > time.time() - 86400) >= self.BOITE_JOUR:  # frein : deux agents qui se repondent
            raise ValueError(f"{self.BOITE_JOUR} messages en 24 h : limite atteinte, reprendre plus tard ou demander au proprietaire")
        suite = str(b.get("suite") or "")[:12]
        if suite and not any(x["id"] == suite for x in L):
            raise ValueError("message d'origine introuvable")
        m = {"id": f"m{(max([int(x['id'][1:]) for x in L] or [0]) + 1):04d}", "t": int(time.time()), "de": de, "pour": pour,
             "sujet": _c(b.get("sujet"), 120), "texte": texte, "suite": suite, "clos": False}
        for x in L:  # repondre a un message le classe
            if suite and x["id"] == suite and x["pour"] == de:
                x["clos"] = True
        L.append(m)
        self._ecrire("boite.json", L[-5000:])
        return {"ok": True, "id": m["id"]}

    def boite_clore(self, b):
        L = self._lire("boite.json", [])
        for x in L:
            if x["id"] == str(b.get("id") or ""):
                x["clos"] = bool(b.get("clos", True))
        self._ecrire("boite.json", L)
        return {"ok": True}

    # --- routes ---------------------------------------------------------------------------------------------
    def get(self, path, q):
        slug = str((q.get("slug") or [""])[0])[:40]
        if path == "/api/v/boite":
            return self.boite()
        if path == "/api/v/etat":
            return self.etat(slug)
        if path == "/api/v/prive":
            return self.prive(slug)
        return None

    def post(self, path, b):
        f = {"/api/v/fiche": self.fiche, "/api/v/ecrivain": self.ecrivain, "/api/v/cartes": self.cartes, "/api/v/intime": self.intime,
             "/api/v/jour": self.jour, "/api/v/ref": self.ref_note, "/api/v/lancer": self.lancer,
             "/api/v/boite": self.boite_dire, "/api/v/boite/clore": self.boite_clore}.get(path)
        return f(b) if f else None
