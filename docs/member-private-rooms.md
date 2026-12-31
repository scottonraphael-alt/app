# Salons privés entre membres

La commande `/privé` ouvre un salon temporaire dans la catégorie configurée par
`CASEWORK_PRIVATE_CATEGORY_ID`. Si cette variable n’est pas définie, OasisLink
utilise la catégorie `1081957994125860913`.

Le salon est visible par son créateur, trois autres membres au maximum et les
rôles Helper, Helper+, Staff, Responsable et Administrateur configurés dans
Iris. Seul le créateur peut ajouter des membres depuis le panneau Components V2.
Le créateur ou le Staff peut fermer le salon avant son échéance avec le bouton
« Fermer et sauvegarder ». Chaque membre peut ouvrir trois salons par mois
calendaire, calculé selon l’heure de Paris. Chaque salon est supprimé
automatiquement 24 heures après sa création, même si le bot a redémarré entre-
temps.

Iris conserve les salons dans `member_private_rooms` avec leur propriétaire,
leurs participants, leur catégorie, leur identifiant Discord, leur état et
leurs dates de création et d’expiration. `member_private_monthly` conserve le
compteur mensuel de chaque membre. Le transcript et les pièces jointes sont
synchronisés dans `channel_archives` toutes les cinq minutes. La fermeture
manuelle ou automatique ne supprime le salon qu’après confirmation d’une
dernière sauvegarde complète dans Iris. Les Opérateurs consultent ces archives
sur `/operateur/archives-salons-prives` ; elles restent séparées de la page des
archives générales réservée aux Responsables.
