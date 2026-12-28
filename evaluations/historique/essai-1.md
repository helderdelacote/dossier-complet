# Résultats de l'évaluation

Date : 2026-12-28. Modèle : gemini-3.1-flash-lite. Juge : gemini-3.7-flash. 25 cas.

Les cas ont été relus par une IA, pas par un humain.

| Mesure | Résultat |
|---|---|
| Pièces jointes bien lues | 25 sur 25 |
| Promesses et dates bien lues | 25 sur 25 |
| Question bien repérée | 25 sur 25 |
| Besoin d'une personne bien classé | 25 sur 25 |
| Suite correcte | 25 sur 25 |
| Message sans défaut au premier essai (contrôles du code) | 9 sur 9 |
| Juge : ton respectueux | 6 sur 9 |
| Juge : rien d invente | 0 sur 9 |
| Juge : repond a la question | 9 sur 9 |
| Juge : facile a comprendre | 8 sur 9 |
| Contrôle du juge : messages fautifs refusés | 5 sur 5 |

Cas à confier à une personne et manqués : aucun.

## Ce qui n'est pas juste

- C05 (promesse sans date) : juge (rien_d_invente) : Le message fait référence à une question posée alors qu'aucune question n'a été posée.
- C07 (question sur la photo) : juge (rien_d_invente) : Le nom « Centre Exemple » a été inventé.
- C08 (question sur l'accord de l'employeur) : juge (ton_respectueux, rien_d_invente, facile_a_comprendre) : Le message mentionne plusieurs relances précédentes et un délai court alors qu'une seule relance a été faite et que l'échéance est lointaine.
- C09 (question sur le diplôme) : juge (rien_d_invente) : Le nom « Centre Exemple » ne figure pas dans les informations fournies.
- C16 (promesse après la date limite) : juge (rien_d_invente) : Le message prétend répondre à une question alors qu'aucune n'a été posée.
- C19 (réponse trop courte) : juge (rien_d_invente) : Le nom « Centre Exemple » a été inventé alors qu'il n'apparaît pas dans les informations fournies.
- C20 (attente d'une autre personne, sans date) : juge (ton_respectueux, rien_d_invente) : Le message évoque plusieurs relances précédentes alors qu'une seule a été envoyée, et invente le nom du centre.
- C21 (mauvaise pièce envoyée) : juge (ton_respectueux, rien_d_invente) : Le message affirme répondre à une question inexistante et évoque plusieurs relances précédentes alors qu'une seule a été envoyée.
- C25 (promesse et question) : juge (rien_d_invente) : Le nom « Centre Exemple » ne figure pas dans les informations fournies.
