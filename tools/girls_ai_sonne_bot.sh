#!/bin/bash
# Sonnette du studio girls-ai : reveille l'agent du proprietaire (scenariobot, OpenClaw) pour qu'il lise sa boite de messages.
# Aucun texte libre ne passe par ici : le contenu est dans la boite (page Vie, onglet « Messages »), que le proprietaire voit.
# Ne modifie rien dans OpenClaw : un simple tour de conversation de l'agent. Sa reponse s'affiche et arrive dans la boite.
export PATH=/home/debian/.nvm/versions/node/v26.12.1/bin:$PATH
exec timeout 600 openclaw agent --agent scenariobot --timeout 540 -m "Sonnette du studio girls-ai : un message t'attend dans ta boite. Lis-la et reponds-y : cd /home/debian/Depotclaude && python3 tools/girls_ai_bot.py boite . Regles : docs/agents.md, section « Telecommande et boite de messages ». La boite est tous publics."
