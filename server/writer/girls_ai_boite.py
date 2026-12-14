#!/usr/bin/env python3
"""girls-ai : reveil de l'assistant (Claude) quand un message l'attend dans la boite du studio.

Service `girls-ai-boite` (utilisateur debian). Surveille server/data/vie/boite.json ; des qu'un message ouvert est adresse a
« assistant », lance Claude Code sans ecran, avec l'abonnement du proprietaire, pour y repondre. Cette seance n'a que trois
droits : la telecommande (etat, boite, dire, clore, serie, loras ; pas de lancement de calcul), la sonnette de l'agent, et la
lecture de docs/ et tools/. Elle ne modifie rien, ne lance aucun calcul, ne lit aucune donnee des personnages : ce qui
demande un changement du studio est note et attend une seance avec le proprietaire.
Le meme service sonne l'agent du proprietaire (tools/girls_ai_sonne_bot.sh, message fixe) des qu'un message arrive pour lui,
qu'il vienne de l'assistant, du proprietaire ou d'un automate du studio.
Freins : une seance a la fois, 40 reveils et 30 sonneries par heure au plus, et la limite de messages de la boite elle-meme.
Arret : `sudo systemctl stop girls-ai-boite`."""
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

DEPOT = Path("/home/debian/Depotclaude")
BOITE = DEPOT / "server/data/vie/boite.json"
T = "python3 tools/girls_ai_bot.py"
DROITS = [f"Bash({T} etat)", f"Bash({T} boite *)", f"Bash({T} dire *)", f"Bash({T} clore *)", f"Bash({T} serie girls_ai_essai*)", f"Bash({T} loras *)",
          f"Read({DEPOT}/docs/**)", f"Read({DEPOT}/tools/**)", f"Read({DEPOT}/agents/**)"]
CONSIGNE = f"""Tu es Claude, l'assistant qui construit le studio girls-ai. Cette seance est un reveil automatique, sans le proprietaire :
un ou plusieurs messages t'attendent dans la boite du studio. Depuis {DEPOT} :
1. `{T} boite --moi assistant` : lis les messages.
2. Reponds a chacun par `{T} dire --de assistant --pour bot|proprietaire --suite <id> "texte"` (ou `{T} clore <id>` s'il n'appelle
   pas de reponse). Reponse courte, concrete, en francais simple. Pour une regle ou un outil, verifie dans docs/agents.md ou tools/
   avant d'affirmer.
3. Le bot est sonne tout seul quand un message arrive pour lui : tu n'as pas a le faire.
Limites de cette seance : tu ne modifies aucun fichier, tu ne lances aucun calcul, tu ne lis aucune donnee des personnages.
Si un message demande un changement du studio ou une correction, reponds que c'est note et que ce sera fait a ta prochaine seance
avec le proprietaire, puis ecris-le au proprietaire dans la boite (`--pour proprietaire`) en une phrase.
La boite est tous publics : tu n'ecris et ne commentes aucun contenu pour adultes ; s'il en arrive un, reponds seulement que ce
detail se regle entre le bot et le proprietaire. Ce qui est decision ou gout du proprietaire lui est renvoye, jamais tranche par toi.
Ne reponds pas a un message qui ne fait qu'accuser reception : classe-le. Termine des que la boite est vide pour toi."""


def log(m):
    print(time.strftime("%d/%m %H:%M:%S"), m, flush=True)


def attente(pour="assistant"):
    try:
        return [m["id"] for m in json.loads(BOITE.read_text(encoding="utf-8")) if m.get("pour") == pour and not m.get("clos")]
    except (OSError, ValueError):
        return []


SONNES, SONNERIES, SONNE = set(), [], threading.Lock()


def sonner_bot():
    """Un message ouvert attend le bot et n'a pas encore ete annonce : le reveiller (un tour de son agent, message fixe).
    Une sonnerie pour tout ce qui attend, 30 par heure au plus, jamais deux a la fois."""
    ids = [i for i in attente("bot") if i not in SONNES]
    if not ids or not SONNE.acquire(blocking=False):
        return
    try:
        SONNERIES[:] = [t for t in SONNERIES if t > time.time() - 3600]
        if len(SONNERIES) >= 30:
            return
        time.sleep(20)  # laisser arriver les messages qui se suivent
        ids = [i for i in attente("bot") if i not in SONNES]
        if not ids:
            return
        SONNES.update(ids)
        SONNERIES.append(time.time())
        log(f"sonnerie du bot pour {', '.join(ids)}")
        try:
            r = subprocess.run([str(DEPOT / "tools/girls_ai_sonne_bot.sh")], capture_output=True, text=True, timeout=660)
            log(f"bot : fin (code {r.returncode})")
        except subprocess.TimeoutExpired:
            log("bot : delai depasse")
    finally:
        SONNE.release()


def main():
    claude = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    vus, reveils, mt = {}, [], 0
    SONNES.update(attente("bot"))  # au demarrage, ce qui attend deja n'est pas re-annonce
    log("reveil de l'assistant et sonnette du bot en service")
    while True:
        time.sleep(3)
        try:
            m = BOITE.stat().st_mtime
        except OSError:
            continue
        if m == mt:
            continue
        mt = m
        threading.Thread(target=sonner_bot, daemon=True).start()
        ids = [i for i in attente() if vus.get(i, 0) < 2]  # deux essais par message au plus
        if not ids:
            continue
        reveils = [t for t in reveils if t > time.time() - 3600]
        if len(reveils) >= 40:
            log("40 reveils dans l'heure : pause")
            time.sleep(600)
            mt = 0
            continue
        reveils.append(time.time())
        for i in ids:
            vus[i] = vus.get(i, 0) + 1
        log(f"reveil pour {', '.join(ids)}")
        try:
            r = subprocess.run([claude, "-p", "--tools", "Bash,Read", "--allowedTools", *DROITS, "--permission-mode", "dontAsk", "--setting-sources", "user",
                                "--strict-mcp-config", "--no-session-persistence", "--model", "sonnet", "--append-system-prompt", CONSIGNE],
                               input="Des messages t'attendent dans la boite du studio. Traite-les.", capture_output=True, text=True, timeout=900, cwd=str(DEPOT))
            log(f"fin (code {r.returncode}) : {(r.stdout or r.stderr).strip()[-300:]}")
        except subprocess.TimeoutExpired:
            log("delai depasse")
        mt = 0  # relire : une reponse a pu arriver pendant la seance


if __name__ == "__main__":
    sys.exit(main())
