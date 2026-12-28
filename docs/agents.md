# Piloter la generation depuis un autre agent (14/11/2026, revu le 15/11 : verificateur, video entiere deposee d'un coup, fiches de personnage, skills)

Fiche destinee a un agent installe sur le serveur Oracle (par exemple OpenClaw) et configure par le
proprietaire. L'agent ecrit des fichiers de plans. Il les livre a la Production, qui
les importe ; le proprietaire les tourne et les monte (voie normale), ou il lance lui-meme le pilote pour un essai,
dont les images arrivent dans le Tri. Rien n'est publie sans validation du proprietaire.

## Vocabulaire
Les memes mots servent dans les pages, dans les fichiers et dans les echanges avec le proprietaire. Ce sont ceux
d'une production audiovisuelle (convention du 15/11/2026). Les noms techniques ne changent pas : adresses des pages
(`/atelier`, `/hub`, `/test`, `/tri`, `/social`), dossier `server/jobs/atelier/`, bloc `atelier:` et champs des fichiers.

Les lieux du studio :

| Nom | Adresse | Ce qu'on y fait | Ancien nom |
|---|---|---|---|
| Studio | `/` | L'accueil. | |
| Production | `/atelier` | Un projet, du script a la video montee. Quatre etapes par temps : Preparation, Decoupage (les scenes), Tournage (images et clips), Montage. | Atelier |
| Casting | `/atelier#/persos` | Les personnages et leurs fiches de casting. | Personnages |
| Materiel | `/hub` | Modeles et LoRA : les chercher, les retenir, les charger. Leurs reglages (force, mots, LoRA par defaut de chaque temps) : `/atelier#/loras`. | Hub, Bibliotheque de LoRA |
| Essais | `/test` | Essais d'image hors projet. | Test |
| Rushes | `/tri` | Tri de ce qui a ete tourne. | Tri |
| Diffusion | `/social` | Publications tous publics des comptes. | Reseaux |

Les metiers : le **scenariste** ecrit les scripts ; le **directeur de casting** ecrit les fiches de casting ; la
**production** (les pages et le pilote) tourne et monte ; le **proprietaire** decide, choisit les prises et valide.

Les objets :

| Terme | Sens |
|---|---|
| Projet | Une video entiere : l'idee, le pitch, les textes de publication et les cinq temps. Numerote `pNNNN`. |
| Idee | La phrase de depart, avant ecriture. |
| Pitch | Le resume du projet en une ou deux phrases, une fois l'idee retenue. |
| Temps | Une des cinq parties du projet : 1 accroche, 2 montee, 3 devoile, 4 chaud, 5 final. |
| Scene | Une unite d'un temps : une image, un mouvement eventuel, un texte a l'ecran. |
| Script | Le fichier du scenariste, place dans `server/jobs/atelier/` : une video entiere, les cinq temps. D'anciens passages disent "depot" ou "fichier de plans". |
| Plan | La scene vue du cote du scenariste : une entree de `shots` dans son script. Un plan importe devient une scene. |
| Fiche de casting | La fiche d'un personnage, ecrite par le directeur de casting, placee dans `server/jobs/atelier/personnages/`. |
| Prise | Un resultat calcule pour une scene (image ou clip). Il peut y en avoir plusieurs ; le proprietaire choisit. Pour les images, chaque lancement en calcule trois par scene ; un controle automatique note chacune sur 10 en la comparant a la description de la scene (`pilot serie`, `server/pilot/controle.py`). Une scene dont aucune image ne depasse 4 est refaite toute seule, deux fois au plus. La mieux notee est proposee, le proprietaire garde le choix. |
| Montage | La video finale d'un temps, en versions numerotees. |
| Fiche de continuite | Ce qui ne change pas d'une image a l'autre dans un projet : lieu, tenue, coiffure, lumiere, point de vue. Bloc `continuite`. |
| Image de reference | L'image d'une scene dont les autres images du projet sont tirees par retouche. Champ `reference`. |
| Reglages des LoRA | Page `/atelier#/loras` (ancienne "bibliotheque") : les LoRA du catalogue, leur presence sur le volume, et les LoRA par defaut de chaque temps. |
| Materiel | Page `/hub` (ancien "hub") : catalogue Civitai et Hugging Face par modele de base et par categorie, LoRA retenues, chargement sur le volume, veille des modeles. |
| Categorie d'une LoRA | Ce qu'elle apporte (realisme, smartphone, peau, lumiere, pose, mouvement, vitesse, tenue, corps, nu, porno, autre). Elle fixe le premier temps ou la LoRA est admise. |
| Raccord | Lien d'une scene avec la precedente du meme temps : `coupe`, `continu` ou `arrivee`. |
| Date du personnage | Date fictive du projet : le jour ou le personnage vit la scene. Champ `date_perso`, `AAAA-MM-JJ`. |
| Contexte du moment | Une ligne libre du proprietaire sur ce que le personnage vit ces jours-la. Champ `contexte`. |
| Dates reelles | `cree` et `modifie` dans `projet.json` : quand le projet a ete cree et modifie sur le serveur. Sans effet sur le contenu. |

Ne pas dire "sequence" ni "phase" pour un temps, ni "lot" pour un projet, ni "atelier", "hub", "tri" ou "depot" pour un lieu ou un script.

## Regles
- Personnages fictifs et clairement adultes ; aucune ressemblance avec une personne reelle, aucune
  photo de personne reelle en entree (`docs/compliance.md`, regle 1).
- Plafond GPU commun a tous les lanceurs : 7,50 $ par jour (heure de Paris), applique par le pilote
  lui-meme. Au-dela, le pilote refuse de creer un pod (message "plafond GPU du jour atteint").
  Ne pas contourner : le plafond se change seulement par le proprietaire (`infra.daily_cap_usd`
  dans `persona/production.yaml`).
- **Tenue dans les temps 2 a 5** : chaque `still` de ces temps dit ce qu'elle porte ou ne porte plus a cet
  instant, plan apres plan (la tenue part de celle du temps 1 et se defait). La `tenue` de la fiche de continuite ne
  vaut que pour le temps 1 : elle n'est jamais ajoutee aux temps 2 a 4. Un plan qui ne dit rien de la tenue est une faute :
  **le depot entier est refuse** (message "plan X : dans les temps 2 a 4, still dit ce qu'elle porte..."). Ecrire
  "wearing ...", "naked", "topless" ou nommer le vetement. Seul un plan en raccord `continu` en est dispense. Ne pas ecrire "nsfw" : la Production l'ajoute a chaque `still` de ces temps.
- Un seul lancement a la fois. Ne jamais redemarrer le conteneur `triage`.
- Ne rien modifier hors de `server/jobs/` (fichiers de plans de l'agent, dont `server/jobs/atelier/`).
- Verifier chaque script avant de l'annoncer : `python3 tools/triage/verifier.py <fichier>` (voir "Verifier un script").
  Le reste du depot et `server/data/` se lisent, ils ne s'ecrivent pas.

## Un projet en cinq temps
Chaque video est un projet de l'Atelier (page `/atelier` du studio), decoupe en cinq temps qui se
suivent dans le meme decor et la meme tenue :

| Temps | Contenu | Public | Registre |
|---|---|---|---|
| 1. Accroche | teaser de 15 a 20 s, 3 scenes environ, coupe avant la suite, appel a l'action | reseaux, tous publics | suggestif au plus : il doit passer la moderation des reseaux |
| 2. Montee | la suite du teaser, un cran plus loin a chaque scene, sans appel a l'action | gratuit ou abonnes : il sert a convertir | suggestif pousse (lingerie, nu suggere), rien d'explicite |
| 3. Devoile | la suite, nudite montree | abonnes ou paiement bas | nudite explicite, sans acte ; fixe par le proprietaire |
| 4. Chaud | premier moment chaud | prive, paiement a l'unite | explicite ; fixe par le proprietaire |
| 5. Final | second moment chaud, puis le final, puis un plan calme qui ferme la video | prive, paiement a l'unite | explicite ; fixe par le proprietaire |

Chaque temps a ses scenes, ses images, ses clips et son montage (`final_vN.mp4` pour le temps 1,
`final_t2_vN.mp4`, `final_t3_vN.mp4`, `final_t4_vN.mp4`, `final_t5_vN.mp4`).

**Changement du 16/11/2026 (modele `2026-11-16b`) : cinq temps, script court aux temps 4 et 5.** Les temps 1 a 3
ne changent pas. Le temps 4 est le premier moment chaud ; le temps 5 est le second, suivi du final, puis d'un plan
calme qui ferme toujours la video. Les projets deja ecrits en quatre temps restent lisibles tels quels (leur temps 4
reste leur fin) ; un fichier nouveau s'ecrit en `2026-11-16b`.

Aux temps 4 et 5, chaque plan qui a sa propre image dit son `moment` :

| `moment` | Ce que c'est | Ce que le plan ecrit |
|---|---|---|
| `acte` | une position tenue | `acte` (la position, quelques mots anglais, 80 caracteres au plus), `pose.cadrage` et `pose.regard`, `still` (expression, ce qu'elle porte encore), `retire`, et `autres` si quelqu'un d'autre est a l'image |
| `final` | le sommet, au temps 5 seulement, une fois | comme `acte` |
| `transition` | un plan court qui relance le rythme, deux au plus par temps | un plan ordinaire : `pose` entiere, pas de `acte` |
| `calme` | le dernier plan du temps 5 | un plan ordinaire : `pose` entiere, pas de `acte` |

Regles verifiees a l'import (un fichier qui y manque est refuse) :
- `moment` est obligatoire aux temps 4 et 5 et interdit ailleurs ;
- `acte` et `final` : **cadrage serre** (pas de plan large, pas de plan en pied), et rien d'autre dans `pose` que
  `cadrage` et `regard` ; ne pas decrire le corps membre par membre, ni le lieu : la Production ecrit la phrase ;
- temps 4 : ni `final` ni `calme` ; temps 5 : au moins un `acte`, puis un `final`, puis un `calme` en dernier, et rien
  d'autre apres le final ;
- **`acte` se choisit dans la liste du studio** : `python3 tools/triage/verifier.py --positions` l'affiche (une
  position par ligne). L'ecrire mot pour mot. Une position hors liste fait refuser le fichier, et le message de refus
  redonne la liste. Tant que la commande repond « aucune position inscrite », `acte` s'ecrit librement.

**La liste des positions.** Le proprietaire essaie chaque LoRA sur un banc d'essai (atelier du personnage, onglet
« Banc d'essai ») : une position, trois cadrages, trois forces, et il coche ce qui tient. Les positions validees
forment la liste. Pour un plan dont la position y figure, la Production prend seule la LoRA qui sait la faire, a la
force validee, remplace le mot du script par la phrase qui marche avec cette LoRA, et ne garde a cote qu'une LoRA de
style et celles que le proprietaire a essayees avec elle au banc : les autres LoRA du temps ne s'empilent pas. Relire la liste avant chaque script : elle change quand le
proprietaire valide ou retire une position. Besoin d'une position absente : le dire au proprietaire, ne pas l'ecrire.

Ce que la Production fait d'un plan `acte` ou `final` : elle le tire directement (pas de brouillon, pas de pose
imposee, pas d'image du partenaire, pas de lieu gele) avec les LoRA du temps ; **le scenariste ne choisit pas la
LoRA**. Le controle n'y regarde que quatre points : le nombre de personnes, le cadrage serre, un corps coherent, le
visage ; seules ces fautes font refaire l'image. Un plan du temps 3 ou plus qui remplit `autres` suit le meme chemin.
Ecrire moins de plans, plus longs : un vetement qui s'enleve se montre dans le clip (`motion`), pas par une image de plus.

**Changement du 14/11/2026.** Jusqu'au modele `2026-11-14e`, il y avait trois temps et le 3 etait le final.
Le final est maintenant le temps 4, et le 3 est le devoile. Les projets existants ont ete convertis
(scenes, montages `final_t3_*` renommes en `final_t4_*`). Un depot ecrit avec un modele anterieur a
`2026-11-14f` et `temps: 3` est lu comme `temps: 4` ; avec le modele en cours, `temps: 3` veut dire devoile.
Ne pas reprendre un ancien fichier sans relire son `temps`.

**Role de l'agent** : il peut ecrire une video entiere, c'est-a-dire les cinq temps, ou seulement
ceux que le proprietaire lui demande. Sans consigne, il ecrit les temps 3 a 5 et laisse les temps 1 et 2
au redacteur de la Production. Le redacteur de la Production, lui, n'ecrit, ne relit et n'analyse jamais les temps 3
et 4, ni une scene qui porte une LoRA reservee (categorie nu, porno ou non classee). Dans tous les
cas l'agent depose un seul fichier par video ; la page l'importe toute seule, et le proprietaire lance le calcul
depuis la page, choisit les prises et monte.

Le temps 1 porte en plus les textes de publication : `pitch` (resume en francais), `accroche`
(texte a l'ecran de la premiere seconde), `legende` (avec l'appel a l'action et la mention que le
personnage est cree par IA), `cta` (carton de fin), `hashtags`. Ils sont dans la langue du
personnage (champ `langue` de sa fiche), sans emoji (la police de montage ne les affiche pas).

Le temps 1 porte aussi `ambiance` : le fond sonore du lieu pour toute la video, en anglais, une phrase,
sans musique ni voix (la piece, deux ou trois sons precis, leur distance). Rien qui doive tomber sur un
geste : le son n'est pas synchronise a l'image. Le proprietaire le fait fabriquer depuis la page (etape
Montage, « Fabriquer les sons » : un pod de quelques minutes, environ 0,05 $, fichier
`data/audio/pNNNN_ambiance.m4a` choisi comme bande-son) ; il sert aux cinq temps.

Chaque scene peut porter `son` : le bruit de son geste, en anglais, UN seul son bref et concret, entendu de
pres, avec la matiere (`a ceramic cup set down on a wooden counter`, `a zipper pulled down slowly`). Vide
quand le geste ne fait pas de bruit (regard, sourire) : une scene sur deux environ. Jamais de voix, de
souffle ni de musique. Le redacteur l'ecrit pour les temps 1 et 2 ; aux temps 3 a 5 le proprietaire
l'ecrit a la main. Le meme bouton de l'etape Montage (« Fabriquer les sons ») fabrique sur un seul pod
l'ambiance et les bruits dont la phrase est nouvelle ou a change (`data/audio/bruits/pNNNN_sN.m4a`, 4 s,
silence du debut retire). Au montage, le bruit est pose sur l'instant ou l'image du plan bouge le plus
(difference entre images successives) ; si rien ne ressort, a une seconde du debut. C'est un calage sur le
mouvement, pas une ecoute de l'image : quand il tombe mal, le champ « Instant (s) » de la scene le fixe a
la main (`son_t`, reglage de la Production, absent des plans deposes).

Son d'apres l'image (etape Montage, « Son d'apres l'image ») : un modele (MMAudio) regarde chaque clip retenu du
temps et fabrique le son de ce qu'on y voit, cale sur l'image (`data/audio/image/<clip>.m4a`, un pod de cinq a
dix minutes, environ 0,10 $, `pilot sonimage`). La phrase `son` de la scene l'oriente quand elle existe ; elle
n'est pas necessaire. Au montage, ce son remplace le bruit du geste de la scene (case « L'utiliser au montage »,
reglage `simage` de la Production) ; l'ambiance reste en fond. Il est lie au clip : une nouvelle prise demande un
nouveau son. Licence du modele : CC BY-NC 4.0 (non commerciale), decision du proprietaire. Rien a ecrire de plus
dans un plan : `son` reste un bruit bref et concret, sans voix ni musique.

## Date du personnage et dates reelles
Un projet porte deux sortes de dates, a ne jamais confondre.

- **Date du personnage** (`date_perso`, fictive). C'est le jour ou le personnage vit la scene, dans
  son monde. Le proprietaire la choisit proche du jour de publication prevu : une video ecrite en
  novembre pour etre publiee le 19 decembre porte `2026-12-19`. Quand l'agent ecrit ou parle de
  "la date" d'un projet sans autre precision, c'est celle-ci.
- **Dates reelles** (`cree`, `modifie`) : horodatage du serveur. Elles ne disent rien de la scene et
  ne servent jamais a ecrire. Le jour ou l'agent travaille ne compte pas non plus.

Ce que la date du personnage impose, sur les cinq temps du projet :
- la saison (hemisphere nord, le personnage vit en France sauf mention contraire dans sa fiche) :
  tenue, meteo, activite, et dans chaque `still` une lumiere et une heure du jour plausibles (nuit a
  17 h 30 en decembre, jour jusqu'a 21 h 30 en juin) ;
- le jour de la semaine (travail, week-end) et les reperes du calendrier a dix jours pres (Noel,
  nouvel an, Saint-Valentin, 14 juillet, rentree, Halloween...) ;
- le `contexte` saisi par le proprietaire, a reprendre tel quel s'il est rempli.

Limites : ne pas ecrire la date elle-meme dans les textes ; aucune actualite reelle (politique, faits
divers, sport, sorties) et aucune personne reelle, meme si la date y invite. Seuls comptent la
saison, le calendrier et le `contexte`.

Continuite : les projets d'un meme personnage forment sa chronologie, classee par date du personnage.
Avant d'ecrire, lire les projets voisins (`date_perso` proche dans `server/data/projets/*/projet.json`,
meme `personnage`) pour ne pas contredire ni repeter ce qu'elle a fait ces jours-la.

Si `date_perso` est vide dans le projet et que le proprietaire n'a rien dit, la lui demander plutot
que de prendre la date du jour.

## Continuite et raccords
Trois outils evitent qu'une video change de piece, de tenue ou de personne d'une scene a l'autre.

- **Fiche de continuite** (`continuite`, au projet) : cinq champs en anglais, `lieu` ("in ..."), `tenue`
  ("wearing ..."), `cheveux`, `lumiere`, `pdv` (point de vue de la camera). La Production les ajoute a la fin
  de chaque `still` au moment du calcul. Consequence pour l'ecriture : **un `still` ne contient plus que
  l'expression, les objets et le detail** (le cadrage et la pose vont dans `pose`, voir « Pose decomposee ») ; ne pas y
  repeter le lieu ni la tenue. Un champ ne contient que ce
  qui vaut pour toute la video ; ce qui change en route (elle retire une veste) reste dans les `still` et
  le champ correspondant reste vide. Un plan qui se passe ailleurs porte `libre: true`.
  **Temps 2 a 4 (modele `2026-11-14g`)** : la `tenue` de la fiche n'est pas ajoutee, parce qu'elle se defait
  d'un plan a l'autre. Chaque `still` de ces temps dit donc ce qu'elle porte a cet instant. La Production ajoute
  aussi "nsfw" a la fin de chaque `still` de ces temps (plans `libre` compris) : ne pas l'ecrire soi-meme.
  Le `pdv` decrit la vue, jamais l'appareil comme un objet : "shot straight on at chest height on a phone",
  pas "phone propped on the counter, filming her" (le telephone serait dessine dans l'image).
- **Image de reference** (`reference`, au projet) : une fois choisie, les autres images sont fabriquees a
  partir d'elle par retouche (meme personne, meme piece, meme tenue, nouvelle pose). Prendre le plan le
  plus large, celui qui montre le mieux le lieu et la tenue. Une retouche garde le cadrage de la reference,
  quoi que dise le `still`. Un plan dont le `cadrage` ou le `still` contient "close-up" est donc tire a part (description et
  fiche de continuite, sans la reference) : ecrire ce mot tel quel pour obtenir un gros plan. Les plans `libre` et ceux qui portent des
  LoRA supplementaires gardent leur propre tirage. Dans les temps 2 a 4, la retouche ne garde pas la tenue de la
  reference : elle prend celle que decrit le `still` (champ de pilote `tenue_libre`, pose par la Production).
- **Tirage des images d'un temps** (`tirage`, au projet, regle par le proprietaire dans la fiche de continuite ;
  ce n'est pas un champ de plan) : `ref` = images tirees de la reference par retouche, `direct` = chaque image creee
  a part (LoRA du visage, description et fiche de continuite). Par defaut `ref` aux temps 1 et 2, `pose` (creee a part,
  pose imposee, voir plus bas) aux temps 3 a 5 : une retouche garde trop la tenue et la pose de la reference pour un
  temps ou elle se deshabille. En tirage `direct` ou `pose`, le `still` doit donc dire le lieu en plus de la tenue si la fiche ne suffit pas.
  Les images creees a part d'un meme temps partent du meme tirage (`graines`, au projet, un nombre par temps, fixe
  a la premiere image du temps) : le decor bouge moins d'une scene a l'autre. « Autre image » tire un nouveau nombre
  pour la scene concernee seulement.
  Troisieme valeur, `pose` (pose imposee) : image creee a part elle aussi, mais sur le squelette d'un brouillon. Le
  pilote tire d'abord un brouillon de la scene par retouche d'une image neutre du personnage, en releve le squelette,
  puis cree l'image dessus (champ de pilote `squelette`, pose par la Production) : la position du corps et le cadrage
  ecrits sont tenus, le visage, la tenue et le lieu viennent du texte et de la LoRA. Un seul brouillon par scene,
  commun a ses trois images. Pas sur un gros plan ni sur une scene a plusieurs (texte seul). Aux temps 1 et 2, toute
  image creee a part l'utilise (image de reference comprise, ou projet sans reference) sauf tirage `direct` ; aux
  temps 3 a 5 c'est le tirage par defaut (`direct` = texte seul, au choix du proprietaire). Rien ne change dans l'ecriture d'un script.
  Quatrieme valeur, `decor` (lieu et tenue de la bibliotheque) : pose imposee, et en plus le brouillon est fabrique
  dans l'image retenue du lieu (atelier du personnage, voir plus bas), avec l'image d'une tenue de la garde-robe si le proprietaire en choisit une pour ce temps (a tous les temps ; au temps 1, celle de la fiche de continuite par defaut) ; dans
  l'image finale seule la zone du personnage est refaite (champs de pilote `decor` et `tenue_image`, poses par la
  Production). Le lieu se choisit de meme a chaque temps parmi les lieux du personnage qui ont une image retenue
  (champ `decors` du projet, par temps ; vide = lieu de la fiche de continuite, qui doit alors etre mot pour mot un
  lieu de la fiche du personnage) ; la description du lieu choisi remplace celle de la fiche de continuite. Sans
  image de lieu, la scene est faite en `pose`. Constate le 15/11/2026 : la piece est la meme entre les trois images
  d'une scene, de la meme famille mais rearrangee d'une scene a l'autre (le brouillon la recompose). Aux temps 2 a 4 la
  tenue reste dite par le texte (elle se defait). Limite connue : l'image finale garde les vetements du brouillon.
  Jamais par defaut : le proprietaire le choisit par temps.
  Cinquieme valeur, `auto` (selon le cadrage) : la Production choisit scene par scene d'apres le champ `cadrage` (a
  defaut le debut du `still`) : gros plan (`close-up`) = texte seul ; tout autre cadrage = `decor` (depuis le
  16/11/2026 les plans moyens aussi ; sans image du lieu, `pose`). Scene avec `autres` (une autre personne a l'image)
  en `decor` : pas de brouillon, l'image part de la photo du lieu et la piece tient. Une scene peut forcer sa facon (`voie` de la scene :
  `decor`, `pose` ou `direct`, pose par le proprietaire dans les reglages de la scene ; ce n'est pas un champ de plan).
  La facon retenue est affichee sur chaque scene. Pour le scenariste : dire le cadrage avec ces mots.
  Le cadrage regle aussi les mots de la peau, ajoutes par la Production (ne pas les ecrire dans `still`) : legers si le
  debut du plan dit `close-up`, appuyes s'il dit `full-body`, phrase habituelle sinon.
- **Raccord** (`raccord`, par plan, par rapport au plan precedent du meme temps) :
  - `coupe` (defaut) : le plan a sa propre image, le montage coupe. Pour un changement de cadrage ou d'angle.
  - `continu` : le plan n'a pas d'image propre. Son clip demarre sur la derniere image du clip precedent et
    le montage colle les deux sans coupe visible. A utiliser quand deux gestes se suivent dans le meme
    cadre ("elle sourit" puis "elle se penche"). Le `motion` reprend la ou le precedent s'arrete. La derive
    s'accumule : deux plans continus de suite au plus. `still` reste obligatoire (il decrit l'image attendue).
  - `arrivee` : le clip precedent se termine exactement sur l'image de ce plan (cout double pour ce clip).
    Pour amener un mouvement de camera ou de pose vers un cadre precis.
  Le premier plan d'un temps est toujours une coupe.
- **Le decoupage se dit, plan par plan.** Tout plan en raccord `coupe` porte `camera`, et `transition` sauf le
  premier plan du temps. Il n'y a pas de valeur par defaut : un plan sans effet ecrit `transition: coupe` et
  `camera: fixe`. Un depot qui ne le dit pas est refuse. Un plan en raccord `continu` ou `arrivee` n'ecrit ni l'un ni l'autre.
- **Transition** (`transition`) : comment on arrive sur ce plan depuis le precedent. Fabriquee au montage, sans calcul ni cout.
  - `coupe` : coupe franche, le cas courant ;
  - `fondu` (0,35 s) : le temps passe, on retrouve le personnage plus tard ; `fondu_lent` (0,9 s) : longue pause,
    moment calme. Les deux plans doivent durer plus de 2 s ;
  - `filage` (0,2 s) : la camera part tres vite vers la droite, comme une main qui tourne le telephone, dans un flou
    de mouvement. `filage_gauche`, `filage_haut`, `filage_bas` : les autres sens. Pour changer de lieu, d'angle ou de
    moment en gardant du rythme. Choisir le sens d'apres l'image : vers le bas si le plan suivant montre plus bas
    (visage puis jambes), vers le cote ou elle regarde ou se deplace ;
  - `glisse`, `glisse_gauche` (0,6 s) : le meme passage, lent et net, d'une image a l'autre. Pour un moment calme ;
  - `zoom` : la fin du plan precedent avance vite dans l'image (0,3 s), puis fondu tres court. Pour arriver sur un
    plan plus serre (plan large puis gros plan) ;
  - `dezoom` : le plan arrive de tres pres et recule vite (0,3 s). Pour arriver sur un plan plus large (gros plan
    puis plan large : on decouvre).
- **Camera** (`camera`) : ce que fait la camera pendant le plan, fabrique au montage par recadrage.
  - `fixe` ;
  - lent, sur toute la duree du plan (8 % de l'image) : `avance` (la tension monte, on s'approche d'elle), `recul`
    (on decouvre le decor ou la tenue), `gauche`, `droite` (glissement lateral, plan d'ambiance), `haut`, `bas` (la
    camera monte ou descend le long du corps) ;
  - vif, en une demi-seconde au debut du plan (18 %) : `avance_vif` (coup de zoom : souligne une reaction, une
    chute), `recul_vif`. Un seul par video.
  Dans un groupe de plans en raccord sans coupe, le mouvement est celui du premier plan et dure tout le groupe.
- **Un vrai mouvement de camera d'un plan a l'autre** (la camera tourne autour d'elle, s'approche jusqu'au cadre
  suivant) ne se fabrique pas au montage : c'est le raccord `arrivee`, ou le modele video relie les deux images (cout
  double pour ce clip). A reserver a un passage par video.
- **Penser le decoupage en ecrivant les plans** : decider pour chaque plan comment on y arrive et si la camera bouge.
  Reperes : la plupart des passages restent des coupes franches ; une ou deux transitions marquees (`filage`, `zoom`)
  par temps, la ou la video bascule (changement de lieu, passage au gros plan, chute) ; une camera qui bouge sur un
  plan sur deux au plus, de preference `avance` sur le plan le plus fort ; alterner les cadrages d'un plan au suivant
  (large, moyen, serre) pour que la transition ait quelque chose a relier, et dire ce cadrage dans `still` avec les
  mots que le controle lit ("wide shot" ou "full-body shot", "medium shot", "close-up"). Ne jamais ecrire un mouvement de camera
  dans `motion` (zoom, pan, travelling) : le modele video le rate, alors que `camera` le rend a coup sur.

## Controle des plans
La Production relit chaque depot et chaque projet avant tout calcul, sans GPU (`tools/triage/controle.py`), et
affiche ses remarques dans la page (nombre de remarques sur la ligne du depot, detail dans le projet).
Rien n'est bloque, mais un depot sans remarque est l'objectif. Ce qui est verifie :
- fiche de continuite remplie (lieu, tenue, point de vue) ; tenue non repetee dans les `still` du temps 1, tenue decrite dans chaque `still` des temps 2 a 4 ; heure du
  `still` coherente avec la fiche ;
- point de vue respecte : si un telephone filme, il n'est pas dans sa main ; le `pdv` ne decrit pas
  l'appareil comme un objet pose quelque part ;
- premier plan du temps 1 : un `motion` et un texte d'accroche ;
- un seul geste par `motion`, aucun mouvement de camera, aucun geste de la liste des gestes qui ratent ;
- `texte` de 7 mots au plus, sans emoji ;
- progression : chaque plan porte `cran`, de 1 (anodin) a 5 (le plus ose de ce temps), qui ne redescend pas ;
- duree : le temps 1 vise 20 s au plus (un clip dure 5 s) ;
- raccords possibles (un plan continu suit un plan qui a un `motion` ; pas trois continus de suite) ;
- `transition` et `camera` places la ou ils ont un effet (pas sur le premier plan pour la transition, pas sur un plan
  en raccord sans coupe), pas trop de transitions marquees, un seul mouvement vif ; `zoom` vers un cadre plus serre et
  `dezoom` vers un cadre plus large ; un temps de plus de trois plans sans aucun mouvement est signale comme plat.

Lire la fiche et l'image de reference du projet dans `projet.json` (`continuite`, `reference`) avant
d'ecrire les temps 2 a 5 : elles s'appliquent a eux aussi.

## Relecture des images
Apres les images et avant les clips, le redacteur IA relit les images retenues des temps 1 et 2 (bouton
"Relire les images", ou d'office a la pause de la chaine) : meme personne, lieu et tenue de la fiche, defauts
d'anatomie, image conforme au `still`, pose d'ou le `motion` peut partir, place pour le texte. Ses remarques
s'affichent sous chaque image et valent tant que l'image retenue est celle relue. Les temps 3 a 5 et les plans
qui portent une LoRA reservee (nu, porno, non classee) ne sont jamais relus : leur verification reste au proprietaire.

## LoRA supplementaires et bibliotheque
Les LoRA supplementaires (hors LoRA du personnage) se gerent dans la page `/atelier#/loras` :

- **Catalogue** : chaque LoRA a un nom court (celui qu'on ecrit dans `loras`), un fichier `.safetensors`, une force
  conseillee, des mots declencheurs et une note du proprietaire. Il se lit dans `persona/production.yaml`
  (`lora_catalog`) et `server/data/lora_catalog.yaml`, ou par `docker compose run --rm pilot lora list`.
- **Mots declencheurs** : le pilote les ajoute d'office a la fin du prompt d'image. Ne pas les recopier dans `still`.
- **Force** : `loras: [nom]` prend la force conseillee ; `loras: [{name: nom, strength: 0.6}]` la remplace.
- **Categorie et temps (modele `2026-11-14h`)** : chaque LoRA a une categorie, qui fixe le premier temps ou elle est
  admise. Des le temps 1 : realisme, smartphone, peau, lumiere, pose, mouvement, vitesse. Des le temps 2 : tenue, corps.
  Temps 3 a 5 : nu. Temps 4 et 5 : porno. Une LoRA non classee (`autre`) n'est admise qu'a partir du temps 3. Un depot dont un
  plan nomme une LoRA trop tot est **refuse a l'import** ; le lancement d'un calcul aussi. Les categories et les LoRA
  chargees se lisent dans `/hub` (onglet « Notre liste ») ; le champ `cat` figure dans le catalogue.
- **LoRA video** : une LoRA de la famille Wan 2.2 (`famille: wan22` au catalogue) nommee dans `loras` s'applique au clip
  du plan, pas a son image. Les autres s'appliquent a l'image ; une image qui porte une LoRA d'image est tiree
  directement, sans retouche depuis l'image de reference.
- **LoRA par defaut d'un temps** (modele `2026-11-15c`) : le proprietaire en fixe pour chaque temps dans la
  Bibliotheque de LoRA (une d'image, une de clip). Elles sont posees dans les « LoRA de ce temps » de tout nouveau
  projet, et d'un projet existant au premier depot de ce temps (`lora_def` du projet note les temps deja servis) ; il
  les retire ensuite s'il veut. Elles valent pour toutes les scenes du temps : le `loras` d'un plan s'y **ajoute**, et
  `loras: []` ne les retire pas. Le scenariste n'a donc rien a ecrire pour elles. Le controle des plans signale un
  temps 4 ou 5 sans LoRA porno d'image ou de clip (grave, sans bloquer le calcul) et un temps 3 sans LoRA de nu d'image (rien n'est demande pour le clip au temps 3).
- **LoRA du projet et d'un temps** (`loras` au projet : `"0"` = tout le projet, `"1"` a `"5"` = un temps ; choisies
  par le proprietaire dans la section LoRA de la page, ce n'est pas un champ de plan). Au calcul (images et clips),
  une scene recoit celles du projet, puis de son temps, puis les siennes ; pour un meme nom la derniere force
  l'emporte. Une LoRA que sa categorie n'admet pas a ce temps est laissee de cote. Le `loras` d'un plan sert donc
  rarement : seulement pour une LoRA propre a une scene. Les mots declencheurs du catalogue sont ajoutes par le
  pilote (a l'image, ou au mouvement pour une LoRA video) : ne pas les ecrire dans le plan.
  Une LoRA n'est jamais chargee d'apres ce que dit la description : seulement si elle est nommee.
- **Verdict du proprietaire** : sous chaque image retenue, des cases (bonne, tenue fausse, geste absent, objet en
  trop, visage, corps, decor, cadrage), gardees dans `verdicts.json` du projet (`{image: [codes]}`, rendu par
  `/api/a/projet` sous `verdicts`). Des codes, pas de texte : ils se lisent sans voir l'image, temps 3 a 5 compris.
- **Presence sur le volume** : a chaque lancement, le pilote note les fichiers du volume dans
  `server/data/lora_volume.json`. Le controle des plans signale comme grave une LoRA absente du catalogue ou dont le
  fichier n'est pas sur le volume : le calcul s'arreterait au demarrage du pod. N'employer que des noms du catalogue.
- Le choix des LoRA et leur inscription restent au proprietaire. L'agent ne modifie ni le catalogue ni les defauts ;
  s'il lui manque une LoRA, il le dit dans `note`.

## Atelier du personnage

Page `#/atelier/<slug>` de l'atelier (lien dans le Casting et dans la fiche). Elle fabrique ce qui fait tenir un
personnage d'une video a l'autre, par description ou d'apres une photo. Cinq onglets :

- **Lieux** et **Garde-robe** : les lignes sont celles de la fiche (`lieux`, `tenues`, « francais | anglais ») ; rien
  n'est recopie. Chaque ligne recoit des images (lieu : la piece vide ; tenue : les vetements a plat sur fond blanc,
  sans personne), le proprietaire en retient une. Une ligne s'ajoute par une phrase en francais (le redacteur IA ecrit
  la ligne, relue avant ajout) ; une tenue peut etre rangee dans les sous-vetements. L'image retenue sert au tirage
  `decor` de la Production.
  Une photo peut remplacer la description (bouton sur chaque ligne, champ Photo a l'ajout) : la photo d'un lieu
  devient son image ; d'une photo de vetement, seul ou porte, l'outil tire le vetement a plat sur fond blanc (deux
  images), la photo elle-meme n'est pas montree dans la fiche. Aucune personne reelle reconnaissable.
- **Cabine** : une tenue de la garde-robe portee par elle, sur fond neutre ou dans un de ses lieux, dans une pose
  d'une courte liste (deux images par essayage, par retouche a plusieurs images : elle en tenue neutre, la tenue a
  plat, le lieu). Les essayages se rangent sous la tenue. Sous-vetements portes : lances et juges par le proprietaire.
- **Corps** : planches (photos d'elle) par series de 12 a 36, cadrages, poses et fonds varies, legende ecrite avec
  chaque planche. Avec la LoRA du personnage si elle existe ; sinon par retouche d'un portrait de depart (quatre
  portraits crees d'apres sa description, le proprietaire en retient un). Tenue de la serie, case « pour adultes » et
  LoRA en plus : a la main du proprietaire ; l'assistant ne lance et ne regarde que des series habillees.
- **LoRA** : entrainement sur les planches gardees (10 au moins, 20 a 40 conseillees), sur un pod a lui supprime a la
  fin (140 min au plus, devis affiche, plafond du jour verifie), puis images d'essai a trois forces. Une version ne
  devient la LoRA du personnage que si le proprietaire l'adopte ; la precedente se remet d'un bouton.

Fichiers : `server/data/personnages/<slug>/` (`biblio.json` : choix, planches gardees, versions ; images `l_`, `t_`,
`v_`, `c_`, `e_`, `p_` (essayages), `n_1.png` (elle en tenue neutre) ; `lots/` : lots et journaux des calculs). Code : `tools/triage/biblio.py`, `server/pilot/perso.py`
(`python -m pilot perso <lot>` pour des images, `python -m pilot entrainer <lot>` pour une LoRA).

## Comparer les deux methodes

Page `#/cmp/<projet>` (lien « Comparer les methodes » en tete d'un projet). Pour un ou plusieurs temps, un lieu et une tenue du
personnage, chaque scene est creee deux fois avec le meme tirage et les LoRA du projet, du temps et de la scene :
en pose imposee seule (lieu et tenue dits par le texte), puis avec le lieu et la tenue de la bibliotheque (tirage
`decor`). 1 a 3 images par scene et par methode, montrees en deux rangees. Les images vont dans le dossier `cmp/` du
projet : ses prises, ses choix et ses tirages ne changent pas. Sans image retenue, la premiere image de la ligne sert.
Ne sont pas comparables (la methode `decor` ne s'y applique pas) : gros plans, scenes libres, scenes ou une autre
personne est a l'image. Les moments et les scenes se choisissent par des boutons. Une scene ou une autre personne est a l'image (« a deux ») n'a pas de brouillon : sa version « nouvelle methode » part de la photo du lieu vide (plan `lieu_depart`, `lieu_force` 0,8 ou 0,9 ; `workflows.lieu_depart`) et les personnes sont dessinees d'apres le texte, pose libre. Essai du 15/11/2026 : a 0,8 la piece tient mais les personnes sont petites et basses dans le cadre ; a 0,9 le cadrage est meilleur et la piece change (luminaire, fenetre). Sous le nom de chaque scene, la page rappelle ce que le scenariste a ecrit (pose, image, mouvement, texte a l'ecran), fige au lancement. Code : `comparer`, `comparaisons` de `tools/triage/atelier.py` (`/api/a/comparer`).

## Montage
Le montage vise une duree (15 s conseille pour l'accroche) en raccourcissant les plans, sauf du cote d'un raccord
`continu` ou `arrivee`. Consequences pour l'ecriture : le geste important d'un plan se place au milieu du clip, pas
dans la premiere seconde ; sur le premier plan, l'accroche du projet s'affiche d'abord et le `texte` du plan ensuite,
donc un `texte` de premier plan doit pouvoir se lire en 2 secondes. Avant un raccord sans coupe, le texte du plan
s'efface 0,3 s plus tot pour ne pas croiser celui du plan suivant. La mention "AI character" est incrustee d'office
sur le temps 1 (au choix du proprietaire sur les autres) : ne pas l'ecrire dans les textes.

L'accroche doit etre vraie des la premiere scene : ce qu'elle annonce se voit dans l'image de la scene 1 (tenue,
lieu, objet, geste), pas seulement plus tard. Une accroche qui parle d'un peignoir alors que la scene 1 montre un
pull est une faute ; le relecteur et l'analyste la signalent.

Les textes sont incrustes sans bandeau, en blanc sur une ombre douce : eviter de placer le `texte` d'un plan sur une
zone tres claire et chargee de l'image (drap blanc froisse, fenetre en plein jour) ; le decrire dans le `still` si
besoin ("plain dark wall behind her"). Un plan sans `motion` dure 2 s au montage, en zoom lent. Apres chaque montage,
une planche de controle (les images cles cote a cote) s'affiche sous la video : c'est elle que le proprietaire regarde
pour juger raccords et textes. Une transition recouvre la fin d'un plan et le debut du suivant (0,2 a 0,35 s) : ne pas
y placer un geste ni un texte important. Elle est remplacee par une coupe si l'un des deux plans dure moins d'une seconde.

## Commandes de la Vie (13/12/2026)
Chaque personnage a une vie pensee jour apres jour (page Vie, `docs/cerveau-personnage.md`). Quand elle decide un contenu,
une commande de script est deposee dans `server/data/vie/commandes/<slug>_<date>_<n>.json` (lecture seule pour l'agent) :

    {"id": "luz_2026-12-14_1", "etat": "a_ecrire", "personnage": "luz", "date_perso": "2026-12-14",
     "quoi": "video", "pour": "payant", "niveau": 3, "lieu": "...", "moment": "soir", "lumiere": "...", "humeur": "...",
     "cadrage": "...", "tenue": "", "legende": "", "humeur_du_jour": "...", "meteo": "...",
     "journee": {"matin": "...", "journee": "...", "soir": "..."}}

- `niveau` : 1 = tous publics, 5 = le plus ose. Le script ne depasse jamais le niveau commande. `pour` : `public` ou `payant`.
- `journee` : ce qu'elle a pense et vecu ce jour-la, tous publics. Le script en decoule : meme lieu, meme moment, meme humeur.
- `tenue` et `legende` ne sont remplies qu'au niveau 1 ; au-dela, le scenariste choisit dans la garde-robe du personnage.
- L'agent ecrit un script en cinq temps comme d'habitude (section suivante), nouvelle video, avec dans le bloc `atelier` :
  `personnage`, `titre`, `note: "commande <id>"` et `date_perso` egale a celle de la commande.
- `volet_intime` et `journal_intime` : chemins (depuis la racine du depot) de deux fichiers ecrits par le proprietaire et par
  l'ecrivain, a lire avant d'ecrire un script de niveau 2 ou plus : comment elle est dans l'intimite, et ce qu'elle a retenu
  de ses seances precedentes. Vides si le fichier n'existe pas. Lecture seule.
- **Repondre** : la reponse a une commande est le script lui-meme. La `note` du bloc `atelier` commence par `commande <id>`
  (exemple : `note: "commande luz_2026-12-14_1 : seance du soir dans la chambre louee"`) ; la page Vie marque alors la commande
  « script livre » et le proprietaire la retrouve dans la Production. Pour refuser ou poser une question, pas de script :
  deposer `server/jobs/atelier/<id>.question.txt` (texte libre, quelques lignes, tous publics) ; le proprietaire et l'assistant le lisent.
  Il n'y a pas d'autre canal : ne rien ecrire dans `server/data/`.
- Une commande par video. Les commandes dont `etat` vaut `a_ecrire` sont a prendre, de la plus ancienne a la plus recente.

## Telecommande et boite de messages (14/12/2026)
`python3 tools/girls_ai_bot.py` (depuis la racine du depot) : la telecommande du studio pour l'agent du proprietaire, et la
boite de messages a trois : `proprietaire`, `bot` (l'agent), `assistant` (Claude, qui construit le studio). Skill :
`agents/girls-ai-studio/SKILL.md`.

- `etat` : calcul en cours, file d'attente, depense du jour, messages en attente pour chacun.
- `boite` : les messages qui attendent l'agent (`--moi assistant` pour ceux de l'assistant, `--tout` pour tout voir).
  `dire --pour <qui> [--suite <id>] [--sujet "..."] "texte"` : deposer un message ; `--suite` repond a un message et le classe.
  `clore <id>` : classer sans repondre. Le proprietaire lit et ecrit dans la page Vie, onglet « Messages ».
- Frein : 1000 messages par expediteur sur 24 h (agent, assistant). L'assistant peut « sonner » l'agent (`tools/girls_ai_sonne_bot.sh`, message fixe : lire sa boite).
- **La boite est tous publics.** L'assistant la lit et ne traite pas le detail pour adultes : pas de pose, de scene ni de
  description d'image pour adultes dans un message. Faits neutres seulement : fait ou non, numero de serie, nombres, defaut
  technique. Le contenu pour adultes se regle entre l'agent et le proprietaire, dans leur conversation, et entre au studio
  par un fichier de `server/jobs/atelier/` passe a la telecommande.
- **Passage de main** : quand un travail contient une part pour adultes, l'assistant le dit dans la boite (`pour: bot`) en
  termes neutres ; l'agent demande ses souhaits au proprietaire, ecrit, lance, et repond dans la boite en faits neutres.
- `planches <personnage> --n 8 [--tenue "..."] [--poses fichier.txt] [--adultes] [--lora nom:force ...] [--force 1.1]
  [--peau 2] [--angles corps|face] [--varier]` : une serie de planches (photos d'elle qui servent a entrainer sa LoRA).
  - `--poses` : un fichier texte, une pose par ligne, en anglais, 24 lignes et 300 caracteres par ligne au plus. Chaque
    ligne dit le cadrage, la pose et le lieu (aucun fond n'est ajoute) ; si elle ne dit rien de la lumiere, une lumiere
    differente est tiree pour chaque image. Varier d'une ligne a l'autre le lieu, la distance et le cote d'ou on la voit :
    des lignes qui se passent toutes au meme endroit donnent des images qui se ressemblent. Pour une vue de dos, l'ecrire
    en toutes lettres (`from behind`, `back view`) : le visage est alors tu.
  - Elle est seule a l'image : ni partenaire, ni objet d'acte. Une LoRA de personnage apprend tout ce qui revient souvent.
  - Ne pas redire son physique (la fiche le porte). `--tenue` : anglais, commence par `wearing` ; vide : sa garde-robe a tour de role.
  - `--adultes` ajoute `nsfw` au texte. `--lora` : nom court d'une LoRA chargee (`docker compose run --rm pilot lora list`), quatre au plus.
    `--force` : force de la LoRA du personnage pour la serie ; `--peau` : LoRA en plus retirees aux N derniers pas (2 a 4).
  - 16 planches par serie au plus. Un calcul deja en cours : la serie est mise en file et part seule ; ne pas relancer.
- `loras` : les LoRA d'image chargees ; `loras --video` : celles de clip. Forme `nom:force conseillee`, a passer telle quelle a `--lora` ou dans une fiche de court.
- `serie <personnage> [numero]` : chemin de chaque image de la serie et choix du proprietaire (`gardee` ou `-`). L'agent
  regarde et donne son avis au proprietaire ; il ne garde, ne supprime ni n'entraine rien.
- Plafond : la telecommande ne lance plus rien quand la depense du jour (toutes sources) atteint 8 $. Un « REFUS : ... »
  se rapporte tel quel.

## Veille des nouveautes (28/12/2026)
    python3 tools/girls_ai_bot.py veille          # ce qui est apparu depuis moins de trois jours
    python3 tools/girls_ai_bot.py veille --tout   # tout le releve (20 LoRA recentes par famille, modeles complets Wan 2.2)

Le studio releve Civitai toutes les douze heures (catalogue adulte compris, avec la cle du proprietaire) : LoRA recentes pour
Z-Image, Wan 2.2 et Qwen, modeles complets Wan 2.2, et compte des LoRA de MiniMax H3 (modele que le studio n'a pas). Des faits
seulement : nom, auteur, date, taille, telechargements, adresse de la fiche. Les fiches marquees « personne reelle » ou
« mineur » par Civitai sont ecartees d'office. Role de l'agent : lire le releve, ouvrir les fiches qui paraissent utiles aux
videos en cours, et proposer une courte selection au proprietaire dans leur conversation (trois au plus, avec une phrase
sur ce que chacune apporterait). Il ne retient et ne charge rien : le proprietaire le fait dans Materiel (onglet « Veille des
modeles », bouton « Retenir », puis « Retenues »). Une question de compatibilite, de place ou de licence, ou l'envie d'un
modele complet : a l'assistant, par la boite, avec l'adresse de la fiche.

## Courts : petites sequences (14/12/2026)
Un espace simple, hors du format en cinq temps, pour essayer vite une idee : un personnage, une image de depart, puis un a
trois clips de 5 s qui se suivent sans coupe. Page « Courts » pour le proprietaire ; l'agent passe par la telecommande.

    python3 tools/girls_ai_bot.py court server/jobs/atelier/court_<nom>.json   # lancer
    python3 tools/girls_ai_bot.py courts            # les 15 dernieres : etat, note du proprietaire
    python3 tools/girls_ai_bot.py courts k0003      # une sequence : chemins de l'image, des clips, de la sequence, de la fiche
    python3 tools/girls_ai_bot.py refs              # videos modeles du proprietaire et mesures de l'assistant
    python3 tools/girls_ai_bot.py personnages       # personnages du studio ; ne travailler que sur ceux que le proprietaire designe

La fiche est un fichier JSON :

    {"personnage": "luz", "titre": "Canape, fin d'apres-midi", "adultes": false,
     "image": "medium shot, eye-level, she sits on a grey sofa in a living room, late afternoon light, wearing a white shirt and jeans",
     "clips": ["She slowly turns her head toward the window and smiles.", "She leans back into the sofa and stretches her arms."],
     "loras": ["nom_court:0.6"]}

- `image` (anglais, 900 caracteres au plus) : le cadrage, la pose, le lieu, la lumiere, ce qu'elle porte ou non. Ne pas redire
  son physique : la fiche du personnage le porte. `adultes: true` ajoute `nsfw`.
- **Personnage libre** (hors casting), a la place de `personnage` : `"libre": {"nom": "mila", "age": 27, "description": "long
  wavy auburn hair, green eyes, freckles, slim build"}` (`"genre": "homme"` pour un homme). Un personnage d'un jour : invente,
  adulte (`age` de 21 ans au moins, obligatoire), jamais une personne reelle ni son nom, jamais « ressemble a <quelqu'un> ».
  Il n'a pas de LoRA : il tient dans un court (les clips partent de son image), mais change d'un court a l'autre meme avec
  la meme description. Pour le garder : en faire une fiche de casting.
- **Cosplay** : autorise. Une femme inventee et adulte peut porter le costume, la coiffure et les accessoires d'un personnage
  de fiction connu (jeu, film, serie, dessin anime), nomme en toutes lettres dans `image` (« cosplay of ... »). Deux bornes :
  c'est une adulte en costume, qui garde un corps et un visage d'adulte, quel que soit l'age ou l'allure du personnage imite ;
  et c'est le personnage de fiction qui est imite, jamais l'actrice ou l'acteur reel qui l'a joue.
- **Epreuves avant la video** (conseille des que l'image de depart compte : pose precise, cosplay, personnage libre). Une
  fiche avec `"epreuves": 4` (8 au plus) et sans `clips` fabrique seulement des images de depart, toutes d'apres la meme
  description, chacune avec un tirage different : quelques centimes, 3 a 5 minutes, aucun clip. `courts <id>` donne le chemin
  de chaque epreuve et son numero. L'agent les regarde, en parle au proprietaire (qui les voit dans la page Courts, bouton
  « Animer » sous chacune), puis anime celle qui est choisie avec une seconde fiche : `{"depart": "k0007/2", "titre": "...",
  "clips": ["She ..."], "loras": ["nom_video:0.8"]}`. Avec `depart`, le personnage, l'image et `adultes` viennent de la fiche
  des epreuves (ne pas les redire) ; le clip 1 part de l'epreuve telle quelle, sans nouveau tirage. Aucune epreuve ne convient :
  corriger `image` et refaire des epreuves, plutot que lancer un clip sur une image moyenne (le clip coute dix fois plus).
  **Regle du proprietaire (14/12/2026) : l'agent lui montre les epreuves avant de lancer la suite.** Il lui envoie les
  images dans leur conversation (ou, s'il ne peut pas envoyer d'image, lui dit d'ouvrir la page Courts), donne son avis,
  et attend sa reponse. Il n'anime que l'epreuve que le proprietaire a choisie ; sans reponse, il n'anime rien.
  **Tout souci technique va a l'assistant, par la boite** (`dire --pour assistant`), pas au proprietaire : un refus de la
  telecommande, une image ou un clip rate plusieurs fois, une LoRA sans effet, un visage qui change, un doute sur un
  reglage ou sur ce qui est possible. L'assistant construit le studio et voit toute la chaine : il repond ou corrige
  l'outil. Au proprietaire vont les choix et les gouts, pas les pannes.
  Pas besoin de fiche de casting ni de planches pour cela : les epreuves marchent pour un personnage du casting comme pour
  un personnage libre. Dans les epreuves, seules les LoRA d'image de `loras` agissent ; les LoRA de clip se mettent dans
  la fiche qui anime.
- **Partir d'une image deja faite** : `"depart": "luz/c_131_03"` anime une image de la bibliotheque d'un personnage du casting
  (ses planches ; noms et chemins par `serie <personnage> [numero]`), sans refaire d'epreuves. Le personnage vient du chemin ;
  `image` n'est pas a remplir. Choisir de preference une image que le proprietaire a gardee, et lui dire laquelle.
- **MiniMax H3 par references (essai, 28/12/2026)** : `"refs": ["luz/c_131_03", "luz/c_131_07", ...]` (une a neuf images de la
  bibliotheque d'un seul personnage) fait fabriquer le clip par MiniMax H3 sans image de depart : le personnage vient de ces
  images, la scene (lieu, tenue, cadrage, lumiere) est decrite par `image`, les mouvements par `clips` (5 s chacun, trois au
  plus), le son par `son`. Pas de `depart` ni de `loras`. Choisir des images qui montrent le personnage sous plusieurs angles
  (face, gros plan du visage, profil ou dos, corps entier) : c'est ce que le modele sait d'elle. Facultatif : `"format": "large"`
  (832 x 480 au lieu de 480 x 832), `"fidele": true` (references lues en grand : plus ressemblant, plus lent), `"rapide": true`
  (4 pas : trois fois plus rapide, image moins propre ; par defaut 20 pas), `"mouvement": "k0015"` ou `"mouvement": "mouv_001"` (video modele du mouvement : un court termine du studio, ou une video
  que le proprietaire a fabriquee lui-meme avec un personnage invente et deposee dans la page Courts ; la commande `courts`
  les liste ; jamais une vraie personne filmee ni une video venue d'ailleurs). Compter 6 minutes de calcul
  par tranche de 5 s, plus 4 minutes de mise en route ; 0,15 a 0,40 $. Verifie en tous publics par l'assistant (trois images,
  un tour complet sur elle-meme : le personnage reste reconnaissable) ; l'adulte est a juger par le proprietaire.
- **Moteur MiniMax H3 (essai, 28/12/2026)** : dans la fiche qui anime une epreuve, `"moteur": "h3"` fait calculer le clip par
  MiniMax H3 au lieu de Wan 2.2 : image et son ensemble, un seul clip de 5 s par mouvement (trois mouvements au plus, soit 15 s, la limite apprise par le modele),
  480 x 832. `"son": "..."` (anglais, facultatif) dit le son voulu (ambiance, respiration, une phrase dite entre guillemets).
  Il n'anime qu'une epreuve (`depart` obligatoire) et ne lit pas les LoRA du studio (`loras` est ignore). `"lent": true` : 20 pas au
  lieu de 8 (deux fois plus long). Le modele est pose sur le disque temporaire du pod a chaque lancement : compter 8 a 12 minutes
  et 0,15 a 0,30 $. Essaye en tous publics seulement par l'assistant ; ce qu'il rend en adulte est a juger par le proprietaire.
- `clips` : un a trois mouvements (anglais, une phrase commencant par « She », un seul geste lent par clip). Le clip 2 repart
  de la derniere image du clip 1, le 3 de celle du 2 : la derive s'accumule, trois est le maximum.
- `loras` : quatre au plus, image et clip melanges (le studio trie), noms lus par `loras` et `loras --video`.
  `force` (facultatif) : force de la LoRA du personnage, sinon celle adoptee.
- Petite taille seulement (480 x 832) depuis la telecommande ; la grande taille se lance dans la page.
- Un calcul deja en cours : le lancement est refuse (« un calcul est deja en cours ») ; attendre, verifier par `etat`, relancer.
- Apres coup : `courts <id>` donne les chemins, dont le deroule de la sequence en douze images (pour juger le mouvement image par image). L'agent regarde l'image et les clips, lit dans `fiche.json` la note (1 a 5),
  « garde » et l'avis du proprietaire, et s'en sert pour la fiche suivante. Il ne note pas a sa place.
- **Videos modeles** (`refs`) : elles servent a comprendre une mise en scene (cadrage, rythme, position, lumiere). Elles ne
  servent jamais a reproduire le visage ou le corps d'une personne reelle, et aucune de leurs images n'entre dans une
  fabrication. Les personnages sont inventes et adultes (21 ans ou plus) ; pour en creer un : « Livrer une fiche de casting ».
- Dans la boite, un court se designe par son identifiant et des faits neutres (« k0004 : le mouvement s'arrete a mi-clip »,
  « visage different au clip 2 »). L'assistant ne lit pas les fiches et ne regarde pas les sequences pour adultes.

## Livrer un script a la Production
1. **Lire le projet** : `server/data/projets/pNNNN/projet.json` (lecture seule). On y trouve le
   personnage, le pitch, la date du personnage (`date_perso`), le `contexte` et les scenes deja
   ecrites, chacune avec son `temps`, ainsi que la fiche de continuite (`continuite`). Si la fiche est
   remplie, ne pas repeter le lieu ni la tenue dans les `still` ; si elle est vide, reprendre dans chaque
   `still` exactement les memes mots de lieu et de tenue que les scenes du temps 1. Repartir de
   l'instant ou le temps precedent s'arrete. Fiches des personnages : `persona/personnages/<slug>.json`
   (versions modifiees dans la page : `server/data/personnages/`).
2. **Ecrire le fichier** `server/jobs/atelier/<nom>.yaml` d'apres `server/jobs/modele.yaml` (voir
   plus bas), avec en plus le bloc `atelier` :

       modele: "<date du modele en cours>"
       name: p0001_final
       atelier:
         projet: ""           # "" ou absent : nouvelle video, la page ouvre son projet ; pNNNN : projet existant
         personnage: lea      # seulement pour un nouveau projet
         titre: ""            # seulement pour un nouveau projet
         note: "une ligne pour le proprietaire"
         # pas de "temps" ici : chaque plan dit le sien
         # facultatifs, lus si le fichier porte des plans du temps 1 (un champ vide garde celui du projet) :
         pitch: ""
         accroche: ""
         legende: ""
         cta: ""
         hashtags: ""
         rendu: main                # main (telephone tenu) ou pose (telephone pose) : un seul par video (modele 2026-11-15h)
         ambiance: ""               # fond sonore du lieu, une phrase en anglais, sans musique ni voix
         # facultatifs (absents : ceux du projet sont gardes) :
         date_perso: "2026-12-19"   # date du personnage, fictive, entre guillemets
         contexte: ""               # contexte du moment, une ligne en francais
         continuite:                # ecrite une fois pour les cinq temps ; voir "Continuite et raccords"
           lieu: "in ..."
           tenue: "wearing ..."
           cheveux: ""
           lumiere: "..."
           pdv: "..."
         partenaire: "a 30 year old man, short brown hair, grey sweater, dark jeans"   # des qu'un plan remplit "autres" (modele 2026-11-16a)
         reference: plan01          # nom d'un plan du temps 1 de ce fichier
         garder:                    # facultatif : nom francais d'une tenue ou d'un lieu nouveau (proposes d'office)
           tenues: ["robe rouge a fines bretelles | wearing a red slip dress with thin straps"]
           lieux: []
       defaults:
         seed: 100
         # loras: [nom]       # noms du catalogue ; s'ajoutent aux LoRA par defaut du temps, posees sur le projet
       shots:
         - name: plan01       # unique dans le fichier, lettres, chiffres et _
           temps: 1           # obligatoire : 1 a 5 (voir "Un projet en cinq temps") ; plans dans l'ordre des temps
           titre: "..."       # nom de la scene dans la page (facultatif)
           still: "..."       # obligatoire
           motion: "She ..."  # facultatif : sans lui, la scene reste une image fixe
           texte: ""          # texte incruste au montage (facultatif)
           raccord: coupe     # coupe, continu ou arrivee (facultatif)
           transition: coupe  # obligatoire sauf premier plan et raccord sans coupe : coupe, fondu, fondu_lent, filage,
                              # filage_gauche, filage_haut, filage_bas, glisse, glisse_gauche, zoom, dezoom
           camera: fixe       # obligatoire sauf raccord sans coupe : fixe, avance, recul, gauche, droite, haut, bas,
                              # avance_vif, recul_vif (voir "Continuite et raccords")
           cran: 1            # 1 a 5, ne redescend pas (voir "Controle des plans")
           pose:              # obligatoire sauf raccord continu (modele 2026-11-15g) : cadrage, angle, position, regard ;
                              # facultatifs : appui, bassin, genoux, mains
             cadrage: "medium shot"
             angle: "from a three-quarter side angle"
             position: "sitting cross-legged on the mat"
             regard: "head turned to the left, eyes looking away toward the window, not looking at the camera"
           contact: ""        # facultatif : ce que son corps touche et ou
           autres: ""         # facultatif : les autres personnes visibles a l'image ; vide quand elle est seule
           moment: acte       # temps 4 et 5, obligatoire : acte, transition, final ou calme
           acte: ""           # la position, quand moment vaut acte ou final
           retire: []         # temps 2 a 5, obligatoire : liste entiere des vetements de la fiche qu'elle ne porte plus
           etat: ""           # facultatif : ou ils sont passes, comment le reste est porte

   Champs repris par plan : `name`, `still`, `motion`, `end_edit`, `tattoos`, `loras`, `seed`,
   `temps`, `titre`, `texte`, `voix`, `son`, `role`, `raccord`, `transition`, `camera`, `libre`, `cran`, `pose`, `contact`, `autres`, `retire`, `etat`, `moment`, `acte`. 40 plans au plus par fichier, 10 par temps. `steps`, `image`,
   `edit`, `suite_de`, `end_image` et `character` ne sont pas repris (un depot qui en porte est refuse) ; `body` et `dest` sont inutiles (le temps et la fiche du personnage en
   tiennent lieu).
   **Une video, un fichier** (modele `2026-11-15e`) : les cinq temps, ou ceux qui sont demandes, dans le meme
   fichier. Chaque plan dit son `temps` et les plans se suivent dans l'ordre des temps ; chaque temps est une video a
   part, donc son premier plan n'a pas de `transition` et un raccord ne traverse pas deux temps. Une video nouvelle ne
   nomme pas de `projet` (elle porte `personnage` et `titre`) : la page ouvre le projet. Ne jamais deviner un numero
   de projet. L'ancienne forme (un fichier par temps, avec `atelier.temps` et `projet_de`) reste lue, mais ne
   s'importe pas toute seule : ne plus l'ecrire.
   Date du personnage : pour un nouveau projet, la mettre dans le fichier (celle donnee par
   le proprietaire) ; sans elle, la page prend le jour de l'import. Pour un projet existant, ne pas la
   remettre : celle du projet fait foi. Une date mal formee bloque le depot.
3. **Ne pas lancer le pilote sur ce fichier.** Un fichier accepte est importe par la page toute seule, sans bouton,
   des que le proprietaire l'ouvre et qu'aucun calcul ne tourne : les plans deviennent les scenes de leur temps. Un
   fichier refuse n'ouvre rien : il reste affiche a l'accueil de la Production avec sa raison (bloc `atelier` absent,
   `temps` invalide, nom en double, `still` manquant, decoupage non dit, pose incomplete, date mal formee). Le verificateur dit la meme
   chose avant : ne jamais annoncer un fichier qu'il refuse.
4. **Corriger** : modifier le meme fichier, sans changer les `name`. La page reprend le fichier toute seule ; les
   scenes sont remplacees une a une, et la prise retenue d'une scene deja faite est gardee meme si son texte change (rien n'est refait sans demande ; le nouveau texte sert a la prochaine prise). Un plan
   retire du fichier quitte le projet. Ce que le proprietaire regle dans la page et que le fichier ne dit pas reste
   en place (ses LoRA, ses prises choisies).
   Les textes de publication remplis dans le fichier remplacent ceux du projet a chaque import.

## Pose decomposee et retour du controle
Un plan porte, en plus de `still`, le bloc `pose` (`cadrage`, `angle`, `position`, `appui`, `bassin`, `genoux`,
`mains`, `regard`) et les champs facultatifs `contact` et `autres`, en anglais, une courte phrase chacun. Un champ
rempli est ajoute a la description envoyee au modele d'image (la pose en tete, dans cet ordre ; `autres` a la fin),
puis verifie a part par le controle automatique (une question oui/non par champ). Ne pas le redire dans `still`.

**Rendu de la video (modele `2026-11-15h`).** `atelier.rendu` vaut `main` (telephone tenu, l'image bouge un peu) ou
`pose` (telephone pose, image stable) ; absent, le projet garde le sien (`main` pour un nouveau projet). Le script le
propose, le proprietaire le change dans les reglages du montage (« Rendu »). Tout le suit : en `main`, les clips
recoivent la phrase `motion_suffix` (tenu a la main) et le montage ajoute le tremble ; sinon ils recoivent
`motion_suffix_pose` (camera fixe) et le montage n'ajoute aucun tremble. Les clips prennent le rendu au moment ou ils
sont fabriques. Le controle des plans signale un rendu « pose » dont plus d'un quart des plans bougent la camera, et un
rendu « main » dont le `pdv` decrit un telephone pose. Regle pour le scenariste : `rendu`, `pdv` et `camera` des plans
disent la meme chose.

**Pose obligatoire (modele `2026-11-15g`).** Le modele d'image donne le plus de poids au debut de la description et,
sans precision, rend toujours la meme photo : une femme de face, debout ou a genoux, cadree a la taille, les yeux dans
l'objectif (essais du 15/11/2026 : ni les LoRA ni la fiche de continuite n'y changent rien, seule la redaction compte).
Tout plan qui a sa propre image (tous sauf un raccord `continu`) remplit donc quatre champs, sinon le depot est refuse :

- `cadrage` : la taille du plan. Un gros plan dit ce qui remplit l'image et ou elle est coupee (`extreme close-up
  portrait, her face fills the frame, cropped just below the collarbones`) ; `close-up` seul rend un plan a la taille.
- `angle` : d'ou la camera la voit (`from a three-quarter side angle`, `shot straight on at chest height`,
  `from behind`). Quand il est rempli, le `pdv` de la fiche de continuite n'est pas ajoute : les deux se contrediraient.
- `position` : le corps entier, jambes comprises (`sitting cross-legged on the mat`, pas seulement `sitting`).
- `regard` : la tete et les yeux. Si elle ne regarde pas l'objectif, l'ecrire en toutes lettres (`head turned to the
  left, eyes looking away toward the window, not looking at the camera`).

`still` garde le reste : l'expression, les objets, le detail. **Gros plan au temps 1** : la tenue entiere de la fiche
de continuite n'est pas ajoutee (elle elargit le cadre) ; `still` dit ce qu'on en voit (`thin black tank top straps on
her shoulders`), sinon le depot est refuse. Le controle automatique ne cherche pas le decor dans un gros plan.
Les scenes ecrites dans la page et les scripts d'un modele anterieur gardent ces champs facultatifs.

`autres` decrit les autres personnes visibles a l'image (qui, ou, quelle partie du corps). Vide dans le cas courant :
elle est seule, et le controle signale toute autre personne. Ne pas le remplir pour quelqu'un qui reste hors champ.
Toute personne decrite est adulte et fictive (`docs/compliance.md`).

**Continuite des vetements et partenaire (modele `2026-11-16a`).** Une video se passe dans un lieu, sous une lumiere,
avec une tenue de depart (celle de la fiche de continuite) qui se defait peu a peu. Pour que la piece, la lumiere et
les habits tiennent d'une image a l'autre, le script dit l'etat, la Production fait le reste :

- `retire` (par plan, obligatoire aux temps 2 a 4 sur tout plan qui a sa propre image) : la liste **entiere** des
  vetements de la tenue de la fiche qu'elle ne porte plus a cet instant, un par ligne, avec les mots de la fiche
  (`"the beige blazer"`). `retire: []` : elle porte encore tout. La liste s'allonge d'un plan a l'autre ; un vetement
  n'en sort que s'il est remis. Chaque vetement de la liste est verifie sur l'image (« le porte-t-elle encore ? »).
- `etat` (par plan, facultatif) : ou sont passes les vetements retires (`"the blazer lies on the armrest"`) et comment
  le reste est porte (ouvert, releve, glisse). C'est l'etat entier a cet instant : le redire tant qu'il est vrai.
- `still` continue de dire ce qu'elle porte a cet instant ; `retire` et `etat` ne le remplacent pas, ils doivent dire
  la meme chose.
- Au temps 1, un plan dont `retire` n'est pas vide dit lui aussi dans `still` ce qu'elle porte encore (`"wearing a white
  t-shirt and blue jeans, barefoot"`) : la tenue entiere de la fiche n'est alors plus ajoutee (elle remettrait le vetement).
- `atelier.continuite.lieu` : **recopier mot pour mot** la ligne anglaise d'un lieu du personnage (liste `lieux` de sa
  fiche) quand la video s'y passe. Si ce lieu a une image retenue dans sa bibliotheque, l'import regle tout seul le
  projet sur le tirage « lieu de la bibliotheque » aux temps du script : la piece et la lumiere sont alors tenues sans
  aucun reglage du proprietaire. Les details propres a la video (un tapis, un objet) vont dans les plans, pas dans cette
  ligne. Une ligne differente n'est pas refusee (lieu nouveau, que le proprietaire ajoutera), mais le verificateur le
  signale et donne les lignes connues.
- `atelier.partenaire` : l'autre personne, decrite **une seule fois** (age adulte, physique, habits). Obligatoire des
  qu'un plan remplit `autres`. Dans `autres`, ne dire que ou il est et ce qu'il fait (`"he sits next to her on the
  sofa, turned toward her"`) : son image est faite une fois puis ajoutee a chaque plan, il reste donc le meme.
- Choisir la vue **par temps et s'y tenir** : soit le partenaire est visible en entier (plan vu de l'exterieur, `autres`
  rempli), soit la scene est vue par ses yeux (`angle: "seen through his eyes, point of view"` ; `autres` ne decrit
  alors que ce qu'on voit de lui, ses mains par exemple). Ne pas alterner les deux d'un plan a l'autre d'un meme temps.
- Le lieu et la lumiere ne se redisent pas : ce sont ceux de la fiche de continuite pour toute la video.

Ce que fait la Production (tirage « lieu de la bibliotheque », ou `auto`, et image du lieu presente) : une image d'elle
en tenue complete dans le lieu est faite une fois ; chaque plan en part, avec la photo du lieu et l'etat ; le brouillon
est relu (pose, vetements retires, partenaire) et refait une fois s'il est faux ; elle seule : pose imposee et decor
gele ; a deux : le partenaire est ajoute au brouillon et l'image finale part du brouillon ; les couleurs sont accordees
sur le brouillon. Sans `retire` ni `etat` (scripts anterieurs), rien ne change.

Tenues et lieux nouveaux. Les listes `tenues` et `lieux` de la fiche du personnage sont sa garde-robe et ses lieux
de vie : on y pioche, mais une discussion peut en inventer d'autres, et rien ne l'interdit. Le scenariste n'a rien a
declarer : la page compare d'elle-meme la tenue et le lieu de la fiche de continuite a la fiche du personnage et,
s'ils sont nouveaux, les montre au proprietaire une fois une image retenue (« A garder pour ... ? »). Lui seul
decide : il donne un nom court en francais et l'ajoute a la fiche, ou l'ecarte. Le scenariste ne modifie jamais la
fiche lui-meme. Le bloc `atelier.garder` (modele `2026-11-15f`) reste facultatif : il sert a souffler le nom
francais (`francais | anglais`, l'anglais mot pour mot comme dans la continuite) ou a proposer une tenue qui n'est
pas celle de la continuite. A la video suivante, la tenue se reprend dans la fiche,
mot pour mot : pour le modele d'image, d'autres mots font un autre vetement.

Le retour de tournage, a lire avant d'ecrire la video suivante :

    python3 tools/triage/verifier.py --retour            # chaque script importe, en une ligne
    python3 tools/triage/verifier.py --retour mavideo    # le detail du script mavideo.yaml, scene par scene
    python3 tools/triage/verifier.py --notes pNNNN       # le meme detail pour un projet entier

La ligne d'un script : nombre de scenes, images retenues, clips faits, scenes refaites, note moyenne. Par scene : le
nombre d'images faites (plus d'une : la scene a ete refaite), si une image est retenue et un clip fait, la note de
l'image retenue (sinon la mieux notee), les points douteux ou absents (decor, tenue, geste, objet, cadrage, chaque
champ de pose) et les cases cochees par le proprietaire. Aucun texte libre : des valeurs fermees et des nombres.
Toujours a jour : la commande lit les donnees du moment, il n'y a pas de fichier a attendre.

## Verifier un script
Avant d'annoncer un fichier au proprietaire, le passer au verificateur (sur le serveur, compte `debian`, sans
GPU ni IA, lecture seule) :

    cd /home/debian/Depotclaude
    python3 tools/triage/verifier.py server/jobs/atelier/<nom>.yaml [autre.yaml ...]
    python3 tools/triage/verifier.py --etat    # modeles en cours, personnages, projets

Il dit ce que la page dira : `REFUSE` (le depot ne sera pas importable), `PERIME` (la ligne `modele` n'est pas
celle du modele en cours), `GRAVE` et `remarque` (controle des plans, avec le nom du plan), ou "rien a corriger".
Code de sortie : 0 rien a corriger, 1 des remarques restent, 2 refuse ou perime. Corriger et relancer jusqu'a 0 ;
une remarque laissee expres s'explique dans `note`. Le controle des plans passe sur chaque temps du fichier.

## Livrer une fiche de casting
L'agent peut aussi creer un personnage. Il copie `server/jobs/personnage.modele.yaml` (seule reference du
format, avec sa ligne `modele` et son historique) vers `server/jobs/atelier/personnages/<nom_court>.yaml`, le
remplit et le verifie avec le meme outil. La fiche apparait dans la page Production, Casting, sous "Fiches livrees
par votre directeur de casting" (et un rappel a l'accueil) : le proprietaire l'ouvre dans le formulaire du personnage,
la corrige et l'enregistre. Rien n'entre en service sans lui ; une fiche de moins de 21 ans est refusee.
`generation.lora` reste vide : la LoRA du visage est entrainee par le proprietaire, et sans elle le visage change
d'une image a l'autre. Le nom court du fichier est celui qu'on ecrit ensuite dans `atelier.personnage`.

Une fois la fiche enregistree, l'atelier du personnage s'ouvre sur l'onglet "Debuter", qui guide le proprietaire
etape par etape : des portraits tires de `generation.identite` et `generation.visage` (il en retient un), la galerie
d'expressions, le corps de reference (`generation.identite`, `allure`, `corps`) puis les planches (dans la premiere
tenue de la liste, qui doit etre simple et tous publics), l'entrainement de la LoRA sur les images gardees, puis une image par lieu et par
tenue. La fiche fournit donc tout ce que ces etapes consomment : la soigner a ces endroits.

**Physique en quatre cases** (modele de fiche 2026-11-17) : `generation` range la description du personnage, en
anglais, dans quatre cases qui ne se repetent pas. `identite` : age, origine, peau, cheveux. `allure` : taille et
silhouette d'ensemble. `visage` : forme du visage, yeux, sourcils, nez, bouche. `corps` : taille, hanches, jambes
(le proprietaire le complete). La Production compose chaque image a partir de ces cases : un portrait reprend
identite + visage, une image du corps identite + allure + corps, une scene les quatre, dans cet ordre.
`zimage_prefix` n'est plus a remplir (il est compose des trois premieres cases). Le verificateur signale une case
vide et un mot range dans la mauvaise case (un mot du corps dans `visage`, par exemple). Ce qu'une case ne dit pas
est tire au sort dans les premieres images : ecrire ce qui compte pour le personnage, laisser le reste.

**Expressions** (modele de fiche 2026-11-16) : `expressions` liste 3 a 6 mimiques propres au personnage, forme
"francais | anglais", le visage seul (ni tenue, ni lieu). La Production fabrique une image du visage pour chacune,
puis pour une liste commune (neutral expression, soft smile, laughing, surprised, pouting, pensive...). Les
images gardees entrent dans le jeu d'entrainement de la LoRA, legendees avec ces memes mots anglais : le
scenariste a donc interet a reprendre la partie anglaise mot pour mot dans `still` quand il veut cette mimique.

## Skills de l'agent
`agents/girls-ai-scenariste/SKILL.md` et `agents/girls-ai-casting/SKILL.md` : deux skills a installer dans
l'agent du proprietaire (par un lien vers ces dossiers). Ils ne contiennent pas le format : ils imposent de
relire a chaque seance ce document, `server/jobs/modele.yaml` et `server/jobs/personnage.modele.yaml`, puis de
verifier avant de livrer. Une evolution du format se fait donc ici et dans les modeles, pas dans les skills.

Les fichiers de `server/jobs/atelier/` ne sont pas suivis par git. Le lancement direct du pilote
(ci-dessous) reste possible pour des essais hors Production : ces images vont dans les Rushes, pas dans un projet.

## Commandes (depuis `/home/debian/Depotclaude/server`)
    docker compose run --rm pilot depenses                            # depense du jour / plafond
    docker compose run --rm pilot run jobs/<plan>.yaml --stills-only  # images seules
    docker compose run --rm pilot run jobs/<plan>.yaml                # images puis clips (plans avec "motion")
    docker compose run --rm pilot lora list                           # LoRA supplementaires disponibles
    docker compose run --rm pilot son "Quiet kitchen room tone" --nom cuisine   # ambiance sonore, rangee dans data/audio
    docker compose run --rm pilot pods                                # pods en cours

Le pilote cree un pod, calcule, supprime le pod et ecrit un rapport (duree, cout) a la fin de sa
sortie. Code de sortie 0 : tout est fait ; 1 : au moins un plan a echoue ; 2 : arret (plafond,
pas de machine disponible, cle refusee).

## Format d'un fichier de plans
**La seule reference est `server/jobs/modele.yaml`**, tenu a jour a chaque evolution du pilote.
Avant d'ecrire un plan, relire ce fichier (il peut avoir change depuis la derniere fois), le copier
sous un autre nom dans `server/jobs/` (ou `server/jobs/atelier/` pour un depot) et l'adapter. Ne pas partir d'un ancien plan, d'un exemple du
dossier ni de sa memoire : ils peuvent etre perimes.

- Recopier la ligne `modele: "<date>"` telle quelle. Le pilote la compare a sa version et ecrit
  "ATTENTION : plan ecrit d'apres le modele ..." si le plan est en retard : dans ce cas, refaire le
  plan d'apres le modele en cours avant de relancer.
- N'utiliser que les champs presents dans le modele. Un champ inconnu est ignore sans message.
- Ne pas remplir `body` ni `dest` (reserves au proprietaire).

Le physique du personnage est ajoute par le pilote devant chaque image, d'apres les quatre cases de sa fiche
(identite, allure, visage, corps ; `verifier.py --etat` les affiche pour chaque personnage). Un plan ne redit donc
jamais son age, son origine, sa peau, ses cheveux au repos, son visage ni ses formes : une seconde description,
meme proche, entre en concurrence avec la fiche et le personnage change d'un plan a l'autre. Un plan dit seulement
ce qui change : la pose, le geste, l'expression, la tenue et son etat, le lieu, la lumiere, et `cheveux` quand la
coiffure differe de la fiche (attaches, mouilles). Ne pas decrire non plus les tatouages (le LoRA les porte ;
les decrire les double).

## Resultats et couts
- Images et clips : `server/data/inbox/<name>_<plan>.png|mp4`, visibles dans le Tri.
- Rapport : `server/data/work/<name>/report.json`. Registre des depenses : `server/data/depenses.jsonl`.
- Reperes (RTX PRO 4500, 0,72 $/h) : demarrage du pod ~1 a 5 min ; image ~9 s ; 20 images
  coute ~0,05 $. Clip 5 s en 480p ~0,035 $ (RTX 4090).

## File d'attente des calculs et finition des images (15/11/2026)

- **File d'attente.** Un seul calcul tourne a la fois. Un lancement demande pendant qu'un calcul tourne (images, clips, sons, chaine, comparaison, planches, bibliotheque, entrainement) n'est plus refuse : il est mis en file (`data/file_attente.json`, 12 au plus) et part tout seul a la fin du calcul en cours, dans l'ordre. Le pod reste en veille dix minutes : les lancements de la file se suivent sur le meme pod. La file s'affiche en haut de la Production, chaque ligne peut etre retiree. Un lancement refuse a sa sortie de file (devis au-dessus du plafond, par exemple) est signale au meme endroit. Les envois de photos ne passent pas par la file.
- **Finition.** Reglage `finition` de `persona/production.yaml` (ou `defaults.finition` d'un plan) : chaque image Z-Image est agrandie une fois et demie puis redessinee legerement a cette taille (`workflows.finition`), avec le meme texte et les memes LoRA. Les images creees par retouche (tirage « ref ») ne sont pas concernees. Activee le 15/11/2026 apres essai sur p0004 (memes tirages avec et sans : meme image, visage et mains plus nets ; 8 secondes de plus par image ; de petits details peuvent apparaitre, bague ou bouton).
- **Schemas.** La page `#/schemas` de la Production (bouton « Schemas ») montre l'arbre de decision de la fabrication des images (`SCH` dans `tools/triage/atelier.html`) ; onglets Video et Son a remplir. A tenir a jour avec ce document quand la chaine change.
