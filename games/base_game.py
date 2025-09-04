class BaseGame:
    def __init__(self, name):
        self.name = name

    async def play(self, ctx):
        raise NotImplementedError("Chaque jeu doit implémenter la méthode 'play'")
