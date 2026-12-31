# OasisLink et Iris : parcours natifs activés

Lot du 28 octobre 2026 sur `codex/botghost-integration`, à partir de la branche
`security/audit-fixes` et du premier raccordement `8b990d8`. Les fonctionnalités
natives sont maintenant activées par défaut dans le code. Aucun test n’a envoyé de
message réel, appliqué de rôle ou touché à la base de production.

## Déployer ce lot

1. Déployer **le backend et le frontend de cette branche**, puis redémarrer le backend.
2. Si ces variables ont été explicitement fixées à `false` sur l’hébergeur, les remettre
   à `true` : `CASEWORK_ENABLED`, `IRIS_NATIVE_WORKFLOWS_ENABLED`,
   `CASEWORK_LEGACY_CLOSURE_ENABLED`. Les défauts du nouveau code sont `true`.
3. Dans le module Responsable, ouvrir **Parcours Discord et rôles**
   (`/responsable/parcours-discord`). Les identifiants et GIF fournis sont préremplis.
   Vérifier les destinations, notamment le salon des alertes Staff de convocation.
4. Sur Discord, choisir **l’application OasisLink**, puis publier les panneaux natifs :
   `/panel verification`, `/panel contact-staff`, `/panel soutient`.
5. Arrêter l’utilisation des producteurs et commandes de tickets BotGhost correspondants.
   La publication remplace les trois anciens messages publics connus ; elle ne peut
   pas supprimer les commandes appartenant à une autre application Discord.

Les commandes sont enregistrées individuellement au démarrage, sans synchronisation
qui supprimerait les autres commandes du bot. Un échec de l’un des modules n’empêche
pas les autres commandes de s’enregistrer. L’activation est celle du code déployé :
la modification locale ne redémarre pas elle-même le serveur d’hébergement.

L'enregistrement individuel utilise le client HTTP de discord.py afin de respecter
les limites et les délais `retry_after` de Discord, notamment au démarrage (HTTP 429).
Une validation suit les étapes accès, bienvenue avec GIF, puis archivage. Si une
étape échoue, sa cause est affichée dans « Étapes d'application » du dossier Iris
et journalisée avec le membre et le nom de l'étape. « Vérifier et reprendre l'action »
conserve les étapes déjà confirmées, donc ne réattribue pas les rôles déjà appliqués.
Un envoi explicitement refusé peut être retenté ; un délai réseau ambigu doit être
réconcilié avec Discord avant répétition. Les dossiers en mode Formation / test
n'appliquent aucun rôle et n'envoient aucun accueil réel.
Les étapes d'une action de formation sont affichées « Simulé » et gardent ce statut
même après un retour du dossier en mode réel. Pour tester une admission réelle,
un Responsable repasse le dossier en mode réel puis le membre soumet un nouveau
formulaire : les décisions simulées ne sont jamais rejouées. Une validation réelle
avec reçu d'envoi affiche le lien du message de bienvenue et son salon dans Iris.

### Lecture du salon des formulaires

Le salon présente un mini panneau de prise en charge (membre, état, intervenant,
bouton violet « Je m’en occupe » et lien Iris). Les actions Valider, Créer un ticket
et Clore sont placées dans le formulaire du fil. Les réponses complètes sont publiées dans un fil associé au panneau,
avec un bouton « Lire le formulaire ». Les anciens panneaux sont convertis sur
place au prochain cycle, sans second panneau. Le bot doit pouvoir créer des fils
publics et écrire dans les fils ; leur accès reste celui du salon Staff privé.
Les IDs du fil et du message de réponses sont conservés pour actualiser le même
formulaire, retrouver un fil créé malgré une réponse réseau perdue et retirer les
réponses Discord si le dernier formulaire est supprimé dans Iris.

Après une décision finale (validation, refus ou clôture), le mini panneau et son
fil sont supprimés de Discord ; le dossier complet reste archivé dans Iris. Le
nettoyage reprend après une coupure et traite une disparition déjà effective comme
un succès. Son état et les erreurs de permissions sont visibles dans Iris. Il
nettoie aussi les panneaux des exercices terminés, sans appliquer leurs effets
simulés. Un nouveau formulaire attend la fin d'un nettoyage en cours pour éviter
de mélanger les panneaux de deux tentatives.

La soumission, une action Staff et une reprise réveillent immédiatement le worker
de vérification existant, sans lancer de second exécuteur. Le contrôle périodique
reste un secours ; Iris actualise les étapes et le nettoyage toutes les trois
secondes pendant leur traitement. Les limites et temps de réponse Discord restent
applicables.

Le contrôle de publication reconnaît les rôles Opérateur/Opérateur en formation
configurés dans les variables existantes. Pour le serveur Oasis uniquement
(`1081957992188088391`), il reconnaît également les lecteurs déjà présents et
identifiés dans les logs : Bots `1081957992381042821`, Opérateur en formation
`1323371858686382100`, Opérateur `1321629751840084040`.
`VERIFICATION_REVIEW_READER_ROLE_IDS` permet de remplacer cette liste complémentaire
par des IDs séparés par des virgules (une valeur vide supprime ces défauts).
Cette liste autorise la publication dans un salon que ces rôles peuvent déjà lire :
elle ne modifie aucune permission Discord et n'accorde aucun droit de décision
ou d'accès aux pages Iris. Les contrôles Staff/Responsable des actions restent actifs.

## Commandes disponibles

Les tickets natifs, notamment ceux des formulaires, proposent un sélecteur permanent
dans leur message d'ouverture : prise en charge, ajout/retrait d'un participant,
réattribution, suspension/réouverture, restriction/levée et clôture. L'ajout, le
retrait et la réattribution ouvrent un modal avec sélecteur Discord de membre et
motif requis, suivi d'une confirmation privée. Les opérations de permissions sont
traitées à la confirmation ; la clôture conserve sa sauvegarde complète en arrière-plan.
La restriction reste réservée aux Administrateurs et indisponible pour les soutiens.
Les droits sont recontrôlés au choix, à la soumission et avant application. Les
panneaux existants sont modifiés sur place et leurs interactions sont enregistrées
dès la création d'un nouveau salon, sans attendre un redémarrage du bot.

| Commande OasisLink | Usage et droits |
| --- | --- |
| `/panel verification` | Admission ; Responsable ou Administrateur |
| `/panel-vérification` | Alias du même panneau d’admission |
| `/panel contact-staff` | Contact Staff ; Administrateur |
| `/panel soutient` | Demande de soutien ; Responsable ou Administrateur |
| `/panel moderation` | Panneau privé du Staff, sélection du membre puis convocation/bulle |
| `/convocation membre [formation]` | Préparer une convocation, avec contrôle des cibles Staff |
| `/bulle membre [formation]` | Échange privé rassurant, sans motif disciplinaire |
| `/dossier` | Actions privées du dossier lié au salon |
| `/purgatoire membre action` | Entrée/sortie avec motif et confirmation, tous les Staff |
| `/lockdown verrouiller` | Bloquer les messages et les fils d’un salon ; sauvegarde des permissions précédentes, Staff requis |
| `/lockdown ouvrir` | Restaurer les permissions de messages et de fils sauvegardées par OasisLink |
| `/lockdown ralentir` | Régler le mode lent de 0 à 21 600 secondes ; Staff requis |

Les boutons publics de Contact Staff et de demande de soutien sont ouverts aux membres.
Les droits de gestion sont revérifiés à chaque interaction. Le mode formation n’applique
aucun salon, rôle, MP ou sanction réelle.

## Paramètres fournis et conservés

| Rôle | ID |
| --- | --- |
| Membre | `1081957992381042822` |
| Non validé | `1081957992401997827` |
| 13-15 ans | `1081957992230047764` |
| 16-17 ans | `1081957992230047763` |
| 18-25 ans | `1081957992230047761` |
| 26 ans et plus | `1081957992230047760` |
| Purgatoire | `1523827999563186437` |

Les quatre GIF sont copiés dans `backend/assets/welcome/` et envoyés à Discord en
pièces jointes, avec une probabilité de 25 % chacun. Leur affichage ne dépend plus
de l’expiration des signatures CDN fournies. Ils peuvent être remplacés par un
upload GIF dans Iris. Les réglages persistants en base prennent le relais des défauts.
Les rôles Helper, Helper+, Staff, Responsable, coordination et les logs de sanctions
réutilisent la configuration du site.

`DISCORD_ADMIN_ROLE_ID` conserve son sens historique de coordination Helper.
L’Administrateur réel utilise `CASEWORK_ADMIN_ROLE_ID`, sinon le rôle existant
`SANCTION_PERMANENT_BAN_ADMIN_ROLE_ID` (`1321630097744199721`).

## Production des salons et coexistence

Les créations sont réservées en base avant l’appel Discord. Un membre ne peut pas
ouvrir simultanément deux Contacts Staff, même dans les deux variantes. Les demandes
de soutien distinguent attente, acceptation en cours, salon ouvert et refus.
Seuls les Helpers/Helpers+ acceptent ; seul le rôle de coordination refuse, avec motif.
Le refus est conservé indépendamment du MP et permet une nouvelle demande après
le délai anti-spam (`CASEWORK_REQUEST_COOLDOWN_SECONDS`, défaut 300 secondes).

Les nouveaux marqueurs ne contiennent pas ceux reconnus par l’ancien événement
BotGhost, qui utilisait `contains` :

| Famille native | Nom |
| --- | --- |
| Contact Staff | `💬・｜contact-staff-…` |
| Contact confidentiel | `🔒・｜contact-staff-…` |
| Convocation | `🛡️・｜convocation-…` |
| Bulle | `🫧・｜discussion-…` |
| Discussion de vérification | `📋・｜verification-…` |
| Soutien | `🌸・｜iris-soutien-…` |

Les anciens noms restent reconnus à l’import, dont `🌸・｜soutien-…`. Les soutiens
natifs alimentent aussi le module de suivi existant, sans écraser ses réattributions.
Les fichiers, avatars et conversations des dossiers sont conservés par le moteur
paginé de dossiers. La vue 360° évite de compter deux fois un soutien déjà fourni par
son ancienne source. Les droits des sources Casier/Soutien existantes restent inchangés.

Les indicateurs privés de BotGhost ne sont pas modifiables par Iris. Après une clôture
native d’un ancien salon, un ancien bouton BotGhost pourrait encore considérer son
ancien drapeau comme actif : utiliser les panneaux OasisLink après bascule et ne pas
republier les anciens producteurs. Les nouveaux verrous et demandes ne reposent plus
sur ces drapeaux.

## Gestion et confidentialité

Les dossiers disposent de prise en charge, réattribution, notes, recherche complète,
pagination, archives et fichiers protégés. Discord et Iris permettent aussi ajout/retrait
de participants, suspension/réouverture avec instantané, restriction/levée réservées
aux Administrateurs, et clôture après sauvegarde vérifiée. Les soutiens gardent la
lecture collective Helpers/Helpers+/Staff et ne peuvent pas être restreints à un seul
interlocuteur. Deux invités ordinaires au maximum y sont ajoutés.

Un contact confidentiel reste réservé au membre, aux Responsables et Administrateurs.
L’ajout d’un participant ne permet pas de contourner cette confidentialité. Une
attribution n’accorde aucun droit de lecture supplémentaire. Le bénéficiaire et les
accès de supervision ne peuvent pas être retirés comme de simples invités.

Une action interrompue est affichée « à vérifier ». Les demandes d’ouverture peuvent
être relues et reprises dans Iris, avec explication et confirmation d’un élément absent.
Une réponse Discord perdue ne déclenche pas une nouvelle création ou sanction aveugle.
Les opérations, consultations et demandes de reprise sont journalisées sans copier
les notes ou conversations dans le journal Responsable.

## Admissions et préavis IA

Le panneau présente les réponses au Staff, avec vues persistantes réinscrites au
redémarrage. Les seules décisions disponibles directement dans Discord sont prise
en charge, validation, ticket de discussion et clôture sans expulsion. Refus, kick,
ban, approfondissement et second avis passent par Iris avec justification argumentée.
La direction peut réattribuer un dossier d’admission.

Le préavis Anthropic est demandé explicitement dans Iris : citations vérifiées,
références choisies par un humain et aucune décision automatique. Un aperçu court
peut être publié temporairement dans le panneau Staff ; il expire ou est invalidé
lors du retrait d’une référence. Les archives complètes et explicitement décidées
peuvent être qualifiées manuellement comme exemples par un Responsable, sans
inventer leur date ou réattribuer leur ancienne décision au curateur. Les tests et
formations sont exclus durablement des références.

L’import du salon historique `1226848987559100458` est déclenché dans Iris par un
Responsable et parcourt les fils actifs, archivés publics et privés. Les informations
ambiguës restent signalées plutôt qu’inférées. La suppression d’un formulaire purge
ses réponses et références et laisse un tombstone contre sa réimportation.

Les kicks/bans réutilisent les protections de cible, verrous, baux de rôle temporaire,
casier et posts de logs existants. Le bannissement définitif exige le rôle Administrateur
prévu et le garde Staff de modération. Le plafond de modération IA à 3 000 tokens
n’est pas modifié.

## Purgatoire et alerte à trois jours

Tous les Staff peuvent demander entrée et sortie avec motif et confirmation. Les
cibles protégées ne sont pas sanctionnables. Le rôle d’accès initial Membre ou Non
validé et les overwrites sont sauvegardés avant mutation. Les autres rôles ne peuvent
pas redonner accès aux salons masqués. Les nouveaux salons sont pris en compte et
les instantanés ne sont pas remplacés par un état déjà restreint lors d’une reprise.
La sortie restitue le rôle et les permissions sauvegardés.

Les modifications d’accès d’un dossier impliquant un participant au Purgatoire et
la validation de ses accès d’admission attendent son rétablissement. Une opération
partielle reste réparable ; aucun délai d’expulsion ou de sanction n’est ajouté.

Une convocation ouverte sans réponse du membre depuis trois jours produit une
alerte dans la destination Staff configurée, après contrôle d’un historique complet.
Les destinations internes doivent être privées et accessibles aux seuls rôles prévus ;
un salon dont les droits sont trop larges est refusé. Aucune sanction automatique.

## Documentation et validation

- [Manuel de formation](../../output/pdf/iris-manuel-formation.pdf) : six pages.
- [Mémo Staff](../../output/pdf/iris-memo-staff.pdf) : une page.
- Suite backend hors ligne : **2 009 tests réussis**, six échecs déjà reproduits sur la
  base d’origine (cinq Web Push liés au venv, un cas historique d’agenda sous Python 3.13).
- Suite frontend complète : **105 tests réussis**. Build de production réussi avec
  avertissements d’ordre CSS existants et plugin ESLint indisponible dans le runtime local.
- Dix anciennes suites exigent un serveur de preview et/ou `/app` ; elles ne sont
  pas exécutées dans ce workspace. Aucun envoi ou rôle réel n’a servi de test.
- Les PDF ont été rendus et vérifiés ; aucune capture d’écran du site n’a été faite.

### Audit des tickets — 29 octobre 2026

- Une suspension ou restriction répétée ne remplace plus l’instantané des accès initiaux. Rouvrir un ticket suspendu avant de modifier ses participants ou sa confidentialité.
- Une action refusée avant toute mutation ne bloque plus le dossier : Iris affiche « Non appliquée » et son motif. Une réponse Discord incertaine conserve la reprise obligatoire de la même action et du même participant.
- La synchronisation ne démarre pas pendant une opération de permissions en attente, en cours ou incertaine. L’exécuteur respecte également le commutateur de désactivation des actions natives.
- Annuler une clôture restaure le statut précédent (suspendu ou restreint compris).
- Le panneau Discord suit l’intervenant actuel et l’état des accès, sans nouvelle mention lors des éditions. La réception d’un formulaire d’action est acquittée avant les vérifications réseau.
- Les motifs des opérations et leur participant restent dans les événements du dossier ; les réattributions et clôtures conservent aussi leur justification.

Validation hors ligne : 254 tests backend sur tickets, workflows natifs et préparation des vérifications ; 21 tests d’interface sur les pages de dossiers, suivis et rappels. Discord est simulé : cette validation ne confirme pas les permissions ni la disponibilité du déploiement réel. Aucune action n’a été appliquée aux tickets du serveur pendant cet audit.

### Défouloir : nettoyage quotidien à 5 h

Le worker `defouloir_reset` est activé par défaut. Chaque jour à 05:00 Europe/Paris (heure d’été/hiver comprise), il supprime tous les messages antérieurs à cette échéance du salon `1111018502552289421`, puis republie le règlement en Components V2, sans ping. Les messages épinglés sont aussi concernés. Les messages plus anciens que quatorze jours sont supprimés individuellement par discord.py.

Le bot doit avoir Voir le salon, Voir les anciens messages, Gérer les messages et Envoyer des messages. Le salon doit appartenir à la guilde configurée. Un redémarrage après 5 h rattrape l’exécution du jour si elle n’a pas été confirmée ; les messages écrits après 5 h restent conservés. Les phases et le verrou sont persistés dans `defouloir_runs`. Un échec de publication ne relance pas la purge. Un envoi à résultat incertain est réconcilié, jamais répété aveuglément.

Pour suspendre ce nettoyage : `DEFOULOIR_RESET_ENABLED=false`, puis redémarrer le backend. Désactiver l’ancien nettoyage BotGhost avant d’activer celui d’OasisLink pour éviter deux publications. Le texte de la capture est conservé ; l’emoji personnalisé non identifiable sur la capture est représenté par 🐕.

Validation : 9 tests hors ligne (horaire Paris/hiver/été, déduplication, désactivation, guilde, reprise après refus de publication et échec de purge). Aucune suppression réelle effectuée pendant le développement.

### Rôles à l’arrivée des membres

OasisLink attribue aux nouveaux membres humains du serveur configuré les rôles `1081957992401997827`, `1453835191067082793`, `1081957992381042818`, `1081957992297140303`, `1081957992246808693`, `1081957992209068162` et `1321608880052113428`. Les rôles déjà présents sont conservés. L’enregistrement statistique de l’arrivée reste actif. Les ajouts et rôles non attribuables sont consignés dans le journal Iris.

Le rôle du bot doit être au-dessus de ces sept rôles et disposer de Gérer les rôles. Un rôle absent ou non attribuable n’empêche pas l’attribution des autres. Cette fonctionnalité ne réattribue pas les rôles aux membres déjà présents au déploiement.

### Journal des connexions vocales

Les arrivées, départs et transferts vocaux sont publiés en Components V2 dans le post de forum `1550291270662881351` : vert, rouge et jaune, avatar du membre, mentions sans notification, noms/identifiants et date relative. Les changements micro/casque/stream sans changement de salon ne produisent aucun log. Tout événement impliquant `1527450106004115547` est ignoré, y compris les transferts vers ou depuis ce vocal.

Le bot doit pouvoir voir le post et envoyer des messages dans les fils. Un post archivé non verrouillé est rouvert ; un post verrouillé ou d’un autre serveur n’est pas utilisé. Le Gateway active explicitement `voice_states`. Désactiver le journal équivalent dans BotGhost si nécessaire pour éviter les doublons entre bots. Dans la carte de transfert, la première destination est libellée « Ancien Salon » et la seconde « Nouveau Salon » pour lever l’ambiguïté de la capture.

Validation : 15 tests hors ligne sur les transitions, l’exclusion, les trois cartes V2, l’absence de ping et le contrôle du post destinataire. Aucun log envoyé au serveur pendant les tests.

### `/iris-oasis` : diagnostic privé des intégrations

Commande réservée aux Responsables et Administrateurs, limitée à une exécution toutes les deux minutes par serveur. Elle est enregistrée indépendamment des parcours natifs pour rester utilisable lorsque ceux-ci sont désactivés. Le rapport V2 est privé, découpé en pages, avec trois états : contrôles OK, avertissements, erreurs. Le lancement et le résultat sont enregistrés dans les logs IRIS.

Contrôles : aller-retour MongoDB sur un témoin isolé nettoyé, fichier temporaire dans le stockage des archives nettoyé, connexion Gateway et intents, commandes locales/distantes, hiérarchie des rôles, catégories des tickets, santé des boucles supervisées et erreurs persistées des tickets, configuration des parcours, accueil web, réception des formulaires, bienvenue, logs vocaux, défouloir, rappels et salons de modération.

Ce diagnostic n’applique aucune sanction, ne crée aucun ticket et ne publie aucun message dans les salons testés. Il ne valide pas le parcours OAuth d’un utilisateur, les interactions complètes ni les réponses réelles de l’IA : la présence de la clé Anthropic est présentée comme une configuration à vérifier, sans appel facturé. Un état OK sur les permissions ne garantit pas à lui seul qu’une action complète réussira. Les erreurs techniques affichées sont filtrées pour ne pas exposer les secrets.

### Rappels communautaires à 18 h

OasisLink publie « Ma journée ? » chaque jour à 18 h, heure de Paris. Dans
« Positivité », le message d’objectif de la semaine paraît le dimanche à 18 h,
et le message de bilan le samedi à 10 h. « Comment je me sens ? » suit un cycle
de trois jours à 18 h, calé sur la publication BotGhost du 5 novembre 2026. Les
cartes Components V2 de « Comment je me sens ? » et « Ma journée ? » incluent
leurs images originales ; chaque message mentionne son propre rôle.

Pour basculer, désactiver ces trois programmations dans BotGhost, puis définir
`COMMUNITY_PROMPTS_ENABLED=true` dans le `.env` du déploiement et recréer le
backend. OasisLink doit pouvoir envoyer des messages, joindre les images et
mentionner les rôles concernés. En cas de redémarrage, la fenêtre de publication
se ferme à 18 h 30, sans rattrapage le lendemain. Un reçu par salon et par date
empêche les doubles publications.
