import disnake
from disnake.ext import commands

# local imports
from util.error_handler import *
from database.cache import userdat


class Duel(commands.Cog, description="Challenge your friend to a duel!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description="General duel command group")
    async def duel(self, inter):
        pass
    
    # @duel.sub_command(description="Challenge a server's member to a duel")
    # async def challenge(self, inter: disnake.ApplicationCommandInteraction, challengee: disnake.Member):
    #     await inter.response.defer()

    #     challenger = inter.author
    #     if challenger.id == challengee.id:
    #         await inter.send("You can't challenge yourself!", ephemeral=True)
    #         return
        
    #     challenger_handle = userdat.get(user_id=challenger.id).handle
    #     challengee_handle = userdat.get(user_id=challengee.id).handle
        
        

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Duel(bot))