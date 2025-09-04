import asyncio
from dataclasses import dataclass
import random
from typing import List, Optional, Dict
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

import discord
from discord.ext import commands

try:
    import yt_dlp as youtube_dl
except Exception:  # pragma: no cover
    youtube_dl = None


YTDL_FLAT_OPTS = {
    "quiet": True,
    "skip_download": True,
    "extract_flat": True,
    "playliststart": 1,
    "playlistend": 200,  # increase a bit to be safer
}

YTDL_OPTS = {
    "quiet": True,
    "skip_download": True,
    "format": "bestaudio/best",
    "noplaylist": True,
}

FFMPEG_BEFORE_OPTS = "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"
FFMPEG_OPTS = "-vn"


@dataclass
class Track:
    title: str
    webpage_url: str
    duration: Optional[int] = None
    requester_id: Optional[int] = None


class GuildMusic:
    def __init__(self, bot: commands.Bot, guild_id: int):
        self.bot = bot
        self.guild_id = guild_id
        self.voice_client: Optional[discord.VoiceClient] = None
        self.queue: List[Track] = []
        self.history: List[Track] = []
        self.current: Optional[Track] = None
        self._lock = asyncio.Lock()
        self._control_message: Optional[discord.Message] = None
        self._control_view: Optional[discord.ui.View] = None
        self.shuffle: bool = False

    async def ensure_voice(self, ctx: commands.Context):
        if not ctx.author.voice or not ctx.author.voice.channel:
            raise commands.CommandError("Vous devez être connecté à un salon vocal.")
        channel = ctx.author.voice.channel
        if self.voice_client and self.voice_client.is_connected():
            if self.voice_client.channel != channel:
                await self.voice_client.move_to(channel)
        else:
            self.voice_client = await channel.connect()

    async def enqueue(self, tracks: List[Track], ctx: commands.Context):
        async with self._lock:
            self.queue.extend(tracks)
            if self.shuffle and len(self.queue) > 1:
                random.shuffle(self.queue)
            if not self.is_playing:
                await self._play_next(ctx)
            else:
                await self._update_controls(ctx)

    @property
    def is_playing(self) -> bool:
        return bool(self.voice_client and self.voice_client.is_connected() and self.voice_client.is_playing())

    @property
    def is_paused(self) -> bool:
        return bool(self.voice_client and self.voice_client.is_paused())

    async def pause(self):
        if self.voice_client and self.voice_client.is_playing():
            self.voice_client.pause()

    async def resume(self):
        if self.voice_client and self.voice_client.is_paused():
            self.voice_client.resume()

    async def stop(self):
        async with self._lock:
            if self.voice_client:
                self.queue.clear()
                self.current = None
                self.voice_client.stop()

    async def skip(self):
        if self.voice_client and (self.voice_client.is_playing() or self.voice_client.is_paused()):
            self.voice_client.stop()

    async def previous(self):
        # Requires at least one previous in history
        async with self._lock:
            if len(self.history) < 2:
                # Restart current from the beginning if no previous exists
                if self.current is not None:
                    self.queue.insert(0, self.current)
                    self.current = None
                    if self.voice_client:
                        self.voice_client.stop()
                return
            # current is last in history; previous is the one before
            current = self.history.pop()
            prev_track = self.history.pop()
            # Put prev at front, then current after it, so next goes back
            self.queue.insert(0, prev_track)
            if current:
                self.queue.insert(1, current)
            self.current = None
            if self.voice_client:
                self.voice_client.stop()

    async def _after_play(self, error: Optional[Exception], ctx: commands.Context):
        if error:
            # Log error to console; avoid raising in callback thread
            print(f"[Music][Guild {self.guild_id}] Playback error: {error}")
        try:
            async with self._lock:
                await self._play_next(ctx)
        except Exception as e:  # pragma: no cover
            print(f"[Music][Guild {self.guild_id}] after_play exception: {e}")

    async def _play_next(self, ctx: commands.Context):
        if not self.voice_client or not self.voice_client.is_connected():
            return
        if not self.queue:
            self.current = None
            await self._update_controls(ctx)
            return

        # Pop next track
        next_track = self.queue.pop(0)
        self.current = next_track
        self.history.append(next_track)

        # Resolve stream URL now
        source_url = await resolve_stream_url(next_track.webpage_url)
        if not source_url:
            await ctx.send(f"Impossible de lire: {next_track.title}")
            await self._play_next(ctx)
            return

        audio = discord.FFmpegPCMAudio(
            source_url,
            before_options=FFMPEG_BEFORE_OPTS,
            options=FFMPEG_OPTS,
        )

        def _after(err):
            self.bot.loop.call_soon_threadsafe(asyncio.create_task, self._after_play(err, ctx))

        self.voice_client.play(audio, after=_after)
        await self._update_controls(ctx)

    def _build_embed(self) -> discord.Embed:
        title = "🎵 Lecteur Musique"
        embed = discord.Embed(title=title, color=discord.Color.blurple())
        if self.current:
            embed.add_field(name="En cours", value=f"[{self.current.title}]({self.current.webpage_url})", inline=False)
        else:
            embed.add_field(name="En cours", value="Aucune piste", inline=False)

        if self.queue:
            preview = "\n".join(
                f"`{i+1}.` {t.title}" for i, t in enumerate(self.queue[:5])
            )
            embed.add_field(name="À venir", value=preview, inline=False)
        else:
            embed.add_field(name="À venir", value="(vide)", inline=False)

        state = "⏸️ En pause" if self.is_paused else ("▶️ En lecture" if self.is_playing else "🛑 Arrêté")
        shuffle_txt = " | 🔀 Aléatoire" if self.shuffle else ""
        embed.set_footer(text=f"{state}{shuffle_txt}")
        return embed

    async def _update_controls(self, ctx: commands.Context):
        # Build or update the message with controls
        embed = self._build_embed()
        view = MusicControlView(self, ctx.author.id)
        if self._control_message:
            try:
                await self._control_message.edit(embed=embed, view=view)
            except discord.HTTPException:
                try:
                    self._control_message = await ctx.send(embed=embed, view=view)
                except discord.HTTPException:
                    pass
        else:
            try:
                self._control_message = await ctx.send(embed=embed, view=view)
            except discord.HTTPException:
                pass
        self._control_view = view


class MusicControlView(discord.ui.View):
    def __init__(self, guild_music: GuildMusic, author_id: int):
        super().__init__(timeout=300)
        self.guild_music = guild_music
        self.author_id = author_id

    async def interaction_checks(self, interaction: discord.Interaction) -> bool:
        # Allow controls only to users in the same voice channel
        vc = self.guild_music.voice_client
        user = interaction.user
        if not vc or not vc.channel or not isinstance(user, discord.Member) or not user.voice or user.voice.channel != vc.channel:
            await interaction.response.send_message("Vous devez être dans le même salon vocal pour utiliser ces contrôles.", ephemeral=True)
            return False
        return True

    @discord.ui.button(emoji="⏮", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.interaction_checks(interaction):
            return
        await self.guild_music.previous()
        embed = self.guild_music._build_embed()
        await interaction.response.edit_message(embed=embed, view=MusicControlView(self.guild_music, interaction.user.id))

    @discord.ui.button(emoji="⏯", style=discord.ButtonStyle.primary)
    async def pause_resume(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.interaction_checks(interaction):
            return
        if self.guild_music.is_paused:
            await self.guild_music.resume()
        else:
            await self.guild_music.pause()
        embed = self.guild_music._build_embed()
        await interaction.response.edit_message(embed=embed, view=MusicControlView(self.guild_music, interaction.user.id))

    @discord.ui.button(emoji="⏭", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.interaction_checks(interaction):
            return
        await self.guild_music.skip()
        embed = self.guild_music._build_embed()
        await interaction.response.edit_message(embed=embed, view=MusicControlView(self.guild_music, interaction.user.id))

    @discord.ui.button(emoji="⏹", style=discord.ButtonStyle.danger)
    async def stop(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.interaction_checks(interaction):
            return
        await self.guild_music.stop()
        embed = self.guild_music._build_embed()
        await interaction.response.edit_message(embed=embed, view=MusicControlView(self.guild_music, interaction.user.id))

    @discord.ui.button(emoji="🔀", style=discord.ButtonStyle.secondary)
    async def shuffle(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.interaction_checks(interaction):
            return
        # Toggle shuffle mode and optionally reshuffle queue
        self.guild_music.shuffle = not self.guild_music.shuffle
        if self.guild_music.shuffle and len(self.guild_music.queue) > 1:
            random.shuffle(self.guild_music.queue)
        embed = self.guild_music._build_embed()
        await interaction.response.edit_message(embed=embed, view=MusicControlView(self.guild_music, interaction.user.id))


async def extract_tracks_from_url(url: str, requester_id: Optional[int] = None) -> List[Track]:
    if youtube_dl is None:
        raise RuntimeError("yt-dlp n'est pas installé. Ajoutez 'yt-dlp' dans requirements.txt.")
    # Normalize playlist URLs: if it's a watch URL with a 'list' param, convert to playlist endpoint
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    list_id = qs.get("list", [None])[0]
    video_id = qs.get("v", [None])[0]
    request_url = url
    if list_id:
        # Build canonical playlist URL to force yt-dlp to extract entries
        request_url = urlunparse((
            parsed.scheme or "https",
            parsed.netloc or "www.youtube.com",
            "/playlist",
            "",
            urlencode({"list": list_id}),
            "",
        ))

    ydl = youtube_dl.YoutubeDL({**YTDL_FLAT_OPTS, "noplaylist": False})
    loop = asyncio.get_running_loop()
    info = await loop.run_in_executor(None, lambda: ydl.extract_info(request_url, download=False))

    tracks: List[Track] = []
    entries = info.get("entries") if isinstance(info, dict) else None
    if entries:
        # Ensure we fully realize the iterable in case yt-dlp returns a generator
        realized = list(e for e in entries if e)
        for entry in realized:
            # Prefer explicit id -> stable watch URL
            vid = entry.get("id")
            entry_url = entry.get("webpage_url") or entry.get("url")

            webpage_url: Optional[str] = None
            if vid:
                webpage_url = f"https://www.youtube.com/watch?v={vid}"
            elif entry_url:
                # Normalize URL (handle relative URLs)
                if entry_url.startswith("http"):
                    webpage_url = entry_url
                else:
                    # e.g. "/watch?v=..."
                    webpage_url = f"https://www.youtube.com{entry_url}"

            if not webpage_url:
                continue

            title = entry.get("title") or "Titre inconnu"
            tracks.append(Track(title=title, webpage_url=webpage_url, duration=entry.get("duration"), requester_id=requester_id))
        # If a starting video id is specified, rotate playlist so it starts from that video
        if video_id:
            try:
                idx = next(i for i, t in enumerate(tracks) if ("v=" in t.webpage_url and video_id in t.webpage_url) or t.webpage_url.endswith(video_id))
                # rotate
                tracks = tracks[idx:] + tracks[:idx]
            except StopIteration:
                pass
    else:
        title = info.get("title") or "Titre inconnu"
        # Use id when possible to normalize
        vid = info.get("id")
        if vid:
            webpage_url = f"https://www.youtube.com/watch?v={vid}"
        else:
            webpage_url = info.get("webpage_url") or url
        tracks.append(Track(title=title, webpage_url=webpage_url, duration=info.get("duration"), requester_id=requester_id))
    return tracks


async def resolve_stream_url(webpage_url: str) -> Optional[str]:
    if youtube_dl is None:
        return None
    ydl = youtube_dl.YoutubeDL(YTDL_OPTS)
    loop = asyncio.get_running_loop()
    info = await loop.run_in_executor(None, lambda: ydl.extract_info(webpage_url, download=False))
    # For streaming, yt-dlp returns a direct URL
    return info.get("url")


class MusicManager:
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._players: Dict[int, GuildMusic] = {}

    def get_player(self, guild_id: int) -> GuildMusic:
        if guild_id not in self._players:
            self._players[guild_id] = GuildMusic(self.bot, guild_id)
        return self._players[guild_id]
