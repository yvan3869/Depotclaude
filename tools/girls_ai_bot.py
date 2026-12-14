#!/usr/bin/env python3
"""Telecommande du studio girls-ai pour l'agent du proprietaire (son bot) et pour l'assistant.

    python3 tools/girls_ai_bot.py etat                      # file d'attente, depense du jour, messages en attente
    python3 tools/girls_ai_bot.py boite [--moi bot] [--tout]  # messages qui m'attendent (ou tous)
    python3 tools/girls_ai_bot.py dire --pour proprietaire|assistant|bot [--suite m0003] [--sujet "..."] "texte"
    python3 tools/girls_ai_bot.py clore m0003
    python3 tools/girls_ai_bot.py planches luz --n 8 [--tenue "..."] [--poses fichier.txt] [--adultes]
                                           [--lora nom:force ...] [--force 1.1] [--peau 2] [--angles corps] [--varier]
    python3 tools/girls_ai_bot.py loras luz                 # LoRA en plus utilisables (nom court:force conseillee)
    python3 tools/girls_ai_bot.py serie luz [numero]        # images d'une serie (chemins) et choix du proprietaire

Regles : docs/agents.md, section « Telecommande et boite de messages ». La cle d'acces est lue dans server/.env et n'est jamais affichee."""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(os.environ.get("GIRLS_AI_DEPOT") or Path(__file__).resolve().parent.parent)
PLAFOND_BOT = 8.0   # dollars : au-dela de cette depense du jour (toutes sources), la telecommande ne lance plus rien
N_MAX = 16          # planches par serie lancee d'ici


def _env():
    out = {}
    for l in (RACINE / "server" / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in l and not l.lstrip().startswith("#"):
            k, v = l.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def appel(chemin, data=None, file_ok=False):
    e = _env()
    sep = "&" if "?" in chemin else "?"
    req = urllib.request.Request(f"http://{e.get('TS_IP') or '127.0.0.1'}:8790{chemin}{sep}t={e.get('TRIAGE_TOKEN', '')}",
                                 data=json.dumps(data).encode() if data is not None else None, headers={"Content-Type": "application/json"})
    try:
        # appel direct, sans passer par un relais (proxy) de l'environnement : le studio est sur ce serveur
        return json.loads(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=60).read())
    except urllib.error.HTTPError as x:  # le message du studio, jamais l'adresse (elle porte la cle)
        try:
            msg = json.loads(x.read()).get("error") or f"refus {x.code}"
        except ValueError:
            msg = f"refus {x.code}"
        if file_ok and msg.startswith("Mis en file"):  # un calcul tourne : le lancement attend son tour, ce n'est pas un refus
            return {"file": msg}
        sys.exit(f"REFUS : {msg}")
    except OSError:
        sys.exit("REFUS : studio injoignable")


def depense():
    d = appel("/api/a/etat").get("depense") or {}
    return float(d.get("jour") or 0), float(d.get("plafond") or 0)


def c_etat(a):
    e = appel("/api/a/etat")
    j, p = depense()
    f = e.get("file") or {}
    att = f.get("attente") if isinstance(f, dict) else f
    print(f"calcul en cours : {'oui' if e.get('occupe') else 'non'} ; en file : {len(att or [])}")
    print(f"depense du jour : {j:.2f} $ (plafond du studio {p:.0f} $, plafond de la telecommande {PLAFOND_BOT:.0f} $)")
    L = appel("/api/v/boite")["messages"]
    for q in ("bot", "assistant", "proprietaire"):
        print(f"messages en attente pour {q} : {sum(1 for m in L if m['pour'] == q and not m['clos'])}")


def c_boite(a):
    L = [m for m in appel("/api/v/boite")["messages"] if a.tout or (m["pour"] == a.moi and not m["clos"])]
    if not L:
        print("aucun message en attente")
    for m in L:
        print(f"--- {m['id']} | de {m['de']} pour {m['pour']}{' | reponse a ' + m['suite'] if m['suite'] else ''}{' | classe' if m['clos'] else ''}")
        if m["sujet"]:
            print(f"sujet : {m['sujet']}")
        print(m["texte"])


def c_dire(a):
    r = appel("/api/v/boite", {"de": a.de, "pour": a.pour, "sujet": a.sujet, "texte": a.texte, "suite": a.suite})
    print(f"message {r['id']} depose pour {a.pour}")


def c_clore(a):
    appel("/api/v/boite/clore", {"id": a.id})
    print(f"{a.id} classe")


def derniere(d):
    """Numero de la derniere serie, d'apres les noms des images (c_<serie>_<nn>.png). Les reglages des series ne sont jamais affiches."""
    return max([int(x["nom"].split("_")[1]) for x in d.get("planches") or [] if x["nom"].startswith("c_")] or [0])


def c_planches(a):
    j, _ = depense()
    if j >= PLAFOND_BOT:
        sys.exit(f"REFUS : depense du jour {j:.2f} $, plafond de la telecommande {PLAFOND_BOT:.0f} $ atteint. Reprendre demain ou demander au proprietaire.")
    poses = [l.strip() for l in Path(a.poses).read_text(encoding="utf-8").splitlines() if l.strip()] if a.poses else []
    b = {"slug": a.slug, "n": max(4, min(a.n, N_MAX)), "tenue": a.tenue, "nsfw": a.adultes, "poses": poses, "loras": a.lora or [],
         "angles": a.angles, "varier": a.varier}
    if a.force:
        b["force"] = a.force
    if a.peau:
        b["peau"] = a.peau
    r = appel("/api/a/b/planches", b, file_ok=True)
    print(f"demande : {b['n']} planches, {len(poses)} pose(s) fournie(s), {len(b['loras'])} LoRA en plus")
    if r.get("file"):
        print(f"{r['file']}. Son numero de serie sera le dernier quand elle aura tourne.")
    else:
        print(f"serie lancee : la precedente etait la {derniere(appel(f'/api/a/b?slug={a.slug}'))}")
    print(f"suivre : python3 tools/girls_ai_bot.py etat ; puis : python3 tools/girls_ai_bot.py serie {a.slug}")


def c_loras(a):
    """LoRA en plus utilisables dans une serie de planches : nom court (a passer a --lora), intitule, force conseillee."""
    L = [x for x in appel(f"/api/a/b?slug={a.slug}").get("loras") or [] if x.get("famille") not in ("wan22", "qwenedit")]
    print(f"{len(L)} LoRA en plus utilisable(s), quatre au plus par serie :")
    for x in L:
        print(f"{x.get('name')}:{x.get('strength', 1.0)}  # {x.get('label') or ''}")


def c_serie(a):
    d = appel(f"/api/a/b?slug={a.slug}")
    n = a.numero or derniere(d)
    L = [x for x in d.get("planches") or [] if x["nom"].startswith(f"c_{n}_")]
    print(f"serie {n} : {len(L)} image(s), {sum(1 for x in L if x['garde'])} gardee(s) par le proprietaire" + (" ; calcul en cours" if d.get("occupe") else ""))
    for x in L:
        print(f"{RACINE}/server/data/personnages/{a.slug}/{x['nom']}  {'gardee' if x['garde'] else '-'}")


def main():
    p = argparse.ArgumentParser(description="Telecommande du studio girls-ai")
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("etat").set_defaults(f=c_etat)
    x = s.add_parser("boite"); x.add_argument("--moi", default="bot", choices=["bot", "assistant", "proprietaire"]); x.add_argument("--tout", action="store_true"); x.set_defaults(f=c_boite)
    x = s.add_parser("dire"); x.add_argument("--de", default="bot", choices=["bot", "assistant"]); x.add_argument("--pour", required=True, choices=["bot", "assistant", "proprietaire"])
    x.add_argument("--suite", default=""); x.add_argument("--sujet", default=""); x.add_argument("texte"); x.set_defaults(f=c_dire)
    x = s.add_parser("clore"); x.add_argument("id"); x.set_defaults(f=c_clore)
    x = s.add_parser("planches"); x.add_argument("slug"); x.add_argument("--n", type=int, default=8); x.add_argument("--tenue", default="")
    x.add_argument("--poses", default=""); x.add_argument("--adultes", action="store_true"); x.add_argument("--lora", action="append")
    x.add_argument("--force", type=float, default=0); x.add_argument("--peau", type=int, default=0); x.add_argument("--angles", default="", choices=["", "corps", "face"])
    x.add_argument("--varier", action="store_true"); x.set_defaults(f=c_planches)
    x = s.add_parser("loras"); x.add_argument("slug"); x.set_defaults(f=c_loras)
    x = s.add_parser("serie"); x.add_argument("slug"); x.add_argument("numero", nargs="?", type=int); x.set_defaults(f=c_serie)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
