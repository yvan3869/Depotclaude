"""Hub des modeles et des LoRA : catalogue Civitai et Hugging Face par modele de base et par categorie, LoRA retenues,
chargement sur le volume, veille des modeles.

Le serveur ne telecharge aucune image : les vignettes sont des adresses que charge le navigateur du proprietaire.
Une LoRA n'est retenue qu'a partir de sa fiche relue chez la source (jamais d'une adresse fournie par la page), et
n'est chargee que sur clic : un lot = un pod, annonce et consigne comme toute depense.
"""
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from categories import CATS, FAMILLES, temps_min

UA = "girls-ai-hub/1.0"
MAX_MO = 4000   # taille d'un fichier : il transite par le disque du serveur
MAX_LOT = 6     # LoRA par lot
# Recherche par defaut de chaque categorie (le champ de recherche de la page la remplace)
REQ = {"realisme": "realism", "smartphone": "amateur photo", "peau": "skin detail", "lumiere": "lighting", "pose": "selfie",
       "mouvement": "motion", "vitesse": "lightning", "tenue": "lingerie", "corps": "body", "nu": "nude", "porno": "nsfw", "autre": ""}
LIBRES = ("apache-2.0", "mit", "openrail", "openrail++", "creativeml-openrail-m", "cc-by-4.0", "cc-by-sa-4.0", "cc0-1.0", "bsd-3-clause")


def _get(url, tok=""):
    h = {"User-Agent": UA, "Accept": "application/json"}
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=40) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"la source a répondu {e.code}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise RuntimeError(f"source injoignable ({str(e)[:80]})") from None


def _texte(url):
    """Texte brut d'une adresse (page README de Hugging Face), 200 ko au plus."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40) as r:
            return r.read(200_000).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"la source a répondu {e.code}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(f"source injoignable ({str(e)[:80]})") from None


def _clair(h, n=4000):
    """Texte lisible d'une description (HTML ou Markdown) : balises retirees, paragraphes gardes."""
    t = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", str(h or ""))
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h[1-6]|tr|pre|blockquote)>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = "\n".join(l.strip() for l in t.splitlines())
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", t)).strip()[:n]


def _uniques(l, n=12, lg=1500):
    out = []
    for p in l:
        p = re.sub(r"\s+", " ", str(p or "")).strip()[:lg]
        if p and p not in out:
            out.append(p)
    return out[:n]


# Les sources ne marquent pas toutes leurs fiches pour adultes (Hugging Face surtout) : le nom tranche aussi.
_ADULTE = re.compile(r"nsfw|nud[ei]|naked|porn|sex|hentai|erotic|xxx|uncensor|lewd|topless|breast|boob|nipple|pussy|penis|cock|dick|"
                     r"blowjob|handjob|cum|orgasm|fetish|bdsm|undress|strip|onlyfans|18\+|r18|adult", re.I)


def _niveau(cat):
    """Niveau maximal des vignettes montrees pour une categorie (echelle Civitai : 1 tous publics, 2, 4, 8, 16)."""
    return {1: 2, 2: 4}.get(temps_min(cat), 32)


def _cote(nom):
    n = nom.lower()
    return "high" if re.search(r"high|[_\-. ]hn?[_\-. ]", n) else "low" if re.search(r"low|[_\-. ]ln?[_\-. ]", n) else ""


def _fichiers(noms):
    """Parmi des fichiers (nom, ...), ceux a charger : la paire high/low d'une LoRA video, sinon le premier."""
    hi = next((f for f in noms if _cote(f["nom"]) == "high"), None)
    lo = next((f for f in noms if _cote(f["nom"]) == "low"), None)
    if hi and lo:
        return [{**hi, "role": "high"}, {**lo, "role": "low"}]
    # un fichier seul garde son cote s'il le dit : le pilote ne le pose alors que sur ce modele (bruit fort ou faible)
    return [{**noms[0], "role": _cote(noms[0]["nom"])}] if noms else []


def _vignette(url, video):
    """Adresse d'une vignette fixe de 320 px chez Civitai (pour une video : sa premiere image)."""
    u = re.sub(r"/(original=true|width=\d+)[^/]*/", "/anim=false,transcode=true,width=320/" if video else "/width=320/", url)
    return re.sub(r"\.(mp4|webm)$", ".jpeg", u) if video else u


def _usage_qwen(*textes):
    """Civitai range sous « Qwen » les LoRA de creation (Qwen-Image) et de retouche (Qwen-Image-Edit) : le nom, la version et les
    fichiers disent laquelle. Rend (rang, mention) ; les LoRA de retouche du modele en service passent en tete."""
    s = " ".join(textes).lower()
    if "2511" in s:
        return 0, "Retouche 2511"
    if "2509" in s or re.search(r"edit[\s_-]*plus", s):
        return 1, "Retouche 2509"
    if re.search(r"edit|kontext", s):
        return 2, "Retouche"
    return 3, "Création (Qwen-Image)"


def _civitai(m, famille):
    """Fiche normalisee d'un modele Civitai pour une famille, ou None s'il n'a pas de version pour elle."""
    bases = FAMILLES[famille]["civitai"]
    vs = [v for v in m.get("modelVersions") or [] if v.get("baseModel") in bases]
    if not vs:
        return None
    noms = [{"nom": str(f.get("name") or ""), "mo": round((f.get("sizeKB") or 0) / 1024), "url": str(f.get("downloadUrl") or ""), "auth": "civitai"}
            for v in (vs if famille == "wan22" else vs[:1]) for f in v.get("files") or []
            if str(f.get("name") or "").endswith(".safetensors") and str(f.get("downloadUrl") or "").startswith("https://civitai.com/api/download/")]
    if not noms:
        return None
    com = m.get("allowCommercialUse")
    com = [com] if isinstance(com, str) else com or []
    return {"cle": f"civitai:{vs[0]['id']}", "source": "civitai", "ref": str(m["id"]), "titre": str(m.get("name") or "")[:120],
            "version": str(vs[0].get("name") or "")[:60], "base": str(vs[0].get("baseModel") or ""), "famille": famille,
            "usage": _usage_qwen(str(m.get("name") or ""), str(vs[0].get("name") or ""), *(x["nom"] for x in noms))[1] if famille == "qwenedit" else "",
            "fichiers": _fichiers(noms), "telechargements": (m.get("stats") or {}).get("downloadCount") or 0,
            "licence": "usage commercial admis" if any(x in com for x in ("Image", "Rent", "Sell")) else "usage commercial non admis",
            "commercial": any(x in com for x in ("Image", "Rent", "Sell")), "adulte": bool(m.get("nsfw")) or bool(_ADULTE.search(str(m.get("name") or ""))),
            "trigger": ", ".join(str(w) for w in (vs[0].get("trainedWords") or [])[:6])[:200],
            "page": f"https://civitai.com/models/{m['id']}?modelVersionId={vs[0]['id']}",
            "images": [{"u": _vignette(str(i["url"]), i.get("type") == "video"), "n": int(i.get("nsfwLevel") or 32)}
                       for i in (vs[0].get("images") or [])[:8] if str(i.get("url") or "").startswith("https://image.civitai.com/")]}


def _hf(m, famille):
    """Fiche normalisee d'un depot Hugging Face."""
    tags = [str(t) for t in m.get("tags") or []]
    lic = next((t[8:] for t in tags if t.startswith("license:")), "")
    sib = [s for s in m.get("siblings") or [] if isinstance(s, dict)]
    rid = str(m.get("id") or m.get("modelId") or "")
    noms = [{"nom": s["rfilename"], "mo": round((s.get("size") or 0) / 1048576),
             "url": f"https://huggingface.co/{rid}/resolve/main/{urllib.parse.quote(s['rfilename'])}", "auth": ""}
            for s in sib if str(s.get("rfilename") or "").endswith(".safetensors")]
    if not noms or not re.fullmatch(r"[\w.\-]+/[\w.\-]+", rid):
        return None
    # un depot qui garde plusieurs stades d'entrainement du meme fichier (« nom_5 », « nom_10 », « nom_20 ») : le dernier stade passe en tete
    stades = [re.fullmatch(r"(.*?)[_-](\d+)\.safetensors", x["nom"]) for x in noms]
    if len(noms) > 1 and all(stades) and len({s.group(1) for s in stades}) == 1:
        noms = [x for _, x in sorted(zip(stades, noms), key=lambda p: -int(p[0].group(2)))]
    adulte = "not-for-all-audiences" in tags or bool(_ADULTE.search(rid))
    return {"cle": f"hf:{rid}", "source": "hf", "ref": rid, "titre": rid.split("/")[1][:120], "version": rid.split("/")[0][:60],
            "base": next((b for b in FAMILLES[famille]["hf"] if any(b in t for t in tags)), FAMILLES[famille]["hf"][0]), "famille": famille,
            "fichiers": _fichiers(noms), "telechargements": m.get("downloads") or 0,
            "licence": f"licence {lic}" if lic else "licence non dite", "commercial": lic in LIBRES, "adulte": adulte, "trigger": "",
            "page": f"https://huggingface.co/{rid}",
            "images": [{"u": f"https://huggingface.co/{rid}/resolve/main/{urllib.parse.quote(s['rfilename'])}", "n": 32 if adulte else 1}
                       for s in sib if re.search(r"\.(png|jpe?g|webp)$", str(s.get("rfilename") or ""), re.I)][:8]}


class Hub:
    def __init__(self, data, repo, studio, atelier):
        self.data, self.repo, self.studio, self.at = data, repo, studio, atelier
        self.f = data / "hub.json"
        self.log = data / "hub_sync.log"
        self.proc = None
        self._orig = {}  # pages d'origine deja relues (le temps du service)

    # --- etat -----------------------------------------------------------------------------------------------
    def _retenues(self):
        try:
            d = json.loads(self.f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        return d if isinstance(d, dict) else {}

    def _ecrire(self, d):
        self.f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")

    def _vue(self, x, cat=None):
        """Fiche telle que la page la recoit : une seule vignette, choisie d'apres le niveau admis pour la categorie."""
        lim = _niveau(cat or x.get("cat"))
        v = next((i["u"] for i in x.get("images") or [] if i["n"] <= lim), "")
        return {k: v2 for k, v2 in x.items() if k != "images"} | {"vignette": v, "mo": sum(f["mo"] for f in x["fichiers"]),
                                                                 "fichiers": [{"nom": f["nom"], "mo": f["mo"], "role": f["role"]} for f in x["fichiers"]]}

    def en_cours(self):
        return self.proc is not None and self.proc.poll() is None

    def etat(self):
        bib = self.at.bibliotheque()
        par_cle = {}
        try:
            for k, v in self.at._catalogue().items():
                if v.get("hub"):
                    par_cle[v["hub"]] = k
        except Exception:
            pass
        sur = {x["name"]: x["volume"] for x in bib["loras"]}
        ret = []
        for cle, x in self._retenues().items():
            nom = par_cle.get(cle)
            ret.append(self._vue(x) | {"chargee": bool(nom), "volume": sur.get(nom) if nom else None, "catalogue": nom or ""})
        veille = self.repo / "docs" / "veille-modeles.md"
        journal = []
        if self.log.is_file():
            journal = [l[:300] for l in self.log.read_text(encoding="utf-8", errors="replace").splitlines()
                       if re.search(r"CHARGE |EFFACE |ECHEC |rapport :|pod .* (cree|supprime)|Error|erreur", l)][-12:]
        return {"retenues": ret, "interne": bib["loras"], "inventaire": bib["inventaire"], "defauts": bib["defauts"],
                "categories": bib["categories"], "familles": bib["familles"], "requetes": REQ, "a_effacer": self._a_effacer(),
                "veille": veille.read_text(encoding="utf-8") if veille.is_file() else "",
                "occupe": self.studio.running(), "en_cours": self.en_cours(), "journal": journal,
                "can_run": self.studio.can_run(), "cle_civitai": bool(os.environ.get("CIVITAI_TOKEN")), "max_mo": MAX_MO, "max_lot": MAX_LOT}

    # --- veille automatique ---------------------------------------------------------------------------------
    VEILLE_H = 12                       # la releve est refaite au plus toutes les douze heures, a la demande (page ou telecommande)
    SURVEILLES = ["MiniMax H3", "LTXV 2.3", "LTXV2"]         # modeles que le studio n'a pas : on compte seulement ce qui sort pour eux

    def veille_auto(self, frais=False):
        """Nouveautes de Civitai pour les familles du studio (LoRA recentes, modeles complets Wan 2.2) et compte des LoRA des modeles
        surveilles. Des faits de catalogue seulement : aucune image, aucune description. Les fiches marquees « personne reelle » ou
        « mineur » par la source sont ecartees. Garde en memoire la date ou chaque fiche a ete vue la premiere fois."""
        f = self.data / "hub_veille.json"
        try:
            v = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            v = {}
        if not frais and v.get("t", 0) > time.time() - self.VEILLE_H * 3600:
            return v
        tok, vus, now = os.environ.get("CIVITAI_TOKEN", ""), dict(v.get("vus") or {}), int(time.time())
        premiere = not vus

        def lire(p):
            r = _get("https://civitai.com/api/v1/models?" + urllib.parse.urlencode(p + [("nsfw", "true")]), tok)
            return [m for m in r.get("items") or [] if not m.get("poi") and not m.get("minor")]

        def fiche(m, famille=""):
            ver = (m.get("modelVersions") or [{}])[0]
            com = m.get("allowCommercialUse")
            com = [com] if isinstance(com, str) else com or []
            cle = f"civitai:{ver.get('id')}"
            vus.setdefault(cle, 0 if premiere else now)
            return {"cle": cle, "ref": str(m.get("id")), "famille": famille, "titre": str(m.get("name") or "")[:120], "auteur": str((m.get("creator") or {}).get("username") or "")[:40],
                    "version": str(ver.get("name") or "")[:60], "base": str(ver.get("baseModel") or ""), "date": str(ver.get("publishedAt") or "")[:10],
                    "mo": round(sum((x.get("sizeKB") or 0) for x in ver.get("files") or [] if str(x.get("name") or "").endswith(".safetensors")) / 1024),
                    "telechargements": (m.get("stats") or {}).get("downloadCount") or 0, "commercial": any(x in com for x in ("Image", "Rent", "Sell")),
                    "adulte": bool(m.get("nsfw")) or bool(_ADULTE.search(str(m.get("name") or ""))), "nouveau": (bool(vus[cle]) and vus[cle] > now - 3 * 86400) or str(ver.get("publishedAt") or "")[:10] >= time.strftime("%Y-%m-%d", time.gmtime(now - 3 * 86400)),
                    "page": f"https://civitai.com/models/{m.get('id')}?modelVersionId={ver.get('id')}"}

        out, deja, err = {"t": now, "loras": {}, "complets": [], "surveilles": [], "erreurs": []}, self._retenues(), []
        for fam, d in FAMILLES.items():
            try:
                L = lire([("types", "LORA"), ("sort", "Newest"), ("limit", "30")] + [("baseModels", b) for b in d["civitai"]])
                out["loras"][fam] = [fiche(m, fam) | {"retenue": f"civitai:{(m.get('modelVersions') or [{}])[0].get('id')}" in deja} for m in L][:20]
            except RuntimeError as e:
                err.append(f"{d['label']} : {e}")
        try:  # modeles complets (remplacent le Wan du studio : trop gros pour le chargement en un clic, a installer par l'assistant)
            L = lire([("types", "Checkpoint"), ("sort", "Newest"), ("limit", "30")] + [("baseModels", b) for b in FAMILLES["wan22"]["civitai"]])
            L += lire([("types", "Checkpoint"), ("sort", "Most Downloaded"), ("limit", "10")] + [("baseModels", b) for b in FAMILLES["wan22"]["civitai"]])
            vu = set()
            out["complets"] = [x for x in (fiche(m) for m in L) if not (x["cle"] in vu or vu.add(x["cle"]))][:24]
        except RuntimeError as e:
            err.append(f"modèles complets : {e}")
        for base in self.SURVEILLES:
            try:
                L = lire([("types", "LORA"), ("sort", "Most Downloaded"), ("limit", "100"), ("baseModels", base)])
                avant = next((s for s in v.get("surveilles") or [] if s.get("base") == base), {})
                out["surveilles"].append({"base": base, "loras": len(L), "plafond": len(L) >= 100, "adultes": sum(1 for m in L if m.get("nsfw")),
                                          "mois": sum(1 for m in L if str((m.get("modelVersions") or [{}])[0].get("publishedAt") or "")[:10] >= time.strftime("%Y-%m-%d", time.gmtime(now - 30 * 86400))),
                                          "avant": avant.get("loras"), "avant_t": v.get("t")})
            except RuntimeError as e:
                err.append(f"{base} : {e}")
        # Modeles de base : (1) sur quels modeles portent les 200 dernieres LoRA de Civitai (un nom jamais vu = un modele qui demarre) ;
        # (2) derniers depots de Comfy-Org sur Hugging Face (un modele qui y arrive tourne dans ComfyUI sans bricolage).
        bases_vues = dict(v.get("bases_vues") or {})
        try:
            cpt, cur = {}, ""
            for _ in range(2):
                r = _get("https://civitai.com/api/v1/models?" + urllib.parse.urlencode([("types", "LORA"), ("sort", "Newest"), ("limit", "100"), ("nsfw", "true")] + ([("cursor", cur)] if cur else [])), tok)
                for m in r.get("items") or []:
                    b = str((m.get("modelVersions") or [{}])[0].get("baseModel") or "?")[:40]
                    cpt[b] = cpt.get(b, 0) + 1
                cur = str((r.get("metadata") or {}).get("nextCursor") or "")
                if not cur:
                    break
            ici = {b for d in FAMILLES.values() for b in d["civitai"]}
            for b in cpt:
                bases_vues.setdefault(b, 0 if not v.get("bases_vues") else now)
            out["bases"] = [{"base": b, "n": n, "studio": b in ici, "nouveau": bool(bases_vues[b]) and bases_vues[b] > now - 14 * 86400}
                            for b, n in sorted(cpt.items(), key=lambda x: -x[1])][:15]
        except RuntimeError as e:
            err.append(f"modèles de base : {e}")
        try:
            r = _get("https://huggingface.co/api/models?author=Comfy-Org&sort=createdAt&direction=-1&limit=10")
            out["comfy"] = [{"nom": str(x.get("id") or "")[:80], "date": str(x.get("createdAt") or "")[:10], "page": f"https://huggingface.co/{x.get('id')}",
                             "nouveau": str(x.get("createdAt") or "")[:10] >= time.strftime("%Y-%m-%d", time.gmtime(now - 14 * 86400))} for x in r if isinstance(x, dict)]
        except RuntimeError as e:
            err.append(f"Comfy-Org : {e}")
        out["bases_vues"] = bases_vues
        out["erreurs"], out["vus"] = err, {k: t for k, t in vus.items() if not t or t > now - 60 * 86400}
        if out["loras"] or out["complets"]:
            f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        return out

    # --- recherche ------------------------------------------------------------------------------------------
    def chercher(self, q):
        def un(k, d=""):
            return str((q.get(k) or [d])[0])[:200]
        source, famille, cat = un("source", "civitai"), un("famille", "zimage"), un("cat", "realisme")
        if famille not in FAMILLES or cat not in CATS or source not in ("civitai", "hf"):
            raise ValueError("recherche : source, famille ou catégorie inconnue")
        mots = un("q").strip() or REQ[cat]
        doux = temps_min(cat) <= 2
        deja = self._retenues()
        if source == "civitai":
            p = [("types", "LORA"), ("sort", "Most Downloaded"), ("limit", "100" if famille == "qwenedit" else "24"), ("nsfw", "false" if doux else "true")]
            p += [("baseModels", b) for b in FAMILLES[famille]["civitai"]]
            if mots:
                p.append(("query", mots))
            if un("cursor"):
                p.append(("cursor", un("cursor")))
            r = _get("https://civitai.com/api/v1/models?" + urllib.parse.urlencode(p), os.environ.get("CIVITAI_TOKEN", ""))
            items = [x for x in (_civitai(m, famille) for m in r.get("items") or []) if x]
            suite = str((r.get("metadata") or {}).get("nextCursor") or "")
            if famille == "qwenedit":  # les LoRA de retouche d'abord (2511, 2509, autres), celles de creation ensuite ; l'ordre des telechargements est garde dans chaque groupe
                items.sort(key=lambda x: next(k for k, v in enumerate(("Retouche 2511", "Retouche 2509", "Retouche", "Création (Qwen-Image)")) if v == x["usage"]))
        else:
            page = int(un("cursor", "0") or 0) if un("cursor", "0").isdigit() else 0
            items = []
            for base in FAMILLES[famille]["hf"]:
                p = [("filter", f"base_model:adapter:{base}"), ("sort", "downloads"), ("direction", "-1"), ("limit", "40"), ("full", "true")]
                if un("q").strip():  # la recherche de Hugging Face porte sur le nom du depot : pas de mot par defaut
                    p.append(("search", un("q").strip().split()[0]))
                items += [x for x in (_hf(m, famille) for m in _get("https://huggingface.co/api/models?" + urllib.parse.urlencode(p))) if x]
            items.sort(key=lambda x: -x["telechargements"])
            items, suite = items[page * 24:page * 24 + 24], str(page + 1) if len(items) > page * 24 + 24 else ""
        if doux:  # categories tous publics ou suggestives : les fiches marquees pour adultes n'y figurent pas
            items = [x for x in items if not x["adulte"]]
        return {"resultats": [self._vue(x, cat) | {"retenue": x["cle"] in deja} for x in items], "suite": suite,
                "mots": mots if source == "civitai" else un("q").strip() or "toutes les LoRA de ce modèle"}

    # --- retenues -------------------------------------------------------------------------------------------
    def _nom(self, titre, pris):
        base = re.sub(r"[^a-z0-9]+", "_", titre.lower()).strip("_")[:32] or "lora"
        nom, i = base, 2
        while nom in pris:
            nom, i = f"{base}_{i}", i + 1
        return nom

    def retenir(self, b):
        """Retient une LoRA : sa fiche est relue chez la source, rien n'est pris de la page hors la reference et la categorie."""
        source, ref, famille, cat = str(b.get("source")), str(b.get("ref") or ""), str(b.get("famille")), str(b.get("cat"))
        if famille not in FAMILLES or cat not in CATS:
            raise ValueError("famille ou catégorie inconnue")
        if source == "civitai" and ref.isdigit():
            x = _civitai(_get(f"https://civitai.com/api/v1/models/{ref}", os.environ.get("CIVITAI_TOKEN", "")), famille)
        elif source == "hf" and re.fullmatch(r"[\w.\-]+/[\w.\-]+", ref):
            x = _hf(_get(f"https://huggingface.co/api/models/{ref}?blobs=true"), famille)
        else:
            raise ValueError("référence inconnue")
        if not x:
            raise ValueError("cette fiche n'a pas de fichier .safetensors pour ce modèle de base")
        with self.at.lock:
            d = self._retenues()
            if len(d) >= 200 and x["cle"] not in d:
                raise ValueError("200 LoRA retenues : en retirer avant d'en ajouter")
            pris = set(self.at._lib()["cat"]) | {v["name"] for k, v in d.items() if k != x["cle"]}
            vieux = d.get(x["cle"]) or {}
            d[x["cle"]] = x | {"cat": cat, "name": vieux.get("name") or self._nom(x["titre"], pris), "label": vieux.get("label") or x["titre"][:80],
                               "strength": vieux.get("strength") or (1.0 if famille == "wan22" else 0.6), "trigger": vieux.get("trigger") or x["trigger"]}
            self._ecrire(d)
        return self.etat()

    def retirer(self, b):
        with self.at.lock:
            d = self._retenues()
            d.pop(str(b.get("cle")), None)
            self._ecrire(d)
        return self.etat()

    def regler(self, b):
        """Categorie, nom court, intitule, force conseillee et mots declencheurs d'une LoRA retenue. Si elle est deja
        chargee, le catalogue suit (sauf le nom court, qui est celui de son fichier)."""
        cle = str(b.get("cle"))
        with self.at.lock:
            d = self._retenues()
            if cle not in d:
                raise ValueError("LoRA non retenue")
            x = d[cle]
            if b.get("cat") is not None:
                if b["cat"] not in CATS:
                    raise ValueError("catégorie inconnue")
                x["cat"] = b["cat"]
            if b.get("strength") is not None:
                try:
                    f = float(b["strength"])
                except (TypeError, ValueError):
                    f = 0
                if not 0 < f <= 2:
                    raise ValueError("force conseillée : entre 0,1 et 2")
                x["strength"] = round(f, 2)
            if b.get("label") is not None:
                x["label"] = str(b["label"]).strip()[:80] or x["titre"][:80]
            if b.get("trigger") is not None:
                x["trigger"] = str(b["trigger"]).strip()[:200]
            charge = next((k for k, v in self.at._catalogue().items() if v.get("hub") == cle), "")
            if b.get("name") is not None and not charge:
                nom = str(b["name"])
                if not re.fullmatch(r"[a-z0-9_]{1,40}", nom):
                    raise ValueError("nom court : lettres minuscules, chiffres, tirets bas")
                if nom in self.at._lib()["cat"] or any(v["name"] == nom for k, v in d.items() if k != cle):
                    raise ValueError("ce nom court est déjà pris")
                x["name"] = nom
            self._ecrire(d)
            if charge:
                import yaml
                f = self.data / "lora_catalog.yaml"
                cat = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
                if charge in cat:
                    cat[charge] |= {"cat": x["cat"], "strength": x["strength"], "label": x["label"], "trigger": x["trigger"]}
                    f.write_text(yaml.safe_dump(cat, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return self.etat()

    # --- suppression ----------------------------------------------------------------------------------------
    def _a_effacer(self):
        try:
            d = json.loads((self.data / "lora_effacer.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = []
        return [str(x) for x in d] if isinstance(d, list) else []

    def supprimer(self, b):
        """Sort une LoRA du catalogue et des retenues, et note ses fichiers a effacer du volume (au prochain pod de LoRA).
        Un fichier qui sert encore a une autre LoRA ou au visage d'un personnage n'est pas efface."""
        import yaml
        nom = str(b.get("name") or "")
        f = self.data / "lora_catalog.yaml"
        with self.at.lock:
            cat = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
            x = cat.pop(nom, None)
            if x is None:
                raise ValueError("cette LoRA est inscrite dans le dépôt, pas dans le catalogue : elle ne se supprime pas d'ici")
            f.write_text(yaml.safe_dump(cat, allow_unicode=True, sort_keys=False), encoding="utf-8")
            d = self._retenues()
            if x.get("hub") in d:
                del d[x["hub"]]
                self._ecrire(d)
            garde = {str(v.get(k)) for v in self.at._catalogue().values() for k in ("file", "file_low") if v.get(k)}
            garde |= {str((v.get("generation") or {}).get("lora") or "") for v in self.at.persos().values()}
            try:
                prod = yaml.safe_load((self.repo / "persona" / "production.yaml").read_text(encoding="utf-8")) or {}
                garde |= {v for v in (prod.get("character") or {}).values() if isinstance(v, str)}
            except Exception:
                pass
            vol = self.at._lib()["volume"]
            att = self._a_effacer()
            for k in ("file", "file_low"):
                fich = str(x.get(k) or "")
                if fich and fich not in garde and fich not in att and (vol is None or fich in vol):
                    att.append(fich)
            if att:
                (self.data / "lora_effacer.json").write_text(json.dumps(att), encoding="utf-8")
        return self.etat()

    def purger(self, b):
        """Efface tout de suite du volume les fichiers en attente : un pod de quelques minutes."""
        if not self._a_effacer():
            raise ValueError("rien à effacer")
        if self.studio.running() or self.en_cours() or self.at.chaine_active():
            raise ValueError("un calcul est déjà en cours : attendre sa fin")
        if not self.studio.can_run():
            raise ValueError("clé RunPod absente : effacement impossible depuis l'interface")
        self.proc = self.studio.proc = subprocess.Popen([sys.executable, "-m", "pilot", "lora", "purge", "--data", str(self.data),
                                                         "--pod-id", os.environ.get("STUDIO_POD_ID") or self.studio.ensure_pod()],
                                                        cwd=str(self.repo / "server"), stdout=open(self.log, "w"), stderr=subprocess.STDOUT)
        self.studio.poser("Effacement de LoRA")
        return {"lance": True}

    # --- chargement -----------------------------------------------------------------------------------------
    def charger(self, b):
        """Charge sur le volume les LoRA retenues nommees : un seul pod pour le lot, supprime a la fin."""
        cles = [str(c) for c in b.get("cles") or []]
        if not cles or len(cles) > MAX_LOT:
            raise ValueError(f"de 1 à {MAX_LOT} LoRA par lot")
        if self.studio.running() or self.en_cours() or self.at.chaine_active():
            raise ValueError("un calcul est déjà en cours : attendre sa fin")
        if not self.studio.can_run():
            raise ValueError("clé RunPod absente : chargement impossible depuis l'interface")
        d, todo = self._retenues(), []
        for c in cles:
            x = d.get(c)
            if not x:
                raise ValueError("LoRA non retenue")
            if any(f["mo"] > MAX_MO for f in x["fichiers"]):
                raise ValueError(f"« {x['label']} » : fichier de plus de {MAX_MO} Mo")
            if x["source"] == "civitai" and not os.environ.get("CIVITAI_TOKEN"):
                raise ValueError("clé Civitai absente du service : chargement depuis Civitai impossible")
            lim = _niveau(x["cat"])
            todo.append({"cle": c, "name": x["name"], "label": x["label"], "strength": x["strength"], "base": x["base"], "famille": x["famille"],
                         "cat": x["cat"], "trigger": x["trigger"], "source": x["page"],
                         "vignette": next((i["u"] for i in x.get("images") or [] if i["n"] <= lim), ""),
                         "fichiers": [{"role": f["role"], "url": f["url"], "auth": f["auth"]} for f in x["fichiers"]]})
        (self.data / "hub_charger.json").write_text(json.dumps(todo, ensure_ascii=False), encoding="utf-8")
        self.proc = self.studio.proc = subprocess.Popen([sys.executable, "-m", "pilot", "lora", "sync", "--data", str(self.data),
                                                         "--pod-id", os.environ.get("STUDIO_POD_ID") or self.studio.ensure_pod()],
                                                        cwd=str(self.repo / "server"), stdout=open(self.log, "w"), stderr=subprocess.STDOUT)
        self.studio.poser("Chargement de LoRA")
        return {"lance": len(todo)}

    # --- routes ---------------------------------------------------------------------------------------------
    # --- page d'origine d'une LoRA --------------------------------------------------------------------------
    def origine(self, nom):
        """Ce que l'auteur d'une LoRA en dit chez la source : mots declencheurs, description, prompts de ses images
        d'exemple. Relu chez la source a partir de l'adresse gardee au catalogue ; rien n'est trie ni reecrit ici."""
        v = self.at._catalogue().get(nom)
        if not isinstance(v, dict):
            raise ValueError("LoRA inconnue")
        src = str(v.get("source") or "")
        if nom in self._orig and self._orig[nom]["page"] == src:
            return self._orig[nom]
        out = {"name": nom, "page": src, "mots": [], "description": "", "exemples": []}
        mc = re.match(r"https://civitai\.com/models/(\d+)(?:\?modelVersionId=(\d+))?$", src)
        mh = re.match(r"https://huggingface\.co/([\w.\-]+/[\w.\-]+)$", src)
        if mc:
            tok = os.environ.get("CIVITAI_TOKEN", "")
            d = _get(f"https://civitai.com/api/v1/models/{mc.group(1)}", tok)
            vs = [x for x in d.get("modelVersions") or [] if isinstance(x, dict)]
            ver = next((x for x in vs if str(x.get("id")) == mc.group(2)), vs[0] if vs else {})
            out["mots"] = _uniques(ver.get("trainedWords") or [], 20, 200)
            out["description"] = "\n\n".join(x for x in (_clair(ver.get("description"), 1500), _clair(d.get("description"))) if x)
            ex = []
            if ver.get("id"):  # les prompts ne sont plus dans la fiche du modele : la galerie de la version les donne sur demande
                try:
                    r = _get("https://civitai.com/api/v1/images?" + urllib.parse.urlencode(
                        {"modelVersionId": ver["id"], "limit": 20, "nsfw": "X", "sort": "Most Reactions", "withMeta": "true"}), tok)
                    for i in r.get("items") or []:
                        me = i.get("meta") if isinstance(i, dict) else None
                        me = me.get("meta") if isinstance(me, dict) and isinstance(me.get("meta"), dict) else me
                        ex.append(me.get("prompt") if isinstance(me, dict) else None)
                except RuntimeError:
                    pass
            out["exemples"] = _uniques(ex)
        elif mh:
            t = _texte(f"https://huggingface.co/{mh.group(1)}/raw/main/README.md")
            m = re.match(r"(?s)\s*---\n(.*?)\n---\n?(.*)", t)
            if m:
                try:
                    import yaml
                    tete = yaml.safe_load(m.group(1))
                except Exception:
                    tete = None
                tete = tete if isinstance(tete, dict) else {}
                out["mots"] = _uniques([tete.get("instance_prompt")], 20, 200)
                out["exemples"] = _uniques([w.get("text") for w in tete.get("widget") or [] if isinstance(w, dict)])
                t = m.group(2)
            out["description"] = _clair(t)
        else:
            return out  # LoRA sans page d'origine (entrainee ici) : rien a montrer
        self._orig[nom] = out
        return out

    def get(self, path, q):
        if path == "/api/h/etat":
            return self.etat()
        if path == "/api/h/origine":
            return self.origine(str((q.get("name") or [""])[0])[:120])
        if path == "/api/h/veille":
            v = self.veille_auto(frais=bool((q.get("frais") or [""])[0]))
            return {"bases": [], "comfy": []} | {k: x for k, x in v.items() if k not in ("vus", "bases_vues")} | {"familles": {k: d["label"] for k, d in FAMILLES.items()}}
        if path == "/api/h/chercher":
            return self.chercher(q)
        return None

    def post(self, path, b):
        f = {"/api/h/retenir": self.retenir, "/api/h/retirer": self.retirer, "/api/h/regler": self.regler, "/api/h/charger": self.charger,
             "/api/h/supprimer": self.supprimer, "/api/h/purger": self.purger}.get(path)
        return f(b) if f else None
