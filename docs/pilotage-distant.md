# Piloter RunPod depuis un autre poste (session Windows)

Pour la session Claude du poste Windows du proprietaire. Le serveur Oracle reste le studio (pages, file, journal des
depenses) ; le poste Windows peut lancer ses propres pods avec le meme code et les memes cles.

## 1. Le code
- Depot `Depotclaude`, branche `claude/synthetic-artificial-woman-xmbnp0`. Tout le pilote est dans `server/pilot/`
  (Python 3.11+, une seule dependance : `pip install pyyaml` ; `ffmpeg` dans le PATH pour les montages).
- Clonage : par HTTPS avec `gh` connecte si le poste n'a pas de cle SSH GitHub (cas de chrysoperla).
- Reglages non secrets dans `persona/production.yaml` (modele de pod, volume `lea-models`, cartes, plafond).
- A lire avant de lancer : `docs/agents.md` (regles), `server/pilot/labo.py` et `tools/labo/*.sh` (essais sur un pod
  ephemere), `docs/journal-projet.md` (ce qui a ete fait, mesures, couts).

## 2. Les cles
- Elles vivent dans `server/.env` (jamais dans git, jamais affichees, jamais recopiees dans une conversation).
- La session du serveur les remet par un lien a usage unique, joignable seulement sur le reseau Tailscale. Enregistrer
  la reponse telle quelle dans `server/.env` du depot clone, sans l'afficher :
  `curl.exe -fsS -o server\.env "<lien recu>"`
- Contenu : `RUNPOD_API_KEY`, `CIVITAI_TOKEN`, `TS_IP` et `TRIAGE_TOKEN` (adresse et jeton du studio).
- Le pilote lit les variables d'environnement. Sous PowerShell, les charger dans le processus sans les afficher :
  `Get-Content server\.env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object { $n,$v = $_ -split '=',2; Set-Item "Env:$n" $v }`
- Ajouter `$Env:DATA_DIR = "<dossier local>"` (sorties et journal local des depenses) et
  `$Env:GPU_DAILY_CAP_USD = "8"` (plafond du poste Windows).

## 3. Lancer
Depuis `server\` : `python -m pilot <commande>`.
- `pods` : pods du compte. `depenses` : depense du jour vue de ce poste. `reap` : supprime les pods du projet trop anciens.
- `labo <script.sh> --out <dossier> --disque 100 --delai 45 --fichier <entree>` : pod ephemere, modeles sur son disque
  temporaire, fichiers rapportes, pod toujours supprime. Exemples : `tools/labo/h3_essai.sh`, `tools/labo/ltx25_essai.sh`.
- Sous Windows (29/12/2026, Python 3.12) : `pods` et `depenses` repondent ; aucun `labo` encore lance de ce poste.
  `ffmpeg` absent du PATH de chrysoperla : a installer avant un montage.

## 4. Ne pas se marcher dessus
Avant chaque lancement, des deux cotes :
1. `python -m pilot pods` : si un pod `girls-ai-...` existe deja et n'est pas a soi, attendre ou demander.
2. Cote Windows, etat du studio (file et calcul en cours), sans afficher le jeton :
   `curl.exe -fsS "http://$Env:TS_IP`:8790/api/c/faits?t=$Env:TRIAGE_TOKEN"`
3. Cote Windows, poser `$Env:GIRLS_AI_POSTE = "win"` : les pods s'appellent alors `girls-ai-win-...` et on sait a qui
   ils sont.
Le poste Windows peut etre eteint : le serveur ne l'attend jamais. Un pod `girls-ai-win-` de plus de deux heures est
tenu pour orphelin et peut etre supprime par le serveur.

## 5. Regles (identiques des deux cotes)
- Chaque depense GPU est annoncee et plafonnee ; jamais de pod sans arret automatique ; toujours supprimer le pod.
- Les depenses du poste Windows ne sont pas vues par le journal du serveur : les annoncer au proprietaire, et a la
  session du serveur (nom `studio`) par un message court (pod, duree, cout).
- Volume `lea-models` presque plein : ne rien y installer, ne rien y effacer ; travailler sur le disque temporaire du pod.
- Ne pas toucher aux LoRA, jeux d'entrainement et reglages du proprietaire.
- Bornes fixes : personnages adultes et fictifs, jamais une personne reelle (`docs/compliance.md`).
