import os
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

# Clé de token Discord (récupérée du fichier .env)
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")

# Préfixe de commande (modifiable ici facilement)
COMMAND_PREFIX = "!"
# Autres configurations globales
GAMES_AVAILABLE = ["random", "rps"]
