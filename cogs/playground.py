import random
import time
import math
import util.cf_api as cf_api
import disnake
from util.errors import *
from util.embeds import *
from util.cachedat import contestdat, problemdat, userdat
from disnake import embeds
from disnake.ext import commands
from util.components import Problem
from util.wrapper import handle_check
from disnake import ApplicationCommandInteraction as CommandInteraction

class Playground(commands.Cog, description = "You want to play? Let's play!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description = "Suggest Codeforces problem")
    @handle_check()
    async def gimme(self, inter: CommandInteraction,
                    rating: commands.Range[int, 800, 3500]=None, # type: ignore
                    tags: str=None): #type: ignore 
        """
        Parameters
        ----------
        rating: Rating of the problem to be suggested
        tags: Tags for the problem (separated by commas)
        """
        
        rtagList = []
        if tags:
            rtagList = tags.split(',')
            rtagList = [tag.lower().strip() for tag in rtagList]

        cfuser = userdat.get(user_id=inter.author.id)[0]
        handle = cfuser.handle

        if not rating: rating = cfuser.effective_rating

        if rating % 100 != 0:
            raise OrdinaryError('Problem rating should be a multiple of 100.')

        await inter.response.defer()
        problemset = problemdat.get(rating=rating)
        submissions = await cf_api.user.status(handle=handle)
        blacklist = list(set(sub.problem.name for sub in submissions if sub.verdict == 'OK'))

        unsolved_problems: list[Problem] = []
        # unsolved_problems will contain all problems that is
        # unsolved by the user and match with the specified tags

        unsolved_problems = [
            problem for problem in problemset if all(name != problem.name for name in blacklist)
            and (tags is None or all(any(rtag in ptag for ptag in problem.tags) for rtag in rtagList))
        ]

        if not unsolved_problems:
            await inter.send(embed = embed_neutral(f"No unsolved problems within the parameters for user {handle}."))
            return
        
        selected_problem = random.choice(unsolved_problems)

        problem_name = f"{selected_problem.index}. {selected_problem.name}"
        contest_id = selected_problem.contestId
        
        embed = embeds.Embed(title=problem_name, url=selected_problem.url, color=disnake.Colour(0xff8c00))
        embed.description = contestdat.get(contest_id=contest_id)[0].name
        embed.add_field(name="Rating", value=str(rating), inline=True)
        if tags:
            ptagList = [
                tag for tag in selected_problem.tags
                if any(rtag in tag for rtag in rtagList)
            ]
            tags = ', '.join(ptagList)
            embed.add_field(name="Matched tags", value=tags, inline=True)

        await inter.send(content=f"Recommended problem for `{handle}`", embed=embed)

    def days_ago(self, t):
        days = (time.time() - t)/(60*60*24)
        if days < 1:
            return 'today'
        if days < 2:
            return 'yesterday'
        return f'{math.floor(days)} days ago'

    @commands.slash_command(description = "Stalk a user")
    @handle_check()
    async def stalk(self, inter: CommandInteraction, handle: str = None, param: str = None): # type: ignore
        """
        Parameters
        ----------
        handle: handle of the user you want to stalk
        """
        await inter.response.defer()

        if not param: param = ""
        param: list[str] = param.split()

        if handle is None:
            cfuser = userdat.get(user_id=inter.author.id)
            handle = cfuser[0].handle

        submissions = await cf_api.user.status(handle=handle)
        submissions = [sub for i, sub in enumerate(submissions) if sub.verdict == 'OK'
                       and all(sub.problem.name != anoth.problem.name
                               for anoth in submissions[:i] if anoth.verdict == 'OK')]

        if 'hardest' in param:
            submissions.sort(key=lambda sub: -sub.problem.rating if sub.problem.rating else 0)

        embed = embeds.Embed(color=disnake.Colour(0xff8c00))
        embed.description = ""
        
        for sub in submissions[:10]:
            problem = sub.problem
            name = problem.name
            url = problem.url
            rating = problem.rating or '?'
            subtime = sub.creationTimeSeconds        
            
            embed.description += f'[{name}]({url}) [{rating}] ({self.days_ago(subtime)})\n'

        await inter.send(content=('Hardest' if 'hardest' in param else 'Recently')
                         + f' solved problems by `{handle}`', embed = embed)

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Playground(bot))