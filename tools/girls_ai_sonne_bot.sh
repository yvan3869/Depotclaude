#!/bin/bash
# Sonnette du studio girls-ai : reveille l'agent du proprietaire (scenariobot, OpenClaw) pour qu'il lise sa boite de messages.
# Aucun texte libre ne passe par ici : le contenu est dans la boite (page Vie, onglet « Messages »), que le proprietaire voit.
# Ne modifie rien dans OpenClaw : un simple tour de conversation de l'agent. Sa reponse arrive dans la boite, et la fin de son
# tour est envoyee au proprietaire sur sa messagerie (--deliver) : sans cela il ne voyait rien de ce que son agent faisait.
export PATH=/home/debian/.nvm/versions/node/v26.12.1/bin:$PATH
exec timeout 600 openclaw agent --agent scenariobot --timeout 540 --deliver -m "Sonnette du studio girls-ai : un message t'attend dans ta boite. Lis-la et reponds-y : cd /home/debian/Depotclaude && python3 tools/girls_ai_bot.py boite . Regles : docs/agents.md, section « Telecommande et boite de messages ». La boite est tous publics. Ce que tu ecris a la fin de ce tour est envoye au proprietaire sur votre messagerie : termine par quelques lignes pour lui (ce que tu as recu, ce que tu as fait, ce que tu attends de lui), et joins les images que tu dois lui montrer."
