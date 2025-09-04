# Mon Bot Discord

Ce bot Discord est conçu pour interagir avec les utilisateurs et inclut des fonctionnalités telles que le jeu de Pierre, Feuille, Ciseaux.

## Prérequis

Avant de lancer le bot, assurez-vous d'avoir installé les éléments suivants :

- [Python 3.8 ou supérieur](https://www.python.org/downloads/)
- [pip](https://pip.pypa.io/en/stable/installation/) (généralement inclus avec Python)
- Un compte Discord et un serveur où vous pouvez tester le bot.

## Installation

1. **Clonez le dépôt :**

   ```bash
   git clone https://github.com/votre-utilisateur/votre-repo.git
   cd votre-repo
   ```

2. **Installez les dépendances :**

   ```bash
   pip install -r requirements.txt
   ```

3. **Configurez le bot :**

   - Créez une application sur le [portail des développeurs Discord](https://discord.com/developers/applications).
   - Copiez le **token** de votre bot et ajoutez-le dans un fichier `config.py` :

     ```python
     DISCORD_TOKEN = 'votre_token_ici'
     COMMAND_PREFIX = '!'
     ```

## Lancer le bot

- Pour démarrer le bot, exécutez la commande suivante :

```bash
python bot.py
```