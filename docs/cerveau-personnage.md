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
