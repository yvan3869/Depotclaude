#!/usr/bin/env python3
"""girls-ai : reveil de l'assistant (Claude) quand un message l'attend dans la boite du studio.

Service `girls-ai-boite` (utilisateur debian). Surveille server/data/vie/boite.json ; des qu'un message ouvert est adresse a
« assistant », lance Claude Code sans ecran, avec l'abonnement du proprietaire, pour y repondre. Cette seance n'a que trois
droits : la telecommande (etat, boite, dire, clore, serie, loras ; pas de lancement de calcul), la sonnette de l'agent, et la
lecture de docs/ et tools/. Elle ne modifie rien, ne lance aucun calcul, ne lit aucune donnee des personnages : ce qui
demande un changement du studio est note et attend une seance avec le proprietaire.
Freins : une seance a la fois, 40 reveils par heure au plus, et la limite de messages de la boite elle-meme.
Arret : `sudo systemctl stop girls-ai-boite`."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

DEPOT = Path("/home/debian/Depotclaude")
BOITE = DEPOT / "server/data/vie/boite.json"
T = "python3 tools/girls_ai_bot.py"
DROITS = [f"Bash({T} etat)", f"Bash({T} boite *)", f"Bash({T} dire *)", f"Bash({T} clore *)", f"Bash({T} serie girls_ai_essai*)", f"Bash({T} loras *)",
          f"Bash({DEPOT}/tools/girls_ai_sonne_bot.sh)", f"Read({DEPOT}/docs/**)", f"Read({DEPOT}/tools/**)", f"Read({DEPOT}/agents/**)"]
CONSIGNE = f"""Tu es Claude, l'assistant qui construit le studio girls-ai. Cette seance est un reveil automatique, sans le proprietaire :
un ou plusieurs messages t'attendent dans la boite du studio. Depuis {DEPOT} :
1. `{T} boite --moi assistant` : lis les messages.
2. Reponds a chacun par `{T} dire --de assistant --pour bot|proprietaire --suite <id> "texte"` (ou `{T} clore <id>` s'il n'appelle
   pas de reponse). Reponse courte, concrete, en francais simple. Pour une regle ou un outil, verifie dans docs/agents.md ou tools/
   avant d'affirmer.
3. Si tu as ecrit au bot et que tu attends sa suite, sonne-le une fois : `{DEPOT}/tools/girls_ai_sonne_bot.sh`.
Limites de cette seance : tu ne modifies aucun fichier, tu ne lances aucun calcul, tu ne lis aucune donnee des personnages.
Si un message demande un changement du studio ou une correction, reponds que c'est note et que ce sera fait a ta prochaine seance
avec le proprietaire, puis ecris-le au proprietaire dans la boite (`--pour proprietaire`) en une phrase.
La boite est tous publics : tu n'ecris et ne commentes aucun contenu pour adultes ; s'il en arrive un, reponds seulement que ce
detail se regle entre le bot et le proprietaire. Ce qui est decision ou gout du proprietaire lui est renvoye, jamais tranche par toi.
Ne reponds pas a un message qui ne fait qu'accuser reception : classe-le. Termine des que la boite est vide pour toi."""


def log(m):
    print(time.strftime("%d/%m %H:%M:%S"), m, flush=True)


def attente():
    try:
        return [m["id"] for m in json.loads(BOITE.read_text(encoding="utf-8")) if m.get("pour") == "assistant" and not m.get("clos")]
    except (OSError, ValueError):
        return []


def main():
    claude = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    vus, reveils, mt = {}, [], 0
    log("reveil de l'assistant en service")
    while True:
        time.sleep(3)
        try:
            m = BOITE.stat().st_mtime
        except OSError:
            continue
        if m == mt:
            continue
        mt = m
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
