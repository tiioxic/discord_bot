import discord
from discord.ext import commands
from config import DISCORD_TOKEN, COMMAND_PREFIX, GAMES_AVAILABLE
from music.player import MusicManager, extract_tracks_from_url
# from discord_slash import SlashCommand
from games.random_number import RandomNumberGame
from games.rock_paper_scissors import RockPaperScissorsGame

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
bot = commands.Bot(command_prefix=COMMAND_PREFIX, intents=intents)
# slash = SlashCommand(bot, sync_commands=True)

# Initialise les jeux disponibles
games = {
    "random": RandomNumberGame(),
    # "rps": RockPaperScissorsGame(ctx, opponent),
}

# Gestion musique
music_manager = MusicManager(bot)


# Charger automatiquement libopus si nécessaire (utile pour la voix)
OPUS_CANDIDATES = ("libopus.so.0", "libopus.so.1", "libopus")

def ensure_opus_loaded() -> bool:
    try:
        if discord.opus.is_loaded():
            return True
    except Exception:
        pass
    for name in OPUS_CANDIDATES:
        try:
            discord.opus.load_opus(name)
            print(f"Opus chargé: {name}")
            return True
        except Exception:
            continue
    print("[AVERTISSEMENT] libopus introuvable. Installez le paquet système 'libopus0'.")
    return False

# Affiche un message de confirmation quand le bot est prêt
@bot.event
async def on_ready():
    print(f"Le bot est connecté en tant que {bot.user.name}#{bot.user.discriminator}")
    print("Le bot est prêt et en cours d'exécution !")
    ensure_opus_loaded()

@bot.command(name="play")
async def play(ctx, game_name: str):
    if game_name in GAMES_AVAILABLE:
        game = games.get(game_name)
        if game:
            await game.play(ctx)
        else:
            await ctx.send("Jeu non trouvé ! Utilisez !play <nom_du_jeu>")
    else:
        await ctx.send(f"Jeu '{game_name}' non disponible. Jeux disponibles: {', '.join(GAMES_AVAILABLE)}")
# Pierre feuille cisseaux
@bot.command(name="rps")
async def rps(ctx,opponent: discord.Member):
    game = RockPaperScissorsGame(ctx, opponent)
    await game.play()


@bot.command(name="ping")
async def ping(ctx):
    await ctx.send("Pong!")

@bot.command(name="hello")
async def hello(ctx):
    await ctx.send(f"Hello {ctx.author.mention} !")


# Groupe de commandes musique: !music ...
@bot.group(name="music", invoke_without_command=True)
async def music(ctx):
    await ctx.send("Commandes: !music join | play <url> | pause | resume | next | prev | stop | queue")


@music.command(name="join")
async def music_join(ctx):
    player = music_manager.get_player(ctx.guild.id)
    await player.ensure_voice(ctx)
    await ctx.send(f"Connecté à {ctx.author.voice.channel.mention}")


@music.command(name="leave")
async def music_leave(ctx):
    player = music_manager.get_player(ctx.guild.id)
    if player.voice_client and player.voice_client.is_connected():
        await player.voice_client.disconnect()
        await ctx.send("Déconnecté.")
    else:
        await ctx.send("Non connecté à un salon vocal.")


@music.command(name="play")
async def music_play(ctx, *, url: str):
    player = music_manager.get_player(ctx.guild.id)
    await player.ensure_voice(ctx)
    tracks = await extract_tracks_from_url(url, requester_id=ctx.author.id)
    await player.enqueue(tracks, ctx)
    if len(tracks) > 1:
        await ctx.send(f"Ajouté {len(tracks)} pistes à la file d'attente.")


@music.command(name="pause")
async def music_pause(ctx):
    player = music_manager.get_player(ctx.guild.id)
    await player.pause()
    await ctx.message.add_reaction("⏸️")


@music.command(name="resume")
async def music_resume(ctx):
    player = music_manager.get_player(ctx.guild.id)
    await player.resume()
    await ctx.message.add_reaction("▶️")


@music.command(name="stop")
async def music_stop(ctx):
    player = music_manager.get_player(ctx.guild.id)
    await player.stop()
    await ctx.message.add_reaction("⏹️")


@music.command(name="next", aliases=["skip"])
async def music_next(ctx):
    player = music_manager.get_player(ctx.guild.id)
    await player.skip()
    await ctx.message.add_reaction("⏭️")


@music.command(name="prev", aliases=["previous"])
async def music_prev(ctx):
    player = music_manager.get_player(ctx.guild.id)
    await player.previous()
    await ctx.message.add_reaction("⏮️")


@music.command(name="queue")
async def music_queue(ctx):
    player = music_manager.get_player(ctx.guild.id)
    # Force an update of the controls message
    await player._update_controls(ctx)


bot.run(DISCORD_TOKEN)
