import discord
import asyncio
from .base_game import BaseGame

class RockPaperScissorsGame(BaseGame):
    def __init__(self, ctx, opponent):
        super().__init__(name="Pierre Feuille Ciseaux")
        self.ctx = ctx
        self.opponent = opponent

    async def play(self):
        await self.ctx.send(f"{self.ctx.author.mention} a défié {self.opponent.mention} à un jeu de Pierre, Feuille, Ciseaux ! Acceptez-vous le défi ? (répondez par 'oui' ou 'non')")

        def check(m):
            return m.author == self.opponent and m.channel == self.ctx.channel and m.content.lower() in ['oui', 'non']

        try:
            response = await self.ctx.bot.wait_for('message', check=check, timeout=30)
            if response.content.lower() == 'oui':
                await self.ctx.send(f"{self.opponent.mention} a accepté le défi ! Choisissez votre option :\n✊ Pierre\n📄 Feuille\n✌️ Ciseaux")
                
                # Ajouter des réactions
                message = await self.ctx.send("Réagissez avec votre choix :")
                await message.add_reaction("✊")  # Pierre
                await message.add_reaction("📄")  # Feuille
                await message.add_reaction("✌️")  # Ciseaux

                def reaction_check(reaction, user):
                    return user in [self.ctx.author, self.opponent] and reaction.message.id == message.id and str(reaction.emoji) in ["✊", "📄", "✌️"]

                # Attendre les réactions des deux joueurs
                reactions = await self.ctx.bot.wait_for('reaction_add', check=reaction_check, timeout=30)
                player1_choice = str(reactions[0])  # Choix du premier joueur
                player1 = reactions[1]  # Utilisateur qui a réagi

                reactions = await self.ctx.bot.wait_for('reaction_add', check=reaction_check, timeout=30)
                player2_choice = str(reactions[0])  # Choix du deuxième joueur
                player2 = reactions[1]  # Utilisateur qui a réagi

                # Déterminer le gagnant
                if player1_choice == player2_choice:
                    await self.ctx.send("Égalité !")
                elif (player1_choice == "✊" and player2_choice == "✌️") or \
                     (player1_choice == "📄" and player2_choice == "✊") or \
                     (player1_choice == "✌️" and player2_choice == "📄"):
                    await self.ctx.send(f"{self.ctx.author.mention} a gagné !")
                else:
                    await self.ctx.send(f"{self.opponent.mention} a gagné !")

            else:
                await self.ctx.send(f"{self.opponent.mention} a refusé le défi.")

        except asyncio.TimeoutError:
            await self.ctx.send("Temps écoulé ! Veuillez répondre plus rapidement la prochaine fois.")