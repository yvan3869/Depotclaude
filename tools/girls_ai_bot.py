#!/usr/bin/env python3
"""Telecommande du studio girls-ai pour l'agent du proprietaire (son bot) et pour l'assistant.

    python3 tools/girls_ai_bot.py etat                      # file d'attente, depense du jour, messages en attente
    python3 tools/girls_ai_bot.py boite [--moi bot] [--tout]  # messages qui m'attendent (ou tous)
    python3 tools/girls_ai_bot.py dire --pour proprietaire|assistant|bot [--suite m0003] [--sujet "..."] "texte"
    python3 tools/girls_ai_bot.py clore m0003
    python3 tools/girls_ai_bot.py planches luz --n 8 [--tenue "..."] [--poses fichier.txt] [--adultes]
                                           [--lora nom:force ...] [--force 1.1] [--peau 2] [--angles corps] [--varier]
    python3 tools/girls_ai_bot.py loras [--video]           # LoRA chargees, d'image ou de clip (nom court:force conseillee)
    python3 tools/girls_ai_bot.py serie luz [numero]        # images d'une serie (chemins) et choix du proprietaire
    python3 tools/girls_ai_bot.py court fiche.json          # lancer une petite sequence (image + 1 a 3 clips)
    python3 tools/girls_ai_bot.py courts [id]               # sequences faites : etat, chemins des fichiers, note du proprietaire
    python3 tools/girls_ai_bot.py personnages               # personnages du studio (nom court a ecrire dans une fiche)
    python3 tools/girls_ai_bot.py refs                      # videos modeles du proprietaire : chemins et mesures

Regles : docs/agents.md, section « Telecommande et boite de messages ». La cle d'acces est lue dans server/.env et n'est jamais affichee."""
import argparse
import json
import os
import sys
import time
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
    """LoRA chargees sur le volume : nom court (a passer a --lora ou dans une fiche), force conseillee, intitule, categorie."""
    L = [x for x in appel("/api/h/etat").get("retenues") or [] if x.get("chargee") and x.get("volume") is not False and x.get("famille") != "qwenedit"
         and (x.get("famille") == "wan22") == a.video]
    print(f"{len(L)} LoRA {'de clip (video)' if a.video else 'd image'} chargee(s) ; quatre au plus par lancement :")
    for x in L:
        print(f"{x.get('catalogue')}:{x.get('strength', 1.0)}  # {x.get('label') or ''} ({x.get('cat') or ''})")


def c_veille(a):
    v = appel("/api/h/veille")
    print(f"releve du {time.strftime('%d/%m %H:%M', time.localtime(v['t']))} (refait toutes les douze heures) ; « NOUVEAU » : apparu depuis moins de trois jours")
    for s in v["surveilles"]:
        print(f"{s['base']} (modele que le studio n'a pas) : {'au moins ' if s['plafond'] else ''}{s['loras']} LoRA, dont {s['adultes']} pour adultes ; {s['mois']} sorties depuis un mois")
    print("modeles de base, d'apres les 200 dernieres LoRA publiees : " + " ; ".join(f"{'NOUVEAU ' if x['nouveau'] else ''}{x['base']} {x['n']}{' (au studio)' if x['studio'] else ''}" for x in v["bases"]))
    print("derniers modeles utilisables dans ComfyUI (Comfy-Org) : " + " ; ".join(f"{'NOUVEAU ' if x['nouveau'] else ''}{x['nom'].replace('Comfy-Org/', '')} ({x['date']})" for x in v["comfy"]))
    def ligne(x):
        return (f"  {'NOUVEAU ' if x['nouveau'] else ''}{x['titre']} | {x['auteur']} | {x['date']} | {x['mo']} Mo | {x['telechargements']} telech."
                f"{' | adultes' if x['adulte'] else ''}{' | deja retenue' if x.get('retenue') else ''} | {x['page']}")
    for k, L in v["loras"].items():
        L = [x for x in L if x["nouveau"] or a.tout]
        print(f"LoRA recentes, {v['familles'].get(k, k)} : {len(L)}")
        for x in L:
            if not a.faits:
                print(ligne(x))
    L = [x for x in v["complets"] if x["nouveau"] or a.tout]
    print(f"modeles complets Wan 2.2 (remplacent le Wan du studio ; a demander a l'assistant) : {len(L)}")
    for x in L:
        if not a.faits:
            print(ligne(x))
    for e in v["erreurs"]:
        print(f"ATTENTION : {e}")


def c_court(a):
    j, _ = depense()
    if j >= PLAFOND_BOT:
        sys.exit(f"REFUS : depense du jour {j:.2f} $, plafond de la telecommande {PLAFOND_BOT:.0f} $ atteint. Reprendre demain ou demander au proprietaire.")
    try:
        b = json.loads(Path(a.fiche).read_text(encoding="utf-8"))
    except (OSError, ValueError) as x:
        sys.exit(f"REFUS : fiche illisible ({type(x).__name__}) : un fichier JSON, voir docs/agents.md")
    if not isinstance(b, dict):
        sys.exit("REFUS : la fiche est un objet JSON")
    b = {k: b.get(k) for k in ("personnage", "libre", "titre", "image", "clips", "loras", "adultes", "force", "seed", "epreuves", "depart", "moteur", "son", "lent", "refs", "mouvement", "format", "fidele", "rapide")} | {"par": a.de, "hd": False}
    r = appel("/api/c/lancer", b)
    if r.get("epreuves"):
        print(f"epreuves {r['id']} lancees : {r['epreuves']} image(s), sans video. Compter 3 a 5 minutes.")
        print(f"ensuite, pour animer la numero N : une fiche avec \"depart\": \"{r['id']}/N\" et ses \"clips\"")
    else:
        print(f"court {r['id']} lance : {r['clips']} clip(s). Compter 5 a 10 minutes.")
    print(f"suivre : python3 tools/girls_ai_bot.py courts {r['id']}")


def c_courts(a):
    F = appel("/api/c/faits")
    L = F["courts"]
    if not a.id and F.get("mouvements"):
        print("videos de mouvement deposees par le proprietaire (fiche : \"mouvement\": \"<nom>\") : " + ", ".join(f"{m['nom']} ({m['mo']} Mo)" for m in F["mouvements"]))
    for c in [x for x in L if not a.id or x["id"] == a.id][: 1 if a.id else 15]:
        quoi = (f"epreuves : {c['epreuves']} image(s) demandees, {len(c['images'])} faites" if c.get("epreuves")
                else f"{c['clips']} clip(s) demandes, {len(c['clips_faits'])} faits" + (f", depart : epreuve {c['depart_de']}" if c.get("depart_de") else ""))
        print(f"{c['id']} | {c['personnage']} | {c['date']} | par {c['par']} | {c['etat']} | {quoi}"
              f" | note du proprietaire : {c['note'] or '-'}{' | gardee' if c['garde'] else ''}{' | ' + format(c['usd'], '.2f') + ' $' if c['usd'] else ''}")
        if a.id:
            base = f"{RACINE}/server/data/courts/{c['id']}"
            for i, n in enumerate(c["images"]):
                print(f"  epreuve {n[-5]} (pour l'animer : \"depart\": \"{c['id']}/{n[-5]}\") : {base}/media/{n}")
            for n in [] if c["images"] else [c["depart"], *c["clips_faits"], c["sequence"]]:
                if n:
                    print(f"  {base}/media/{n}")
            if c["clips_faits"]:
                e = _env()
                try:
                    urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                        f"http://{e.get('TS_IP') or '127.0.0.1'}:8790/cfile/{c['id']}/planche.jpg?t={e.get('TRIAGE_TOKEN', '')}", timeout=150).read()
                    print(f"  deroule en douze images (dans l'ordre, quatre par rangee) : {base}/media/planche.jpg")
                except OSError:
                    pass
            print(f"  fiche et avis du proprietaire : {base}/fiche.json")
            for l in c["suivi"] if c["etat"] != "terminé" else []:
                print(f"  journal : {l}")
    if not L:
        print("aucune sequence")


def c_personnages(a):
    L = appel("/api/c/etat")["personnages"]
    print(f"{len(L)} personnage(s). Ne travailler que sur ceux que le proprietaire designe :")
    for p in L:
        print(f"  {p['slug']}  # {p['nom']}")


def c_refs(a):
    d = RACINE / "server/data/vie/references"
    L = sorted(x for x in d.glob("ref_*") if x.is_file()) if d.is_dir() else []
    print(f"{len(L)} video(s) modele(s) deposee(s) par le proprietaire :")
    e = _env()
    for x in L:
        print(f"  {x}")
        try:  # planche de douze images dans l'ordre, fabriquee a la demande par le studio
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                f"http://{e.get('TS_IP') or '127.0.0.1'}:8790/vfile/{x.name}.planche.jpg?t={e.get('TRIAGE_TOKEN', '')}", timeout=200).read()
            print(f"    deroule en douze images : {d}/vignettes/{x.name}.planche.jpg")
        except OSError:
            print("    deroule en douze images : indisponible")
    for n, quoi in (("notes.json", "notes du proprietaire (ce qu'il aime dans chaque video)"), ("mesures_cadrage.json", "mesures de cadrage (assistant)"), ("mesures.json", "mesures de duree, plans, mouvement, lumiere, son (assistant)")):
        if (d / n).exists():
            print(f"{quoi} : {d / n}")
    print("Ces videos servent de modele pour la mise en scene (cadrage, rythme, position). Elles ne servent jamais a reproduire une personne reelle.")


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
    x = s.add_parser("loras"); x.add_argument("slug", nargs="?"); x.add_argument("--video", action="store_true"); x.set_defaults(f=c_loras)
    x = s.add_parser("veille"); x.add_argument("--tout", action="store_true"); x.add_argument("--faits", action="store_true"); x.set_defaults(f=c_veille)
    x = s.add_parser("court"); x.add_argument("fiche"); x.add_argument("--de", default="bot", choices=["bot", "assistant"]); x.set_defaults(f=c_court)
    x = s.add_parser("courts"); x.add_argument("id", nargs="?"); x.set_defaults(f=c_courts)
    s.add_parser("refs").set_defaults(f=c_refs)
    s.add_parser("personnages").set_defaults(f=c_personnages)
    x = s.add_parser("serie"); x.add_argument("slug"); x.add_argument("numero", nargs="?", type=int); x.set_defaults(f=c_serie)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
