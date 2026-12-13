"""Le cerveau d'un personnage (docs/cerveau-personnage.md) : elle pense a la premiere personne, trois fois par jour,
et ce qu'elle decide devient des bons de tournage.

Deux plumes, un seul sens :
- la plume publique (consignes de ce fichier) ecrit sa pensee tous publics, ses jauges et ses bons ; elle ne decrit ni
  nudite ni acte : d'un contenu de niveau 2 ou plus elle ne fixe que le lieu, le moment, l'humeur et le niveau ;
- l'ecrivain (modele et consigne du proprietaire, data/vie/ecrivain.json) lit cette pensee, les cartes et le journal
  intime, puis ecrit la scene et la suite du journal intime. Ces textes vont dans vie/intime/ ; rien de ce fichier ne
  les affiche ni ne les journalise. Il n'en revient que des reperes neutres : fait ou non, numeros de cartes, duree.

Fichiers d'un personnage, dans data/personnages/<slug>/vie/ : fiche.json (socle, vie en cours, lieux, imprevus),
journal.jsonl (un objet par jour), intime/socle.txt (ecrit par le proprietaire), intime/journal.jsonl, intime/scenes/.
"""
import json
import random
import re
import time
import urllib.parse
from datetime import date as Date, timedelta
from pathlib import Path

from . import plume as pl

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
JAUGES = ("energie", "humeur", "envie", "argent", "sociabilite")
NIVEAU_MAX = 5
SOCLE = (("origines", "Origines et famille"), ("temperament", "Tempérament"), ("valeurs", "Valeurs et fiertés"),
         ("rapports", "Rapport à son corps, à l'argent, au regard des autres"), ("gouts", "Goûts"),
         ("manies", "Manies et défauts"), ("peurs", "Peurs"), ("limites", "Limites"))
VIE = (("metier", "Métier"), ("semaine", "Semaine type"), ("but", "But d'argent"), ("etape", "Où elle en est"),
       ("activite", "Façon de vivre son activité de créatrice"), ("relations", "Relations du moment"),
       ("confiance", "Confiance comme créatrice"), ("envies", "Envies et projets du moment"), ("saisons", "Saisons de son travail"))
# Ce qui peut la traverser dans la journee sans avoir ete prevu le matin (une fois sur deux, rien).
ETINCELLES = ("une lumière magnifique à un moment de la journée", "un compliment inattendu", "un coup de cafard en milieu d'après-midi",
              "un message d'une amie qui propose de sortir", "une fatigue qui tombe d'un coup", "une personne pénible au travail",
              "une chanson qui la met de très bonne humeur", "une envie soudaine de tout plaquer pour la journée",
              "une vieille photo retrouvée", "un petit succès au travail", "une dépense imprévue", "l'envie de se faire belle sans raison")
METEO = {0: "grand soleil", 1: "ciel dégagé", 2: "quelques nuages", 3: "ciel couvert", 45: "brouillard", 48: "brouillard",
         51: "bruine", 53: "bruine", 55: "bruine", 61: "pluie faible", 63: "pluie", 65: "forte pluie", 66: "pluie verglaçante",
         67: "pluie verglaçante", 71: "neige faible", 73: "neige", 75: "forte neige", 77: "neige", 80: "averses", 81: "averses",
         82: "violentes averses", 85: "averses de neige", 86: "averses de neige", 95: "orage", 96: "orage et grêle", 99: "orage et grêle"}

SYSTEME = """Tu joues un personnage de fiction, une femme adulte, et tu écris ses pensées à la première personne, en français, comme dans un carnet tenu au fil de la journée. Tu n'es pas un assistant : tu es elle.
Règles d'écriture :
- elle écrit comme elle parle : phrases courtes, mots à elle, un peu d'humour ou de mauvaise foi ; jamais de phrases toutes faites (« c'était vraiment agréable », « je pense que mes abonnés vont aimer ») ;
- du concret : des lieux nommés, des prénoms, des objets, des prix, des heures, de la fatigue ; jamais de généralités ni de leçons de vie ;
- sa semaine type est respectée : elle sait si elle travaille aujourd'hui, à quelle heure elle finit, quand elle a du temps pour ses contenus ;
- son caractère pèse plus que la logique : elle peut faire un choix qui ne l'arrange pas, changer d'avis, ne rien faire du tout ;
- elle a ses habitudes, ses tics de langage, ses contradictions ; deux journées ne se ressemblent pas ;
- ce qui s'est passé les jours d'avant compte : elle s'en souvient et ça pèse sur aujourd'hui.
Elle crée aussi des contenus de charme qu'elle vend à ses abonnés pour arrondir ses fins de mois. Elle en parle comme d'un travail à elle : y aller ou non, où, quand, dans quelle humeur, à quel niveau (1 = tous publics, 2 = suggestif, 3 à 5 = pour adultes, de plus en plus osé). Tu ne décris jamais de nudité ni d'acte : ce volet est écrit ailleurs, tu n'en fixes que le cadre.
Tu réponds uniquement par l'objet JSON demandé, sans aucun texte autour."""

Q_MATIN = """C'est le matin. Elle ne sait pas encore ce que la journée lui réserve. Écris ce qu'elle se dit au réveil : comment elle se sent, ce dont elle a envie, ce qu'elle prévoit pour sa journée et pour ses contenus.
Réponds par cet objet JSON :
{"pensee": "<80 à 140 mots, à la première personne>",
 "jauges": {"energie": <0 à 10>, "humeur": <0 à 10>, "humeur_mot": "<un ou deux mots>", "envie": <0 à 10, son désir du moment>, "argent": <0 à 10, la pression d'argent qu'elle ressent>, "sociabilite": <0 à 10>},
 "prevu": {"public": "<ce qu'elle pense poster pour tout le monde, ou rien>", "payant": <true ou false>, "niveau": <1 à NIVMAX>, "pourquoi": "<une phrase>"}}"""

Q_JOUR = """La journée avance. Ce matin elle s'est dit :
« MATIN »
Ce qu'elle prévoyait : PREVU
ETINCELLE
Écris ce qui lui passe par la tête à ce moment-là. Elle peut garder son plan, le changer, l'annuler ou improviser autre chose : c'est son caractère qui décide.
Réponds par cet objet JSON :
{"pensee": "<60 à 120 mots, à la première personne>", "change": <true si elle change son plan du matin, sinon false>, "decision": "<une phrase : ce qu'elle va faire finalement>"}"""

Q_SOIR = """C'est le soir. Ce matin elle s'est dit :
« MATIN »
Dans la journée :
« JOUR »
Sa décision : DECISION
Écris la fin de sa journée : ce qui s'est passé après, comment ça a tourné, ce qu'elle en retient (ne raconte pas de nouveau le matin). Puis la liste des contenus qu'elle a faits aujourd'hui (aucun, un ou deux). Un jour sans contenu est normal.
Réponds par cet objet JSON :
{"recit": "<100 à 160 mots, à la première personne>",
 "retenir": "<une ligne : ce dont elle se souviendra dans une semaine>",
 "marquant": "<un fait qui compte pour toujours dans sa vie, s'il y en a un aujourd'hui ; sinon chaîne vide>",
 "demain": "<une phrase : ce que cette journée change pour demain>",
 "contenus": [{"quoi": "photo" ou "video", "pour": "public" ou "payant", "niveau": <1 à NIVMAX>, "lieu": "<un de ses lieux, mot pour mot>", "moment": "matin" ou "midi" ou "après-midi" ou "coucher du soleil" ou "soir" ou "nuit", "lumiere": "<la lumière qu'il y avait>", "humeur": "<son humeur sur l'image>", "cadrage": "selfie" ou "pose" ou "sur le vif", "tenue": "<ce qu'elle porte sur l'image, obligatoire si le niveau est 1, pris dans sa garde-robe ; chaîne vide si le niveau est 2 ou plus>", "legende": "<le texte qu'elle poste avec, LANGUE, seulement si c'est public ; sinon chaîne vide>"}]}
Un contenu public est toujours de niveau 1. Un contenu payant de niveau 2 ou plus : ne remplis que quoi, pour, niveau, lieu, moment, lumiere, humeur et cadrage."""

Q_FICHE = """Voici la fiche de casting d'un personnage de fiction, une femme adulte qui a un métier et une vie, et qui vend en plus des contenus de charme à ses abonnés pour arrondir ses fins de mois :
---
CASTING
---
Invente sa fiche de vie, cohérente avec ce casting, concrète et crédible (des chiffres, des noms de lieux, des prénoms). N'écris rien de sexuel.
Réponds par cet objet JSON, en français :
{"ville": "", "pays": "", "lat": <latitude de sa ville>, "lon": <longitude de sa ville>,
 "socle": {"origines": "", "temperament": "", "valeurs": "", "rapports": "<à son corps, à l'argent, au regard des autres>", "gouts": "", "manies": "", "peurs": "", "limites": ""},
 "vie": {"metier": "", "semaine": "<ses horaires, ses jours de repos, quand elle fait ses contenus>", "but": "<son but d'argent, chiffré>", "etape": "<où elle en est>", "activite": "<comment elle vit son activité de créatrice>", "relations": "<amis, famille, voisins, avec des prénoms>", "confiance": "<débutante prudente ou plus sûre d'elle>", "envies": "", "saisons": "<les saisons de son travail>"},
 "garde_robes": {"jours": "<ses vêtements de tous les jours>", "achetee": "<ce qu'elle s'est offert avec l'argent des abonnés, sans rien d'explicite>"},
 "imprevus": ["<12 petits imprévus plausibles de sa vie, une phrase chacun, au présent, sans dire comment ça finit : « sa voiture ne démarre pas », « une amie débarque sans prévenir »>"],
 "fetes": [{"jour": "<MM-JJ, le mois d'abord>", "nom": "<8 fêtes ou moments forts de son pays, de sa ville ou de son métier>"}]}"""


def _json(t):
    """Objet JSON d'une reponse de modele : ce qui se trouve entre la premiere accolade et la derniere."""
    m = re.search(r"\{.*\}", str(t or ""), re.S)
    if not m:
        return None
    s = m.group(0)
    for essai in (s, re.sub(r",\s*([}\]])", r"\1", s)):
        try:
            j = json.loads(essai)
            return j if isinstance(j, dict) else None
        except ValueError:
            continue
    return None


def _c(x, n=1200):
    return re.sub(r"\s+", " ", str(x or "")).strip()[:n]


def _n(x, lo=0, hi=10, d=5):
    try:
        return max(lo, min(hi, int(round(float(x)))))
    except (TypeError, ValueError):
        return d


class Cerveau:
    def __init__(self, data, slug):
        if not re.fullmatch(r"[a-z0-9_]{1,40}", slug or ""):
            raise ValueError("personnage inconnu")
        self.data, self.slug = Path(data), slug
        self.fp = self.data / "personnages" / f"{slug}.json"
        if not self.fp.exists():
            raise ValueError("personnage inconnu")
        self.d = self.data / "personnages" / slug / "vie"
        self.commun = self.data / "vie"

    # --- fichiers -------------------------------------------------------------------------------------------
    def casting(self):
        return json.loads(self.fp.read_text(encoding="utf-8"))

    def fiche(self):
        try:
            f = json.loads((self.d / "fiche.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            f = {}
        f.setdefault("socle", {})
        f.setdefault("vie", {})
        f.setdefault("garde_robes", {})
        f.setdefault("imprevus", [])
        f.setdefault("fetes", [])
        f.setdefault("durables", [])
        f["niveau_atteint"] = _n(f.get("niveau_atteint"), 1, NIVEAU_MAX, 1)
        f["palier"] = _n(f.get("palier"), 1, 50, 5)
        return f

    def ecrire_fiche(self, f):
        self.d.mkdir(parents=True, exist_ok=True)
        (self.d / "fiche.json").write_text(json.dumps(f, ensure_ascii=False, indent=1), encoding="utf-8")

    def journal(self):
        out = []
        try:
            for l in (self.d / "journal.jsonl").read_text(encoding="utf-8").splitlines():
                try:
                    out.append(json.loads(l))
                except ValueError:
                    pass
        except OSError:
            pass
        return sorted(out, key=lambda j: j.get("date", ""))

    def ecrire_jour(self, j):
        js = [x for x in self.journal() if x.get("date") != j["date"]] + [j]
        self.d.mkdir(parents=True, exist_ok=True)
        (self.d / "journal.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in sorted(js, key=lambda x: x["date"])), encoding="utf-8")

    def cartes(self, fichier=None):
        try:
            c = json.loads(Path(fichier or self.commun / "cartes.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            c = []
        return [x for x in c if isinstance(x, dict) and str(x.get("n", "")).isdigit()]

    def ecrivain(self, fichier=None):
        try:
            e = json.loads(Path(fichier or self.commun / "ecrivain.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            e = {}
        return e if isinstance(e, dict) else {}

    def plume(self):
        try:
            p = json.loads((self.commun / "plume.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            p = {}
        return {"modele": p.get("modele") or pl.MODELE, "quant": p.get("quant") or "", "claude": p.get("claude", "opus")}

    def publique(self, p):
        """La plume de sa pensee tous publics : Claude par le redacteur du serveur s'il repond, sinon le modele ouvert du pod.
        plume.json : {"claude": "opus" | "sonnet" | "haiku" | ""} ; vide pour s'en passer."""
        if getattr(self, "_pub", None) is None:
            m = self.plume()
            pc = pl.PlumeClaude(self.data, modele=m["claude"]) if m["claude"] else None
            self._pub = pc if pc and pc.vivant() else p
        return self._pub

    # --- le monde du jour -----------------------------------------------------------------------------------
    def meteo(self, f, jour):
        """Meteo reelle de sa ville (open-meteo.com, sans cle : seules la position et la date sont envoyees)."""
        try:
            lat, lon = float(f["lat"]), float(f["lon"])
        except (KeyError, TypeError, ValueError):
            return ""
        from .http import request
        q = urllib.parse.urlencode({"latitude": round(lat, 2), "longitude": round(lon, 2), "timezone": "auto", "start_date": jour, "end_date": jour,
                                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum"})
        try:
            d = request("GET", "https://api.open-meteo.com/v1/forecast?" + q, timeout=20, retries=1)["daily"]
            mots = METEO.get(int(d["weather_code"][0]), "temps variable")
            return f"{mots}, de {round(d['temperature_2m_min'][0])} à {round(d['temperature_2m_max'][0])} °C" + (f", {round(d['precipitation_sum'][0])} mm de pluie" if (d["precipitation_sum"][0] or 0) >= 1 else "")
        except Exception:
            return ""

    def monde(self, f, jour):
        j = Date.fromisoformat(jour)
        r = random.Random(f"{self.slug}|{jour}")
        fin = (j.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        fete = next((_c(x.get("nom"), 80) for x in f["fetes"] if isinstance(x, dict) and x.get("jour") == jour[5:]), "")
        return {"jour": f"{JOURS[j.weekday()]} {j.day} {MOIS[j.month - 1]} {j.year}", "meteo": self.meteo(f, jour), "fete": fete,
                "fin_mois": (fin - j).days, "imprevu": _c(r.choice(f["imprevus"]), 200) if f["imprevus"] and r.random() < 0.15 else "",
                "etincelle": r.choice(ETINCELLES) if r.random() < 0.3 else ""}

    def retour(self):
        """Ce que le proprietaire a garde des dernieres series de planches : des comptes seulement."""
        try:
            p = json.loads((self.data / "personnages" / self.slug / "biblio.json").read_text(encoding="utf-8")).get("planches") or {}
        except (OSError, ValueError):
            return []
        s = {}
        for nom, x in p.items():
            m = re.match(r"c_(\d+)_", nom)
            if m and isinstance(x, dict):
                t = s.setdefault(int(m.group(1)), [0, 0])
                t[0] += 1
                t[1] += bool(x.get("garde"))
        # une serie sans aucune image gardee n'est peut-etre pas encore triee : elle ne compte pas
        return [{"serie": k, "images": v[0], "gardees": v[1]} for k, v in sorted(s.items()) if v[1]][-3:]

    # --- ce qu'elle a en tete -------------------------------------------------------------------------------
    def contexte(self, f, jour, monde):
        c = self.casting()
        js = [x for x in self.journal() if x.get("date", "") < jour]
        l = [f"QUI ELLE EST\n{_c(c.get('nom'), 60)}, {_n(c.get('age'), 21, 99, 30)} ans. {_c(c.get('accroche'), 300)}",
             *(f"{lab} : {_c(f['socle'].get(k))}" for k, lab in SOCLE if f["socle"].get(k)),
             "\nSA VIE EN CE MOMENT", *(f"{lab} : {_c(f['vie'].get(k))}" for k, lab in VIE if f["vie"].get(k)),
             f"Elle habite {_c(f.get('ville'), 80)} ({_c(f.get('pays'), 60)})." if f.get("ville") else "",
             f"Niveau le plus osé qu'elle ait déjà fait : {f['niveau_atteint']} sur {NIVEAU_MAX}.",
             "Ses lieux : " + " ; ".join(_c(str(x).split("|")[0], 60) for x in c.get("lieux") or []) + ".",
             *(f"Garde-robe {lab} : {_c(f['garde_robes'].get(k), 400)}" for k, lab in (("jours", "de tous les jours"), ("achetee", "achetée avec l'argent des abonnés")) if f["garde_robes"].get(k))]
        if f["durables"]:
            l += ["\nCE QU'ELLE N'OUBLIERA PAS", *(f"- {_c(x, 200)}" for x in f["durables"][-12:])]
        if js:
            l += ["\nSES DERNIERS JOURS", *(f"- {x['date']} : {_c(x.get('soir', {}).get('retenir'), 220)}{self._reperes(x)}" for x in js[-8:-1])]
            h = js[-1]
            l += [f"\nHIER ({h['date']})", _c(h.get("soir", {}).get("recit"), 1400) + self._reperes(h), "Ce que ça change pour aujourd'hui : " + _c(h.get("soir", {}).get("demain"), 300)]
        l += [f"\nAUJOURD'HUI\n{monde['jour']}." + (f" Météo : {monde['meteo']}." if monde["meteo"] else "") + (f" C'est {monde['fete']}." if monde["fete"] else "")
              + f" Fin du mois dans {monde['fin_mois']} jour(s)."]
        vide = 0
        for x in reversed(js):
            if x.get("bons"):
                break
            vide += 1
        if vide >= 2:
            l.append(f"Elle n'a fait aucun contenu depuis {vide} jours. Ses contenus sont son second revenu : elle sait qu'elle ne peut pas laisser traîner, "
                     "et aujourd'hui elle en fait au moins un, même petit, même vite, à sa façon.")
        r = self.retour()
        if r:
            l.append("Ses dernières séries de photos : " + " ; ".join(f"{x['gardees']} gardée(s) sur {x['images']}" for x in r) + ".")
        return "\n".join(x for x in l if x)

    @staticmethod
    def _reperes(j):
        """Trace neutre des contenus d'un jour, pour sa memoire : ni texte de scene ni carte."""
        b = [x for x in j.get("bons") or [] if isinstance(x, dict)]
        if not b:
            return " (aucun contenu ce jour-là)"
        return " (" + " ; ".join(f"{x.get('quoi')} {x.get('pour')} de niveau {x.get('niveau')}, {x.get('lieu')}"
                                + ("" if x.get("fait") is None else ", fait" if x.get("fait") else ", pas fait") for x in b) + ")"

    # --- une journee ----------------------------------------------------------------------------------------
    def _demander(self, p, sysm, question, cles, maxi=700):
        """Une question a la plume publique ; l'objet JSON rendu doit porter les cles demandees."""
        m, p = self.plume(), self.publique(p)
        for temp in (0.85, 0.5, 0.3):
            r = p.ecrire([{"id": "q", "modele": m["modele"], "quant": m["quant"], "max": maxi, "temp": temp,
                           "messages": [{"role": "system", "content": sysm}, {"role": "user", "content": question}]}]).get("q")
            j = _json(r)
            if j and all(k in j for k in cles):
                return j
        raise RuntimeError("la plume n'a pas rendu un objet lisible")

    def jour(self, p, jour, log=print, ecrivain=None, cartes=None, sans_ecrivain=False):
        f = self.fiche()
        if not f["socle"] or not f["vie"]:
            raise RuntimeError("fiche de vie vide : la générer ou la remplir d'abord")
        c = self.casting()
        monde = self.monde(f, jour)
        nivmax = min(NIVEAU_MAX, f["niveau_atteint"] + (1 if self._mur(f) else 0))
        ctx = self.contexte(f, jour, monde) + "\n\n"
        matin = self._demander(p, SYSTEME, ctx + Q_MATIN.replace("NIVMAX", str(nivmax)), ("pensee", "jauges", "prevu"))
        ja, pv = matin.get("jauges") if isinstance(matin.get("jauges"), dict) else {}, matin.get("prevu") if isinstance(matin.get("prevu"), dict) else {}
        jauges = {k: _n(ja.get(k)) for k in JAUGES} | {"humeur_mot": _c(ja.get("humeur_mot"), 30)}
        prevu = {"public": _c(pv.get("public"), 300), "payant": bool(pv.get("payant")), "niveau": _n(pv.get("niveau"), 1, nivmax, 1), "pourquoi": _c(pv.get("pourquoi"), 300)}
        log(f"vie : {self.slug} {jour} matin ecrit (energie {jauges['energie']}, humeur {jauges['humeur']}, envie {jauges['envie']}, argent {jauges['argent']})")
        et = " ".join(x for x in (f"Un imprévu lui tombe dessus : {monde['imprevu']}" if monde["imprevu"] else "", f"Il lui arrive aussi ceci : {monde['etincelle']}." if monde["etincelle"] else "") if x) \
            or "Rien de spécial ne vient troubler sa journée."
        pj = f"public : {prevu['public'] or 'rien'} ; payant : {'oui, niveau ' + str(prevu['niveau']) if prevu['payant'] else 'non'}"
        jr = self._demander(p, SYSTEME, ctx + Q_JOUR.replace("MATIN", _c(matin["pensee"], 1500)).replace("PREVU", pj).replace("ETINCELLE", et), ("pensee", "decision"), 500)
        log(f"vie : {self.slug} {jour} journee ecrite ({'elle change son plan' if jr.get('change') else 'plan garde'})")
        langue = {"fr": "en français", "en": "en anglais", "es": "en espagnol"}.get(str(c.get("langue")), "dans sa langue")
        soir = self._demander(p, SYSTEME, ctx + Q_SOIR.replace("MATIN", _c(matin["pensee"], 1500)).replace("JOUR", _c(jr["pensee"], 1200)).replace("DECISION", _c(jr["decision"], 300))
                              .replace("NIVMAX", str(nivmax)).replace("LANGUE", langue), ("recit", "retenir", "contenus"), 1100)
        lieux = [_c(str(x).split("|")[0], 60) for x in c.get("lieux") or []]
        bons = []
        for x in (soir.get("contenus") if isinstance(soir.get("contenus"), list) else [])[:2]:
            if not isinstance(x, dict):
                continue
            pour = "payant" if str(x.get("pour")).startswith("pay") else "public"
            niv = 1 if pour == "public" else _n(x.get("niveau"), 1, nivmax, 1)
            lieu = _c(x.get("lieu"), 60)
            bons.append({"quoi": "video" if str(x.get("quoi")).startswith("vid") else "photo", "pour": pour, "niveau": niv,
                         "lieu": next((l for l in lieux if l.lower() == lieu.lower()), lieu), "moment": _c(x.get("moment"), 30), "lumiere": _c(x.get("lumiere"), 120),
                         "humeur": _c(x.get("humeur"), 80), "cadrage": _c(x.get("cadrage"), 20), "tenue": _c(x.get("tenue"), 200) if niv == 1 else "",
                         "legende": _c(x.get("legende"), 400) if pour == "public" else "", "fait": True if niv == 1 else None})
        entree = {"date": jour, "monde": monde, "jauges": jauges, "prevu": prevu,
                  "matin": {"pensee": _c(matin["pensee"], 1500)}, "journee": {"pensee": _c(jr["pensee"], 1200), "change": bool(jr.get("change")), "decision": _c(jr["decision"], 300)},
                  "soir": {"recit": _c(soir["recit"], 1600), "retenir": _c(soir["retenir"], 240), "demain": _c(soir.get("demain"), 300)}, "bons": bons}
        log(f"vie : {self.slug} {jour} soir ecrit, {len(bons)} bon(s) : " + (", ".join(f"{b['quoi']} {b['pour']} niveau {b['niveau']}" for b in bons) or "aucun"))
        if _c(soir.get("marquant")):
            f["durables"] = (f["durables"] + [f"{jour} : {_c(soir['marquant'], 200)}"])[-40:]
        self.ecrire_jour(entree)
        self.commander(entree)
        if not sans_ecrivain:
            self.intime(p, f, entree, log, ecrivain, cartes)
            self.ecrire_jour(entree)
        haut = max([b["niveau"] for b in bons if b.get("fait")] or [0])
        if haut > f["niveau_atteint"]:
            f["niveau_atteint"] = haut
            f["durables"] = (f["durables"] + [f"{jour} : premier contenu de niveau {haut}"])[-40:]
        self.ecrire_fiche(f)
        return entree

    def commander(self, entree):
        """Un bon de tournage = une commande de script pour le scenariste (docs/agents.md, « Commandes de la Vie ») :
        data/vie/commandes/<slug>_<date>_<n>.json, tous publics. Une commande deja prise ou livree n'est pas reecrite."""
        d = self.commun / "commandes"
        d.mkdir(parents=True, exist_ok=True)
        for x in d.glob(f"{self.slug}_{entree['date']}_*.json"):  # journee repensee : les commandes pas encore prises sont retirees
            try:
                if json.loads(x.read_text(encoding="utf-8")).get("etat") == "a_ecrire":
                    x.unlink()
            except (OSError, ValueError):
                pass
        c = self.casting()
        for i, b in enumerate(entree["bons"]):
            fp = d / f"{self.slug}_{entree['date']}_{i + 1}.json"
            if fp.exists():
                continue
            fp.write_text(json.dumps({"id": fp.stem, "etat": "a_ecrire", "personnage": self.slug, "nom": _c(c.get("nom"), 60), "date_perso": entree["date"],
                                      **{k: b.get(k) for k in ("quoi", "pour", "niveau", "lieu", "moment", "lumiere", "humeur", "cadrage", "tenue", "legende")},
                                      # chemins seulement : le scenariste lit ces fichiers lui-meme, rien d'intime n'est recopie ici
                                      "volet_intime": f"server/data/personnages/{self.slug}/vie/intime/socle.txt" if (self.d / "intime" / "socle.txt").exists() else "",
                                      "journal_intime": f"server/data/personnages/{self.slug}/vie/intime/journal.jsonl" if (self.d / "intime" / "journal.jsonl").exists() else "",
                                      "humeur_du_jour": entree["jauges"].get("humeur_mot"), "meteo": entree["monde"].get("meteo"),
                                      "journee": {"matin": entree["matin"]["pensee"], "journee": entree["journee"]["pensee"], "soir": entree["soir"]["recit"]}},
                                     ensure_ascii=False, indent=1), encoding="utf-8")
            fp.chmod(0o666)

    def _mur(self, f):
        """Elle ne monte d'un niveau qu'apres « palier » contenus faits a son niveau actuel."""
        n = sum(1 for j in self.journal() for b in j.get("bons") or [] if b.get("fait") and b.get("niveau") == f["niveau_atteint"])
        return n >= f["palier"]

    # --- l'ecrivain -----------------------------------------------------------------------------------------
    def intime(self, p, f, entree, log, fichier_ecrivain=None, fichier_cartes=None):
        """Fait ecrire par l'ecrivain la scene et la suite du journal intime de chaque bon de niveau 2 ou plus.
        Les textes vont dans vie/intime/ ; seuls des reperes neutres reviennent dans le journal public."""
        todo = [(i, b) for i, b in enumerate(entree["bons"]) if b["niveau"] >= 2]
        if not todo:
            return
        e = self.ecrivain(fichier_ecrivain)
        if not _c(e.get("modele"), 200) or not str(e.get("consigne") or "").strip():
            log(f"vie : {self.slug} {entree['date']} : {len(todo)} contenu(s) en attente, l'emplacement de l'ecrivain est vide (modele ou consigne)")
            return
        d = self.d / "intime"
        (d / "scenes").mkdir(parents=True, exist_ok=True)
        try:
            socle = (d / "socle.txt").read_text(encoding="utf-8")[:6000]
        except OSError:
            socle = ""
        try:
            passe = [json.loads(l) for l in (d / "journal.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        except (OSError, ValueError):
            passe = []
        c = self.casting()
        cartes = self.cartes(fichier_cartes)
        for i, b in todo:
            dispo = [x for x in cartes if _n(x.get("niveau"), 1, NIVEAU_MAX, 1) <= b["niveau"] and x.get("actif", True)]
            msg = "\n".join(x for x in [
                f"PERSONNAGE\n{_c(c.get('nom'), 60)}, {_n(c.get('age'), 21, 99, 30)} ans. {_c(c.get('accroche'), 300)}",
                *(f"{lab} : {_c(f['socle'].get(k))}" for k, lab in SOCLE if f["socle"].get(k)),
                ("\nSON VOLET INTIME\n" + socle) if socle.strip() else "",
                ("\nSON JOURNAL INTIME (dernières entrées)\n" + "\n".join(f"- {x.get('date')} : {str(x.get('texte') or '')[:1500]}" for x in passe[-6:])) if passe else "",
                f"\nSA JOURNÉE DU {entree['monde']['jour']}\nLe matin : {entree['matin']['pensee']}\nDans la journée : {entree['journee']['pensee']}\nLe soir : {entree['soir']['recit']}",
                f"\nCONTENU À ÉCRIRE\n{b['quoi']} pour ses abonnés, niveau {b['niveau']} sur {NIVEAU_MAX}. Lieu : {b['lieu']}. Moment : {b['moment']}. Lumière : {b['lumiere']}. Humeur : {b['humeur']}. Cadrage : {b['cadrage']}.",
                ("\nCARTES DISPONIBLES (numéro : contenu)\n" + "\n".join(f"{x['n']} [{_c(x.get('categorie'), 30)}, niveau {x.get('niveau')}] : {str(x.get('texte') or '')[:600]}" for x in dispo)) if dispo else "",
                "\nFORME DE LA RÉPONSE (obligatoire, rien en dehors de ces trois blocs)\n<scene>le texte de la scène</scene>\n<journal>ce qu'elle écrit ce soir dans son journal intime</journal>\n"
                '<reperes>{"fait": true ou false, "cartes": [numéros des cartes utilisées], "duree_min": durée en minutes}</reperes>']
                if x)
            r = None
            for temp in (float(e.get("temp") or 0.9), 0.6):
                t = p.ecrire([{"id": "e", "modele": _c(e["modele"], 200), "quant": e.get("quant") or "", "max": _n(e.get("max"), 200, 3000, 1200), "temp": temp,
                               "messages": [{"role": "system", "content": str(e["consigne"])[:12000]}, {"role": "user", "content": msg}]}]).get("e") or ""
                sc, jo, rp = (re.search(rf"(?s)<{k}>(.*?)</{k}>", t) for k in ("scene", "journal", "reperes"))
                if sc and jo and sc.group(1).strip():
                    r = (sc.group(1).strip(), jo.group(1).strip(), _json(rp.group(1)) if rp else None)
                    break
            if not r:
                log(f"vie : {self.slug} {entree['date']} bon {i + 1} : l'ecrivain n'a pas rendu la forme demandee")
                continue
            (d / "scenes" / f"{entree['date']}_{i + 1}.txt").write_text(r[0], encoding="utf-8")
            passe.append({"date": entree["date"], "bon": i + 1, "texte": r[1]})
            (d / "journal.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in passe), encoding="utf-8")
            rp, nums = r[2] or {}, {int(x["n"]) for x in dispo}
            b["fait"] = bool(rp.get("fait", True))
            b["cartes"] = [int(x) for x in rp.get("cartes") or [] if str(x).isdigit() and int(x) in nums][:12]
            b["duree_min"] = _n(rp.get("duree_min"), 1, 600, 20)
            log(f"vie : {self.slug} {entree['date']} bon {i + 1} : ecrivain rendu ({len(r[0])} et {len(r[1])} caracteres, {len(b['cartes'])} carte(s), {'fait' if b['fait'] else 'pas fait'})")

    def proposer(self, p, n=4, log=print, fichier_ecrivain=None, fichier_cartes=None):
        """Fait proposer des cartes par l'ecrivain lui-meme (son modele, la consigne du proprietaire). Elles s'ajoutent a
        cartes.json, eteintes : le proprietaire relit, corrige et coche celles qu'il garde. Rien n'en est affiche."""
        e = self.ecrivain(fichier_ecrivain)
        if not _c(e.get("modele"), 200) or not str(e.get("consigne") or "").strip():
            raise RuntimeError("l'emplacement de l'écrivain est vide (modèle ou consigne)")
        f, c, n = self.fiche(), self.casting(), _n(n, 1, 8, 4)
        try:
            socle = (self.d / "intime" / "socle.txt").read_text(encoding="utf-8")[:6000]
        except OSError:
            socle = ""
        cartes = self.cartes(fichier_cartes)
        cats = "pose, acte, tenue, situation, lieu"
        msg = "\n".join(x for x in [
            f"PERSONNAGE\n{_c(c.get('nom'), 60)}, {_n(c.get('age'), 21, 99, 30)} ans. {_c(c.get('accroche'), 300)}",
            *(f"{lab} : {_c(f['socle'].get(k))}" for k, lab in SOCLE if f["socle"].get(k)),
            *(f"{lab} : {_c(f['vie'].get(k), 400)}" for k, lab in VIE if k in ("metier", "semaine", "activite") and f["vie"].get(k)),
            "Ses lieux : " + " ; ".join(_c(str(x).split("|")[0], 60) for x in c.get("lieux") or []) + ".",
            ("\nSON VOLET INTIME\n" + socle) if socle.strip() else "",
            ("\nCARTES DÉJÀ ÉCRITES (ne pas les répéter)\n" + "\n".join(f"{x.get('niveau')}|{_c(x.get('categorie'), 30)}|{str(x.get('texte') or '')[:300]}" for x in cartes[-60:])) if cartes else "",
            f"\nTRAVAIL DEMANDÉ\nTu ne rédiges pas de scène aujourd'hui : tu prépares tes cartes pour ce personnage. Une carte est une seule idée de contenu, en une phrase courte et concrète, "
            f"dans le ton de ta consigne. Écris {n} cartes pour chacun des niveaux 2 à {NIVEAU_MAX}, chaque niveau étant celui que ta consigne définit, en variant les catégories ({cats}).",
            "\nFORME DE LA RÉPONSE (obligatoire) : une carte par ligne, rien d'autre, sous la forme\nniveau|catégorie|texte de la carte"] if x)
        vus, neuf = {str(x.get("texte") or "").strip().lower() for x in cartes}, []
        for temp in (float(e.get("temp") or 0.9), 0.6):
            t = p.ecrire([{"id": "c", "modele": _c(e["modele"], 200), "quant": e.get("quant") or "", "max": 300 + 90 * n * (NIVEAU_MAX - 1), "temp": temp,
                           "messages": [{"role": "system", "content": str(e["consigne"])[:12000]}, {"role": "user", "content": msg}]}]).get("c") or ""
            for l in t.splitlines():
                m = re.match(r"\s*[-*•]?\s*(?:niveau\s*)?(\d)\s*\|\s*([^|]{2,20}?)\s*\|\s*(.{8,600})$", l.strip(), re.I)
                if not m or not 2 <= int(m.group(1)) <= NIVEAU_MAX or m.group(3).strip().lower() in vus:
                    continue
                cat = m.group(2).strip().lower()
                vus.add(m.group(3).strip().lower())
                neuf.append({"niveau": int(m.group(1)), "categorie": cat if cat in cats.split(", ") else "autre", "texte": m.group(3).strip(), "actif": False})
            if len(neuf) >= n:
                break
        suiv = max([int(x["n"]) for x in cartes] or [0]) + 1
        for i, x in enumerate(neuf):
            x["n"] = suiv + i
        if neuf:
            self.commun.mkdir(parents=True, exist_ok=True)
            Path(fichier_cartes or self.commun / "cartes.json").write_text(json.dumps(cartes + neuf, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"vie : {self.slug} : {len(neuf)} carte(s) proposee(s) par l'ecrivain, a relire et a cocher (" + ", ".join(f"niveau {k} : {sum(1 for x in neuf if x['niveau'] == k)}" for k in range(2, NIVEAU_MAX + 1)) + ")")

    # --- fiche de vie generee -------------------------------------------------------------------------------
    def generer(self, p, log=print):
        c = self.casting()
        fi = c.get("fiche") if isinstance(c.get("fiche"), dict) else {}
        cast = "\n".join(x for x in [f"{_c(c.get('nom'), 60)}, {_n(c.get('age'), 21, 99, 30)} ans. {_c(c.get('accroche'), 300)}",
                                      *(_c(fi.get(k), 1500) for k in ("identite",) if fi.get(k)),  # les autres cases du casting peuvent porter de l'intime : la plume publique ne les lit pas
                                      _c((c.get("ecriture") or {}).get("ton"), 300),
                                      "Ses lieux : " + " ; ".join(_c(str(x).split("|")[0], 60) for x in c.get("lieux") or [])] if x)
        try:  # vie/notes.txt : ce que le proprietaire a deja decide pour elle, a respecter a la lettre
            notes = _c((self.d / "notes.txt").read_text(encoding="utf-8"), 3000)
        except OSError:
            notes = ""
        if notes:
            cast += "\n\nDÉJÀ DÉCIDÉ POUR ELLE (à respecter à la lettre, ne rien contredire)\n" + notes
        j = self._demander(p, "Tu es scénariste. Tu réponds uniquement par l'objet JSON demandé, sans aucun texte autour.", Q_FICHE.replace("CASTING", cast), ("socle", "vie"), 1800)
        f = self.fiche()
        for k in ("ville", "pays"):
            f[k] = _c(j.get(k), 80)
        for k in ("lat", "lon"):
            try:
                f[k] = round(float(j.get(k)), 3)
            except (TypeError, ValueError):
                f.pop(k, None)
        for bloc, cles in (("socle", SOCLE), ("vie", VIE)):
            f[bloc] = {k: _c((j.get(bloc) or {}).get(k)) for k, _ in cles}
        g = j.get("garde_robes") if isinstance(j.get("garde_robes"), dict) else {}
        f["garde_robes"] = {k: _c(g.get(k), 600) for k in ("jours", "achetee")}
        f["imprevus"] = [_c(x, 200) for x in j.get("imprevus") or [] if _c(x)][:20]
        f["fetes"] = [{"jour": _c(x.get("jour"), 5), "nom": _c(x.get("nom"), 80)} for x in j.get("fetes") or [] if isinstance(x, dict) and re.fullmatch(r"\d\d-\d\d", _c(x.get("jour"), 5))][:30]
        f["generee"] = time.strftime("%Y-%m-%d")
        self.ecrire_fiche(f)
        log(f"vie : {self.slug} fiche de vie generee ({len(f['imprevus'])} imprevus, {len(f['fetes'])} fetes)")
        return f


def commande(a, cfg, log=print):
    """python -m pilot vie <slug> [--generer] [--jours N] [--debut AAAA-MM-JJ] : un pod pour tout, supprime a la fin."""
    c = Cerveau(a.data, a.slug)
    debut = Date.fromisoformat(a.debut) if a.debut else Date.today()
    p = pl.Plume(cfg, a.data, log)
    try:
        log("vie : pensee ecrite par " + ("Claude (abonnement, sans pod)" if isinstance(c.publique(p), pl.PlumeClaude) else "le modele ouvert du pod"))
        if a.generer:
            c.generer(p, log)
        if getattr(a, "proposer", 0):
            c.proposer(p, a.proposer, log, a.ecrivain, a.cartes)
        for n in range(max(0, min(31, a.jours))):
            c.jour(p, (debut + timedelta(days=n)).isoformat(), log, a.ecrivain, a.cartes, a.sans_ecrivain)
    finally:
        p.fermer()
        log(f"vie : termine, {p.cout()} $")
