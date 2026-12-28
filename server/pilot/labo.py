"""Labo : lance un script de reconnaissance ou d'essai sur un pod a lui, suit son journal, rapporte ses fichiers, supprime le pod.

Sert a essayer un modele que le studio n'a pas (sur le disque temporaire du pod : rien ne reste sur le volume) ou a mesurer le
volume. Le script ecrit ce qu'il veut rapporter dans $OUT (petits fichiers : textes, images, clips) ; ses lignes « LABO: ... » sont
recopiees dans le journal du pilote. Le pod est toujours supprime, le delai est borne, la depense passe par le registre commun."""
import base64
import json
import os
import secrets
import time
from pathlib import Path

from . import runpod

PREFIX = "girls-ai-"
RACINE = "girls-ai-labo"   # sur le volume : un dossier par lancement (script, journal, petites sorties), efface au bout d'un jour par un lancement suivant
RUN = """#!/bin/bash
export OUT=/workspace/%(d)s/out IN=/workspace/%(d)s/in LABO_TMP=/root/girls-ai-labo
find /workspace/%(racine)s -mindepth 1 -maxdepth 1 -type d -mmin +1440 -exec rm -rf {} + 2>/dev/null
mkdir -p $OUT $LABO_TMP
bash /workspace/%(d)s/script.sh
"""


def lancer(a, cfg, log):
    from . import sonimage as si
    from .http import _ctx, request
    script = Path(a.script).read_text(encoding="utf-8")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    infra = {**cfg["infra"], "container_disk_gb": max(60, min(int(a.disque), 250))}
    if a.cartes:
        infra["gpu_types"] = [x.strip() for x in a.cartes.split(",") if x.strip()]
    delai = max(5, min(int(a.delai), 90))  # le filet (reap) supprime les pods du projet au-dela de la session ordinaire
    jtok = secrets.token_urlsafe(24)
    H = {"Authorization": f"token {jtok}"}
    t0, pod_id, cost, code = time.time(), None, 0, None
    D = f"{RACINE}/r{int(t0)}_{secrets.token_hex(2)}"  # deux lancements en meme temps ne se marchent pas dessus

    def api(m, p, d=None, essais=None, **k):
        for _ in range(essais or (10 if m != "GET" else 1)):
            try:
                return request(m, f"https://{pod_id}-8888.proxy.runpod.net/api/{p}", data=d, headers=H, **k)
            except Exception as e:
                err = e
                if "404" not in str(e):
                    break
                time.sleep(10)
        raise err

    def texte(p):
        return api("GET", f"contents/{D}/{p}?content=1&format=text", retries=1)["content"]

    try:
        pod_id, cost, gpu = runpod.create_pod(infra, f"{PREFIX}labo-{int(t0)}", env={"JUPYTER_PASSWORD": jtok} | {k: os.environ[k] for k in (a.env or []) if os.environ.get(k)})
        t0 = time.time()
        log(f"pod {pod_id} cree ({gpu}, {cost} $/h, disque {infra['container_disk_gb']} Go, delai {delai} min)")
        for _ in range(60):
            try:
                api("GET", "contents?content=0", timeout=15, retries=1)
                break
            except Exception:
                time.sleep(10)
        else:
            raise RuntimeError("Jupyter n'a pas demarre")
        for dossier in (RACINE, D):
            for _ in range(8):
                try:
                    api("GET", f"contents/{dossier}?content=0", retries=1)
                    break
                except Exception:
                    try:
                        api("PUT", f"contents/{dossier}", {"type": "directory"}, essais=1, retries=1)
                        break
                    except Exception:
                        time.sleep(10)
            else:
                raise RuntimeError(f"dossier {dossier} inaccessible sur le volume")
        api("PUT", f"contents/{D}/script.sh", {"type": "file", "format": "text", "content": script})
        try:
            api("PUT", f"contents/{D}/in", {"type": "directory"}, essais=1, retries=1)
        except Exception:
            pass
        for f in a.fichier or []:  # fichiers d'entree du script (images de depart, liste d'essais) : dans /workspace/girls-ai-labo/in/
            f = Path(f)
            api("PUT", f"contents/{D}/in/{f.name}", {"type": "file", "format": "base64", "content": base64.b64encode(f.read_bytes()).decode()}, timeout=300)
        api("PUT", f"contents/{D}/run.sh", {"type": "file", "format": "text", "content": RUN % {"d": D, "racine": RACINE}})
        for x in ("fin", "run.log"):
            try:
                api("DELETE", f"contents/{D}/{x}", essais=1, retries=1)
            except Exception:
                pass
        ordre = f"(nohup sh -c 'bash /workspace/{D}/run.sh > /workspace/{D}/run.log 2>&1; echo $? > /workspace/{D}/fin' >/dev/null 2>&1 &)\r"
        for _ in range(3):
            term = api("POST", "terminals")["name"]
            si.ws_envoyer(f"{pod_id}-8888.proxy.runpod.net", f"/terminals/websocket/{term}", H, json.dumps(["stdin", ordre]), _ctx)
            time.sleep(10)
            try:
                api("GET", f"contents/{D}/run.log?content=0", essais=3, retries=1)
                break
            except Exception:
                log("le script n'a pas demarre, nouvel essai")
        else:
            raise RuntimeError("le script n'a pas demarre sur le pod")
        journal, vu = "", set()
        while time.time() - t0 < delai * 60:
            time.sleep(15)
            try:
                journal = texte("run.log")
                for l in journal.replace("\r", "\n").splitlines():
                    if l.startswith("LABO:") and l not in vu:
                        vu.add(l)
                        log(l[5:].strip()[:300])
            except Exception:
                pass
            try:
                code = texte("fin").strip()
                break
            except Exception:
                pass
        (out / "run.log").write_text(journal, encoding="utf-8")
        try:  # les sorties du script : petits fichiers seulement
            for f in api("GET", f"contents/{D}/out?content=1", retries=1).get("content") or []:
                if f.get("type") == "file" and (f.get("size") or 0) < 60e6:
                    x = api("GET", f"contents/{D}/out/{f['name']}?content=1&format=base64", retries=1, timeout=300)
                    (out / f["name"]).write_bytes(base64.b64decode(x["content"]))
                    log(f"rapporte : {f['name']} ({round((f.get('size') or 0) / 1e6, 1)} Mo)")
        except Exception as e:
            log(f"sorties non rapportees : {str(e)[:120]}")
        if code != "0":
            for l in journal.strip().replace("\r", "\n").splitlines()[-15:]:
                log("  | " + l[:220])
            raise RuntimeError("delai depasse" if code is None else f"script en echec (code {code})")
    finally:
        if pod_id:
            try:
                runpod.delete_pod(pod_id)
                log(f"pod {pod_id} supprime")
            except Exception as e:
                log(f"ATTENTION : suppression du pod {pod_id} echouee : {e}")
        mn = round((time.time() - t0) / 60, 1)
        log(f"rapport : {json.dumps({'minutes': mn, 'cost_usd': round(mn / 60 * (cost or 0), 2), 'code': code})}")
    return 0
