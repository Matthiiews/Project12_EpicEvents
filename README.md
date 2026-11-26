# OC-P12 : EPICEVENT - Développez une architecture back-end sécurisée avec Python et SQL

<p align="center">
  <img src="IMG/logo_light.png#gh-light-mode-only" alt="logo-light" />
  <img src="IMG/logo_dark.png#gh-dark-mode-only" alt="logo-dark" />
</p>

![logo](IMG/Logo_EpicEvents.png)

[![forthebadge](https://forthebadge.com/images/badges/cc-0.svg)](https://forthebadge.com)
[![forthebadge](https://forthebadge.com/images/badges/made-with-python.svg)](https://forthebadge.com)
[![forthebadge](https://forthebadge.com/images/badges/built-with-love.svg)](https://forthebadge.com)
[![forthebadge](https://forthebadge.com/images/badges/made-with-markdown.svg)](https://forthebadge.com)
[![forthebadge](https://forthebadge.com/images/badges/code-style-black.svg)](https://forthebadge.com)
[![forthebadge](https://forthebadge.com/images/badges/made-in-python.svg)](https://forthebadge.com)

<p align="center">
    <a href="https://www.djangoproject.com">
    <img src="https://img.shields.io/badge/Django-5.0.4-092E20?style=flat&logo=django&logoColor=white" alt="django-badge">
  </a>
    <a href="https://sentry.io">
    <img src="https://img.shields.io/badge/Sentry-1.45.0-362D59?style=flat&logo=sentry&logoColor=white" alt="sentry-badge">
  </a>
</p>

## Description

Projet 12 du parcours OpenClassrooms - Epic Events -- développer une architecture back-end sécurisée avec Python et SQL

Epic Events est un programme CLI de gestion d'événements permettant de créer, mettre à jour et supprimer des employés, des clients, des contrats et des événements.

J'ai choisi d'utiliser l'ORM Django pour créer mes modèles, utiliser BaseCommand pour créer, mettre à jour, supprimer et également afficher un menu. En tant qu'outil d'administration, j'ai utilisé l'interface d'administration Django. La base de données est un Postgres SQL.
Mon système de permissions est intégré dans EpicEventCommand, où j'utilise un attribut de classe 'permission' pour vérifier si l'utilisateur a la permission d'accéder à la commande.

L'authentification est basée sur Django mais pour créer un jeton j'utilise le JWT. Pour intégrer le jeton dans les commandes, il y a un JWTTokenMixin. Ce mixin génère un jeton, vérifie le jeton et gère la connexion et la déconnexion de l'utilisateur.

Chaque employé a un rôle spécifique. Les rôles sont Vente, Support et Management. Chaque employé peut effectuer différentes opérations dans ce programme. Ces opérations sont basées sur les permissions et même le menu est basé sur le rôle spécifique de l'employé. Pour visualiser quel employé a accès à quelle opération, vous pouvez consulter le fichier : `cli/utils_menu.py.get_app_menu`.

## Installation

Ouvrir un terminal. Les deux chemins ci-dessous sont **exclusifs** : choisissez-en un.

### Avec Pipenv

1. `git clone https://github.com/Matthiiews/Project12_EpicEvents.git`
2. `cd Project12_EpicEvents`
3. `pipenv install` ou `pipenv install --dev` pour y ajouter les outils de développement (flake8, black, coverage)
4. `pipenv shell`

### Ou avec venv et pip

1. `git clone https://github.com/Matthiiews/Project12_EpicEvents.git`
2. `cd Project12_EpicEvents`
3. `python3 -m venv venv`
4. `. venv/bin/activate` on MacOS and Linux `venv\Scripts\activate` on Windows
5. `pip install -r requirements.txt` — ou `pip install -r requirements-dev.txt` pour y ajouter les outils de développement

N'enchaînez pas les deux : `pipenv install` installe depuis `Pipfile.lock`, et
`requirements.txt` est généré depuis ce même lock par `pipenv requirements`.
Les lancer l'un après l'autre réinstalle les mêmes paquets pour rien.

### Configuration de la base de données

1. Créez la base et le rôle applicatif dans PostgreSQL :

    `psql -U postgres`
    `CREATE DATABASE epicevents;`
    `CREATE ROLE epicevents_app WITH LOGIN CREATEDB;`
    `\password epicevents_app`
    `GRANT ALL PRIVILEGES ON DATABASE epicevents TO epicevents_app;`
    `\q`

    `\password` demande le mot de passe de façon interactive : il n'apparaît
    ni dans l'historique du shell, ni dans les journaux du serveur.
    `CREATEDB` est nécessaire pour que Django puisse créer la base de test.

### Variables d'environnement

1. Copiez le modèle : `cp .env_example .env`
2. Renseignez `DB_NAME`, `DB_USER`, `DB_PASSWORD` avec les valeurs de l'étape précédente.
3. Générez les deux clés secrètes :

    `python -c "from django.core.management.utils import get_random_secret_key as g; print('SECRET_KEY=' + g())" >> .env`
    `python -c "import secrets; print('TOKEN_SECRET_KEY=' + secrets.token_urlsafe(48))" >> .env`

4. `SENTRY_DSN` peut rester vide : la surveillance d'erreurs est alors désactivée.

### Création des tables et des données de démonstration

1. `python manage.py migrate`

    À lancer après avoir renseigné `.env` : Django y lit les identifiants de la
    base pour appliquer les migrations.

2. `python manage.py data_create_employees` puis `data_create_clients`, `data_create_contracts`, `data_create_events`

    L'ordre est imposé par les clés étrangères : les clients sont rattachés à un commercial, les contrats à un client, les événements à un contrat.

**Option 1:**
Démarrer le programme avec la commande : `python manage.py start` et connectez-vous avec l'un de ces e-mails :

  |   **Employee email**    |    Password     |  Role  |
  |:-----------------------:|:---------------:|:------:|
  |   megan.chang@mail.com  |  TestPassw0rd!  |   SA   |
  |  robert.green@mail.com  |  TestPassw0rd!  |   SU   |
  |     ana.smith@mail.com  |  TestPassw0rd!  |   MA   |

**Option 2:**

Générer des données fictives vous-même, en exécutant ces commandes:

1. `python manage.py data_create_employees` (Affiche un e-mail d'employé/utilisateur, avec le rôle : SA, sur la console pour se connecter, mot de passe : TestPassw0rd!)
2. `python manage.py data_create_clients`
3. `python manage.py data_create_contracts`
4. `python manage.py data_create_events`
Les commandes pour créer toutes ces données sont situées dans `data/management/commands/`.
5. démarrer le programme avec la commande: `python manage.py start` et connectez-vous avec par exemple l'e-mail qui est imprimé sur la console après avoir entré `python manage.py data_create_employees` la commande avec le mot de passe: `TestPassw0rd!`.

## Tests et qualité du code

Ces commandes demandent les dépendances de développement (`pipenv install --dev`
ou `pip install -r requirements-dev.txt`).

| Commande | Rôle |
|---|---|
| `python manage.py test` | la suite complète, 81 tests |
| `python -m flake8` | conformité PEP 8, configurée dans `setup.cfg` |
| `coverage run --source='.' manage.py test` puis `coverage report` | couverture |

La suite crée et détruit sa propre base : c'est pourquoi le rôle
`epicevents_app` reçoit `CREATEDB` à l'étape de configuration.

## Diagramme Entité-Relation (ERD)

réalisé avec [Visitez](https://dbdiagram.io)

![diagram](/IMG/EpicEvents_ERD.png)

## Skill

- Implémentation d'une base de données sécurisée avec Python et SQL

## Visualisation

Après vous être connecté avec votre email et votre mot de passe, vous serez redirigé vers la commande : `python manage.py start`, et vous choisirez à partir d'un menu ce que vous souhaitez faire.:
![start](/IMG/EpicEvents_start.PNG)

Chaque employé, quel que soit son rôle, peut lister tous les employés, tous les clients, tous les contrats et tous les événements. Cette liste apparaît en lecture seule.
![list](/IMG/EpicEvents_listEmployees.PNG)

Comme décrit, chaque employé peut lister tout, mais certains peuvent filtrer davantage. Après l'énumération du modèle, une saisie apparaît pour demander si cet employé souhaite filtrer. Si l'employé choisit 'oui' et a la permission de filtrer, l'employé peut filtrer le modèle.
![list_filter](/IMG/EpicEvents_listContracts.PNG)

Après avoir choisi de filtrer et obtenu l'autorisation, l'employé peut choisir un ou plusieurs attributs du modèle pour filtrer les événements.
![filter](/IMG/EpicEvents_filterEvents.PNG)

Cette image illustre la création d'un client.
![create](/IMG/EpicEvents_createClient.PNG)

Pour mettre à jour une instance de modèle, une petite table affiche tous les détails de l'instance du modèle. L'employé peut choisir, d'un à plusieurs, les champs qu'il souhaite mettre à jour.
Les données mises à jour seront affichées immédiatement après la mise à jour de l'instance du modèle.
![update](/IMG/EpicEvents_updateContract.PNG)

## Sécurité

Les secrets — identifiants de base de données, `SECRET_KEY` Django, clé de signature des jetons JWT, DSN Sentry — sont lus depuis un fichier `.env` non versionné. Le modèle `.env_example` documente les clés attendues ; le projet refuse de démarrer si `SECRET_KEY`, `TOKEN_SECRET_KEY`, `DB_NAME`, `DB_USER` ou `DB_PASSWORD` est absente. `DEBUG`, `DB_HOST`, `DB_PORT` et `SENTRY_DSN` ont une valeur par défaut.

Des versions antérieures de ce dépôt contenaient ces valeurs en dur. Elles ont toutes été remplacées. Celles qui subsistent dans l'historique git ne donnent accès à aucune ressource.

L'historique n'a volontairement pas été réécrit. Une réécriture ne supprime ni les commits orphelins que GitHub conserve, ni les clones et forks antérieurs; elle nettoie la trace sans révoquer quoi que ce soit. La mesure qui protège est le remplacement des secrets, qui a été effectué.

## Journalisation et supervision

Les erreurs et les événements métier sont remontés à [Sentry](https://sentry.io).

`cli/utils_sentry.py` expose `log_action`, qui attribue chaque événement à son
auteur : adresse e-mail du collaborateur connecté, rôle en étiquette, et données
propres à l'action en contexte.

Trois événements métier sont journalisés :

| Événement        | Déclencheur                              |
|------------------|------------------------------------------|
|`Employee created`| création d'un collaborateur              |
|`Employee updated`| modification d'un collaborateur          |
|`Contract signed` | passage d'un contrat de brouillon a signé|

La signature n'est émise que sur la **transition** : modifier un contrat déjà
signé ne produit aucun événement.

Les exceptions inattendues sont capturées dans `EpicEventsCommand.handle()`,
point de passage unique de toutes les commandes. L'utilisateur voit un message
neutre, la trace complète part vers Sentry, et lorsque `DEBUG` vaut `True` elle
s'affiche aussi dans le terminal.

Si `SENTRY_DSN` est vide, l'application fonctionne normalement sans rien émettre.
