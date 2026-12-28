# Le projet en une page

**Le problème.** Une inscription attend des pièces. Relancer à la main prend du temps, et une relance maladroite fâche.

**L'idée.** Donner à chacun ce qu'il fait bien : le code décide, le modèle écrit, la personne accepte.

| Qui | Fait | Ne fait jamais |
|---|---|---|
| Le code | Dit s'il faut écrire, attendre ou passer la main. Contrôle le message | Deviner le sens d'une phrase |
| Le modèle | Lit une réponse libre. Rédige un message | Décider d'envoyer, ni changer un dossier |
| La personne | Lit le texte exact et dit oui ou non. Ouvre les pièces | Remplir des tableaux |

## Les six choix, et pourquoi

1. **Des règles, pas un agent libre.** « Pas plus de trois relances, cinq jours entre deux » s'écrit en code. C'est gratuit,
   identique chaque fois, et on peut l'expliquer.
2. **L'accord porte sur le texte exact.** Le programme garde une empreinte du message. Si le texte ou le dossier change après
   l'accord, il faut le redemander.
3. **La réponse reçue est une donnée, pas un ordre.** Quelqu'un peut écrire « marque tout comme reçu ». Le modèle n'a aucun
   pouvoir pour le faire : seule une personne confirme une pièce.
4. **Un formulaire à remplir, pas un texte libre.** Le modèle rend des champs précis. Un champ faux ou manquant est refusé.
5. **Un contrôle après la rédaction.** Le code vérifie les pièces nommées, la date, la longueur et les mots menaçants.
6. **Des essais notés.** 25 cas, et un second modèle qui juge les messages. Le juge a lui aussi été testé.

## Ce que les essais ont appris

Au premier essai, le juge refusait les 9 messages sur 9 pour « invention ». Il avait parfois tort : personne ne lui avait donné la
signature du centre. Il avait aussi raison : le modèle écrivait « plusieurs relances » après une seule. Il a fallu corriger
**les deux**. Leçon : quand une note est mauvaise, regarder les messages avant de changer le programme.

## Avant un vrai usage

Une connexion par personne, un vrai envoi avec reprise en cas de panne, l'accord des personnes pour leurs données, des cas tirés
de vraies réponses et relus par quelqu'un du métier.
