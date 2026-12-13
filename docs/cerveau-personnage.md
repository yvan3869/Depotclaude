# Le cerveau d'un personnage

Decide avec le proprietaire le 13/12/2026. Rien n'est encore construit : ce document fixe le plan.

## But

Chaque personnage est une creatrice de contenus de charme qui a un metier et une vie, et qui vend du contenu a ses abonnes
pour arrondir ses fins de mois. Elle doit faire des choix, vivre des choses et gerer son activite, et tout doit evoluer
logiquement d'une semaine a l'autre. Le proprietaire valide ; il ne porte plus la personnalite dans sa tete.

## Partage des roles (inchange)

- L'assistant construit toute la chaine et ecrit le contenu tous publics ou suggestif.
- Les mots explicites, les poses explicites, le choix des LoRA pour adultes : le proprietaire.
- Nouveau, meme regle que pour les LoRA : le modele de texte de l'ecrivain est choisi par le proprietaire, sa consigne est
  ecrite par le proprietaire, et l'assistant ne lit jamais ce que l'ecrivain ecrit (il n'en controle que la forme).
- Personnages adultes et fictifs, presentes comme crees par IA ; aucune personne reelle.

## Les pieces

1. **Fiche de vie** (par personnage, generee puis corrigee dans la page) : semaine type autour du metier, but d'argent,
   facon de vivre son activite, deux garde-robes (tous les jours / achetee avec l'argent des abonnes), lieux, limites.
   Pour Luz, version validee : stand jusqu'a 16 h, six jours sur sept, ferme le lundi ; contenus en fin d'apres-midi, le soir,
   le samedi soir, grosses seances le lundi ; but : refaire le toit avant les pluies, puis racheter l'emplacement du stand ;
   « un second stand », sans honte ; la chambre louee en ville sert aux seances payantes.
2. **Etage « patronne »** (assistant) : caractere, memoire, planning de la semaine (gratuit pour attirer, payant, rythme),
   niveau de chaque contenu (les cinq temps), apprentissage d'apres ce que le proprietaire garde et, plus tard, ce qui se vend.
3. **Cartes** (proprietaire) : une pose, un acte, une tenue ou une situation, avec ses mots ; chaque carte a un numero, un
   niveau et une categorie. La patronne choisit et combine par numero, sans lire le texte des cartes de niveau adulte.
4. **Ecrivain** : modele de texte ouvert sur RunPod, hors ComfyUI (lance comme le controleur). Il recoit le plan (date, lieu,
   niveau, numeros de cartes), relit le journal intime, ecrit le texte de la scene, puis complete le journal intime.
5. **Deux journaux** : le journal de sa vie (assistant, lisible par tous) et le journal intime (ecrivain ; le proprietaire
   peut le lire et le corriger ; l'assistant ne l'ouvre pas). Ils sont relies par des reperes neutres : date, lieu, niveau,
   numeros de cartes, images gardees.
6. **Juge d'images** : modele de vision sur RunPod ; questions oui/non, une question par fait, deux temoins (un oui certain,
   un non certain), reponse entre 0,3 et 0,85 = « ne sait pas ». Il trie, fait refaire les ratees, et se regle sur les choix
   « garde » du proprietaire. L'assistant n'en recoit que des comptes.

## Ordre de construction

1. Juge (essaye d'abord sur des images habillees).
2. Fiche de vie de Luz et journal de sa vie.
3. Page des cartes.
4. Emplacement de l'ecrivain et case de sa consigne (essaye avec un texte sage sur `girls_ai_essai`), journal intime.
5. Boucle complete : planning, scenes, images, juge, journaux.

Reporte par le proprietaire : la discussion avec les abonnes.

## Ce que disent deja ses choix (series 108 a 110 de Luz)

18 planches gardees sur 36, dont 17 de dos ou de trois quarts dos ; aucun portrait ni plan de face garde. Attention : la LoRA
complete a besoin aussi de faces et de portraits.

## Ce qui fait d'elle une personne (13/12/2026)

Trois couches, de la plus stable a la plus changeante. Chaque matin la machine met a jour la couche rapide, puis la patronne
decide de la journee a partir des trois.

**1. Le socle (ne change presque jamais)** : origines et famille, enfance, ce qui l'a menee la ; temperament (pour Luz :
directe, joueuse, gourmande, deteste qu'on la presse) ; valeurs et fiertes ; rapport a son corps, a l'argent, au regard des
autres ; gouts (musique, nourriture, vetements) ; petites manies et defauts ; peurs ; limites.

**2. La vie en cours (change sur des semaines)** : son but d'argent et ou elle en est ; son travail et ses saisons (haute
saison touristique, saison des pluies) ; ses relations (amis, famille, voisins, une histoire qui commence ou finit) ; sa
confiance comme creatrice (debutante prudente, puis plus sure d'elle) ; ses envies du moment et ses projets ; ce que ses
abonnes aiment d'elle ; son niveau atteint et ce qu'elle n'a pas encore ose.

**3. L'etat du jour (change chaque jour)** : des jauges chiffrees de 0 a 10, tenues par l'assistant :
- energie (fatigue du stand, sommeil, lendemain de fete, jours du cycle ou elle leve le pied) ;
- humeur (joyeuse, agacee, melancolique, fiere) avec sa cause du jour ;
- envie (son desir du moment : monte avec une rencontre, un compliment, une bonne journee ; retombe apres une grosse seance) ;
- pression d'argent (loyer qui approche, journee sans clients, palier atteint) ;
- sociabilite (envie de voir du monde ou de rester seule) ;
- et les faits du jour : meteo, jour de la semaine, un evenement tire au sort (un client drole, une panne, une invitation).

**Comment ca decide.** Les jauges et la vie en cours donnent : quoi poster en public (une humeur, une anecdote du stand, une
photo), s'il y a un contenu payant ce jour-la, a quel niveau (envie et confiance hautes : plus ose ; fatigue : rien, ou du
tres doux), dans quel lieu, avec quelle garde-robe, seule ou non. La patronne choisit alors les cartes par numero et passe
le plan a l'ecrivain. Regles de bon sens : pas deux jours identiques, des jours sans rien, une montee progressive, et des
consequences (une grosse soiree fatigue le lendemain ; un bon mois la rend genereuse et audacieuse).

**Ce qui la rend vraie.** Des contradictions (elle veut de l'argent mais ferme trop tot), des habitudes, des jours ou elle
n'a pas envie, des choses qu'elle refuse, des souvenirs qui reviennent, et un cap qui avance.

**Partage.** L'assistant ecrit le socle public, la vie en cours, les jauges et les evenements. Le volet intime du socle et de
la vie en cours (ses gouts, son histoire, ses envies precises) est ecrit par le proprietaire ou par l'ecrivain, dans des cases
que l'assistant ne lit pas ; la jauge « envie » et le niveau restent des chiffres.

## Le raisonnement : elle pense, on ne calcule pas à sa place (13/12/2026)

Demande du propriétaire : lui donner le raisonnement naturel d'une vraie personne
qui serait comme elle, avec sa spontanéité, son caractère et ce qui l'influence de
l'extérieur ; tout cela se traduit en contenus.

Principe : les jauges ne décident pas. Elles sont le résumé de ce qu'elle a pensé.
Le moteur est une **pensée à la première personne**, écrite par le modèle de texte
qui joue son rôle.

### Ce qu'elle reçoit avant de penser

1. Qui elle est (socle) et où elle en est (vie en cours).
2. Sa mémoire : hier en détail, la semaine en résumé, les faits marquants gardés
   pour toujours (première vente, dispute, voyage).
3. Le monde du jour, pris dans le réel quand c'est possible : météo de sa ville,
   jour de la semaine, fêtes et saisons du pays, fin de mois.
4. Un imprévu tiré au sort, rare et petit (panne, invitation, client drôle, amie
   qui débarque).
5. Le retour de son activité : ce qui a plu, ce qui s'est vendu, ce qui a fait
   un flop, en chiffres.

### Trois moments de pensée par jour

- **Le matin** : comment elle se sent, ce qu'elle a envie de faire, ce qu'elle
  prévoit.
- **Dans la journée** : une impulsion possible, non prévue le matin (une belle
  lumière, un compliment, un coup de cafard). C'est la spontanéité : elle peut
  changer d'avis, annuler, improviser.
- **Le soir** : ce qui s'est vraiment passé, ce qu'elle en retient, ce que ça
  change pour demain. C'est ce texte qui entre au journal.

### Ce qui sort de sa pensée

Une décision, sous forme de bon de tournage : quoi (rien, photo, vidéo), pour qui
(public ou payant), où, quand, quelle lumière, quelle tenue, quelle humeur, quel
niveau, quelles cartes. L'humeur colore le rendu : expression, énergie, cadrage
(selfie pris sur le vif ou pose soignée), légende.

### Garde-fous de vraisemblance

- Son caractère pèse plus que la logique : elle peut faire le choix qui ne
  l'arrange pas.
- Pas de saut de niveau sans raison écrite dans le journal.
- Une habitude se voit (ses lieux, ses heures, ses tics de langage).
- Rien ne se répète à l'identique ; un refus reste possible chaque jour.

### Couture entre les deux plumes

Sa pensée publique est écrite par l'étage patronne. Elle est transmise telle
quelle à l'écrivain, qui écrit la suite intime de la même pensée, dans le même
ton. Le sens est unique : l'écrivain lit la partie publique, l'assistant ne lit
jamais la partie intime et ne reçoit en retour que des repères neutres (niveau,
numéros de cartes, lieu, durée, « fait » ou « pas fait »).

## Ce qui est construit (13/12/2026)

- `server/pilot/plume.py` : le pod du modèle de texte, hors ComfyUI (`girls-ai-plume-…`, dossier
  `/workspace/girls-ai-plume` du volume, venv enfant, cartes de 32 Go). Le script du pod garde le modèle chargé et
  ne journalise que des comptes, jamais un texte écrit.
- `server/pilot/cerveau.py` : la pensée en trois moments (matin, journée, soir), les jauges, le monde du jour (météo
  réelle par open-meteo.com, fêtes, fin de mois, imprévu et étincelle tirés au sort), la mémoire (hier en entier, la
  semaine en une ligne par jour, les faits durables), les bons de tournage, la montée de niveau par paliers, la fiche
  de vie générée, et l'appel de l'écrivain.
- `python -m pilot vie <slug> [--generer] [--jours N] [--debut AAAA-MM-JJ]` : un pod pour tout, supprimé à la fin.
- Espace « Vie » (`/vie`, `tools/triage/vie.py`, `vie.html`) : Journal, Fiche de vie, Cartes, Écrivain.
- Plume publique : `mistralai/Mistral-Nemo-Instruct-2407` (Apache 2.0) ; remplaçable par `data/vie/plume.json`.

Fichiers : `data/personnages/<slug>/vie/fiche.json`, `journal.jsonl`, `intime/socle.txt`, `intime/journal.jsonl`,
`intime/scenes/` ; `data/vie/ecrivain.json` (modèle, consigne), `data/vie/cartes.json`.

Règle tenue par le code : la route `/api/v/etat` ne rend que le public et des comptes ; `/api/v/prive` rend la
consigne, le texte des cartes, le volet et le journal intimes et les scènes : l'assistant ne l'appelle pas et
n'ouvre pas le dossier `intime/` ni `data/vie/ecrivain.json` ni `data/vie/cartes.json`.

Un contenu de niveau 1 est entièrement décidé par la plume publique (tenue, légende). À partir du niveau 2, la plume
publique ne fixe que le cadre (lieu, moment, lumière, humeur, cadrage, niveau) ; l'écrivain choisit les cartes, écrit
la scène et le journal intime, et ne rend au journal public que : fait ou non, numéros de cartes, durée.

Reste à faire : brancher un bon de tournage sur le tournage lui-même (série de planches ou script de vidéo), le juge
d'images réglé sur les choix « garde », le retour des ventes et des publications dans sa mémoire, le lancement
quotidien automatique.
