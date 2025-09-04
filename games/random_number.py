import random
from .base_game import BaseGame

class RandomNumberGame(BaseGame):
    def __init__(self):
        super().__init__(name="Nombre Aléatoire")

    async def play(self, ctx):
        number = random.randint(1, 10)
        await ctx.send(f"Le nombre aléatoire est : {number}")
