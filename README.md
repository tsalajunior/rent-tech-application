# RentTech

RentTech est une application métier web de gestion de la location de matériels
informatiques et électroniques. Elle accompagne les opérations de plusieurs
agences : gestion du parc, suivi des clients, création et suivi des locations,
retours, prolongations, notifications et rapports.

> **État du projet :** application Django fonctionnelle, avec une première PWA
> installable et un mode hors connexion limité à un écran informatif. Le
> déploiement public et les tests de bout en bout avec Playwright restent à
> préparer. La configuration Docker/Caddy actuelle est destinée au
> développement et aux essais sur réseau local, pas à la production.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Rôles et règles métier](#rôles-et-règles-métier)
- [Architecture et stack technique](#architecture-et-stack-technique)
- [Configuration de l’environnement](#configuration-de-lenvironnement)
- [Démarrage local avec Docker](#démarrage-local-avec-docker)
- [PWA : HTTP et HTTPS](#pwa--http-et-https)
- [Tests et contrôles](#tests-et-contrôles)
- [Sécurité et préparation à la production](#sécurité-et-préparation-à-la-production)
- [Documentation complémentaire](#documentation-complémentaire)
- [Suite du projet](#suite-du-projet)

## Fonctionnalités

- Gestion des agences, des utilisateurs, des catégories et des équipements.
- Gestion des clients et cloisonnement des données par agence.
- Création et suivi des locations, avec sélection d’équipements, disponibilité,
  dates, tarifs historiques et état de la location.
- Retour, annulation et prolongation selon les règles métier.
- Calcul des loyers, cautions et pénalités de retard.
- Tableaux de bord, statistiques de locations et indicateurs financiers.
- Rapports PDF, reçus de location et exports CSV.
- Notifications internes et rappels quotidiens d’échéance, planifiés à 08:00
  selon le fuseau `Asia/Kolkata`.
- Interface responsive rendue côté serveur avec des templates Django.
- PWA installable : manifeste, icônes, service worker et écran hors connexion.

Les rapports financiers présentent des montants calculés ou attendus; ils ne
constituent pas un registre de paiements réellement encaissés ou remboursés.

## Rôles et règles métier

### Administration centrale

Le superutilisateur dispose d’une vue inter-agences. Depuis l’interface métier,
il gère les agences, les comptes utilisateurs, les catégories et les
équipements. La modification et la suppression d’une location sont réservées
à ce rôle; les locations terminées ou annulées sont verrouillées.

### Employé d’agence

Un employé est associé à une agence par son profil. Il accède aux données et
aux opérations autorisées de cette agence uniquement. Il peut créer des
locations, enregistrer les retours, annuler une location lorsque les
conditions sont remplies et prolonger une location active.

### Règles principales du cycle de location

- Le client et tous les équipements d’une location doivent appartenir à la
  même agence. Seuls les équipements disponibles peuvent être loués.
- La date de début d’une nouvelle location ne peut pas précéder la date locale
  du jour; la date de retour prévue doit être postérieure à la date de début.
- La durée est calculée en jours calendaires. Le montant journalier appliqué à
  chaque équipement est conservé dans l’historique de location.
- La création vérifie la disponibilité côté serveur et enregistre la
  réservation de manière transactionnelle.
- La caution initiale correspond à 50 % du loyer. Le montant calculé à la
  création est un montant indicatif; aucun paiement n’est effectué par
  l’application.
- Une location retournée devient terminée. Une location active dont
  l’échéance est dépassée est affichée en retard. Une location terminée ou
  annulée n’est plus active.
- La session de connexion est un cookie de session navigateur. Sur un appareil
  partagé, la déconnexion explicite reste recommandée.
- La pénalité de retard actuelle est de 10 % du loyer applicable par jour de
  retard. La caution estimée à restituer ne peut pas être négative.
- L’annulation est limitée aux locations actives dans les 24 heures suivant
  leur création. La règle actuelle prévoit le remboursement de 90 % du loyer
  et de la totalité de la caution; l’application n’exécute pas le règlement.
- Les données, rapports et exports suivent le même périmètre d’agence que les
  écrans métier.

Les règles détaillées et les points encore à arbitrer sont décrits dans
`rent tech docs/regles_de_gestion.txt`.

## Architecture et stack technique

| Composant | Technologie / rôle |
|---|---|
| Application web | Python 3.11 dans l’image Docker, Django selon la plage déclarée dans `requirements.txt` |
| Interface | Templates Django, HTML/CSS, Tailwind CSS 4 pour les utilitaires |
| Base de données | PostgreSQL 15 (image Alpine dans Docker Compose) |
| Accès PostgreSQL | `psycopg2-binary` |
| PDF | ReportLab |
| Conteneurisation | Docker et Docker Compose |
| Proxy HTTPS de test local | Caddy 2 |
| PWA | Manifeste Web, service worker et ressources statiques sous `core/static/core/` |

Le projet Django est réparti principalement entre `config/` et `core/`.
L’application `core` contient les modèles, vues, formulaires, routes, tests,
templates, ressources statiques et commande de rappels. Le service `scheduler`
exécute les rappels quotidiens.

Tailwind est compilé en CSS statique. Le fichier compilé est
`core/static/core/css/output.css`; l’exécutable local Tailwind n’est pas
versionné. Après une modification de styles, il faut disposer de la CLI
Tailwind 4 et reconstruire ce fichier depuis PowerShell :

```powershell
.\tailwindcss.exe -i core\static\core\css\input.css -o core\static\core\css\output.css
```

## Configuration de l’environnement

Le fichier `.env` à la racine est ignoré par Git. Il sert à fournir les
paramètres de connexion PostgreSQL transmis au conteneur web :

- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`

Le service PostgreSQL de la configuration Compose actuelle contient encore
des paramètres de développement configurés dans le fichier Compose. Les
valeurs transmises au conteneur web doivent correspondre à celles de la base.
Cette configuration doit être refactorisée avant un déploiement de production.

Pour les essais HTTPS sur le réseau local, `RENTTECH_LAN_IP` indique l’adresse
IPv4 du PC hôte. La configuration utilise actuellement `192.168.1.12` par
défaut. Si l’adresse change, définissez la nouvelle valeur dans `.env` et
redémarrez les services concernés.

Ne placez aucun mot de passe, clé privée ou secret dans le README, dans les
tests ou dans un fichier versionné.

## Démarrage local avec Docker

Prérequis :

- Windows avec Docker Desktop et Docker Compose;
- un fichier `.env` local contenant les paramètres de connexion attendus;
- les ports requis disponibles sur le PC hôte.

Depuis la racine du dépôt, démarrer les services :

```powershell
docker compose up --build -d
```

Appliquer les migrations puis créer un compte administrateur initial :

```powershell
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

Vérifier l’état des services et consulter les journaux :

```powershell
docker compose ps
docker compose logs --tail 100 web
docker compose logs --tail 100 caddy
```

La configuration Compose actuelle publie le site via Caddy sur les ports 80 et
443. Le serveur Django est accessible au proxy sur le réseau Docker, et non
directement depuis le réseau local sur le port 8000. Le port hôte PostgreSQL
5433 reste publié pour le développement; il ne doit pas être exposé en
production.

## PWA : HTTP et HTTPS

### Règle des navigateurs

L’enregistrement du service worker nécessite un contexte sécurisé. Les
navigateurs autorisent généralement `localhost` pour le développement, mais
une adresse LAN en HTTP telle que `http://192.168.x.x` n’est pas un contexte
sécurisé. Dans ce dernier cas, l’application web peut s’afficher, mais le
service worker et l’installation PWA peuvent être refusés.

### Essai HTTP

Un premier essai a été réalisé sur le réseau local via HTTP avant la mise en
place du proxy HTTPS. Ce mode permettait de vérifier l’affichage web, mais ne
constitue pas le test complet de la PWA sur téléphone. La configuration
Compose actuelle est destinée à l’accès HTTPS via Caddy.

### Essai HTTPS sur le réseau local

Caddy sert le site à l’adresse de l’hôte configurée dans `RENTTECH_LAN_IP`.
Pour tester la PWA :

1. Connecter le PC et le téléphone au même réseau Wi-Fi.
2. Autoriser les ports 80 et 443 dans le pare-feu Windows pour le réseau privé.
3. Démarrer les conteneurs et ouvrir `https://<adresse-IP-du-PC>/login/`.
4. Approuver le certificat racine local Caddy sur chaque appareil utilisé.
   Cette étape est propre aux essais locaux; ne jamais installer un certificat
   racine provenant d’une source non fiable.
5. Se connecter une première fois en ligne. Sur iPhone, utiliser Safari puis
   **Partager → Sur l’écran d’accueil**; sur les navigateurs compatibles,
   sélectionner l’action d’installation proposée.
6. Après le premier chargement, couper la connexion réseau et ouvrir à nouveau
   l’application pour vérifier l’écran hors connexion.

Le manifeste définit l’application et ses icônes. Le service worker est servi
à la racine pour contrôler le périmètre de l’application. Caddy sert les
ressources statiques depuis `core/static/`; les pages HTML authentifiées ne
sont pas mises en cache.

Hors connexion, l’application affiche seulement une page informative. Les
données clients, locations et finances, les PDF, les exports et les mutations
métier restent indisponibles.

### Exposition publique HTTPS

La configuration Caddy actuelle utilise une autorité de certification locale
et une adresse IP privée. **Elle ne doit pas être exposée à Internet.** Une
mise en production nécessite notamment :

- un nom de domaine contrôlé et des enregistrements DNS pointant vers
  l’hébergement;
- un serveur public adapté (de préférence un VPS ou une plateforme cloud),
  avec les ports 80/443 autorisés et un certificat public renouvelable;
- un proxy configuré pour ce domaine et un serveur d’application de
  production, à la place du serveur Django de développement;
- des secrets externalisés, `DEBUG` désactivé, des paramètres Django de
  production validés et une base de données non accessible publiquement;
- des migrations planifiées, des sauvegardes testées, des journaux et une
  stratégie de mise à jour et de retour arrière.

Avec un certificat public valide, les téléphones n’ont pas à installer
manuellement d’autorité de confiance. La procédure complète doit être
finalisée et testée avant l’ouverture du service au public.

## Tests et contrôles

Les tests Django sont regroupés dans `core/tests.py`. Depuis l’environnement
Python du projet :

```powershell
python manage.py check
python manage.py test core.tests
```

Avec Docker :

```powershell
docker compose exec web python manage.py check
docker compose exec web python manage.py test core.tests
```

Après une modification PWA, vérifier au minimum :

- que le manifeste, les icônes, le CSS et le service worker répondent avec un
  statut HTTP réussi;
- que le navigateur active le service worker sous HTTPS;
- que les pages métier et les réponses authentifiées ne sont pas conservées
  hors ligne;
- que le navigateur affiche l’écran hors connexion lorsque le réseau est
  indisponible.

Les tests automatisés de bout en bout avec Playwright sont prévus après la
mise en ligne; ils ne font pas encore partie du dépôt.

## Sécurité et préparation à la production

La revue des autorisations a entraîné des corrections concernant la gestion
des agences, le cloisonnement des clients et les méthodes HTTP des actions
sensibles. Les tests correspondants sont dans `core/tests.py`. Le
cloisonnement des comptes staff dans l’administration Django reste à vérifier
dans l’environnement réel.

**Le dépôt et les documents de travail ne sont pas encore prêts à être publiés
en production. Avant tout commit ou déploiement public :**

- `rent tech docs/text.txt` contient des identifiants en clair : ne pas le
  versionner en l’état; supprimer ou anonymiser ces informations et remplacer
  les mots de passe concernés;
- la clé secrète Django et certains paramètres de la configuration Docker
  doivent être externalisés et renouvelés; ne pas réutiliser les valeurs de
  développement;
- retirer de l’exposition publique les ports de base de données et toute
  interface d’administration non nécessaire;
- vérifier `DEBUG`, `ALLOWED_HOSTS`, les origines CSRF, les cookies sécurisés,
  les permissions des comptes et la politique de sauvegarde;
- ne pas rediriger les ports de la box vers le PC de développement pour
  transformer l’essai local en déploiement public.

La revue statique consigne ses constats, corrections et vérifications restantes
dans `rent tech docs/revue_autorisations.txt`.

## Documentation complémentaire

Les références fonctionnelles et historiques du projet se trouvent dans
`rent tech docs/` :

- `regles_de_gestion.txt` : règles métier consolidées et décisions à arbitrer;
- `revue_autorisations.txt` : revue des accès, corrections et contrôles restant
  à effectuer;
- `Priorités — cycle de location.txt` : priorités historiques et suivi du
  cycle de location;
- `text.txt` : notes de développement historiques — **à assainir avant tout
  ajout au dépôt**, car elles contiennent des données d’accès.

Le code et les tests actuels font foi lorsqu’une note historique décrit comme
« à faire » une fonctionnalité désormais implémentée.

## Suite du projet

1. Nettoyer les secrets et identifiants présents dans les fichiers de travail
   et dans la configuration versionnée.
2. Finaliser l’hébergement public HTTPS et les paramètres Django de
   production.
3. Vérifier les autorisations de l’administration Django et les données de
   production.
4. Ajouter les tests Playwright couvrant les parcours métier principaux,
   l’installation PWA et le comportement hors connexion.
5. Faire évoluer ce README au rythme des décisions et des mises en production.
