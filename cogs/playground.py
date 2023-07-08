import random
import time
import math
import util.cf_api as cf_api
import disnake
from util.errors import *
from util.embeds import *
from db import userdb
from db import cachedb
from disnake import embeds
from disnake.ext import commands
from util.components import Problem
from disnake import ApplicationCommandInteraction as CommandInteraction

async def get_contest_name(contest_id):
    contest = await cf_api.contest.standings(contest_id=contest_id, from_=1, count=1)
    return contest[0].name

class Playground(commands.Cog, description = "You want to play? Let's play!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description = "Suggest Codeforces problem")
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

        handle = userdb.fetch_handle(inter.author.id)
        cfuser = userdb.fetch_user(handle)

        if cfuser is None: raise NoHandleSet(inter.author)
        if not rating: rating = cfuser.effective_rating

        if rating % 100 != 0:
            raise OrdinaryError('Problem rating should be a multiple of 100.')

        await inter.response.defer()
        problemset = cachedb.get_all_problems(rating)
        submissions = await cf_api.user.status(handle=handle)

        unsolved_problems: list[Problem] = []
        # unsolved_problems will contain all problems that is
        # unsolved by the user and match with the specified tags

        unsolved_problems = [
            problem for problem in problemset
            if (tags is None or all(any(rtag in ptag for ptag in problem.tags) for rtag in rtagList)) and all(submission.verdict != 'OK' or submission.problem.name != problem.name for submission in submissions)
        ]

        if not unsolved_problems:
            await inter.send(embed = embed_neutral(f"No unsolved problems within the parameters for user {handle}."))
            return

        # Randomly select a problem from the list of unsolved problems
        selected_problem = random.choice(unsolved_problems)

        # Extract problem details
        problem_name = f"{selected_problem.index}. {selected_problem.name}"
        contest_id = selected_problem.contestId

        # Create an embed message
        embed = embeds.Embed(title=problem_name, url=selected_problem.url, color=disnake.Colour(0xff8c00))
        embed.description = await get_contest_name(contest_id)
        embed.add_field(name="Rating", value=str(rating), inline=True)
        if tags:
            ptagList = [
                tag for tag in selected_problem.tags
                if any(rtag in tag for rtag in rtagList)
            ]
            tags = ', '.join(ptagList)
            embed.add_field(name="Matched tags", value=tags, inline=True)

        # Send the problem recommendation as an embed message
        await inter.send(content=f"Recommended problem for `{handle}`", embed=embed)

    def days_ago(self, t):
        days = (time.time() - t)/(60*60*24)
        if days < 1:
            return 'today'
        if days < 2:
            return 'yesterday'
        return f'{math.floor(days)} days ago'

    @commands.slash_command(description = "Stalk a user")
    async def stalk(self, inter: CommandInteraction, handle: str = None): # type: ignore
        """
        Parameters
        ----------
        handle: handle of the user you want to stalk
        """
        await inter.response.defer()

        if handle is None:
            authorHandle = userdb.fetch_handle(inter.author.id)
            if authorHandle is None: raise NoHandleSet(inter.author)
            handle = authorHandle

        # Fetch the user's submissions from Codeforces API
        submissions = await cf_api.user.status(handle=handle)

        embed = embeds.Embed(color=disnake.Colour(0xff8c00))

        solved: list[str] = []
        embed.description = ""
        for submission in submissions:
            if len(solved) == 10: break
            if submission.verdict != 'OK': continue

            problem = submission.problem

            problem_name = problem.name
            problem_rating = problem.rating or '?'
            contest_id, index = problem.contestId, problem.index
            sub_time = submission.creationTimeSeconds

            if problem_name in solved: continue   
            solved.append(problem_name)         

            problem_url = f"https://codeforces.com/problemset/problem/{contest_id}/{index}"
            embed.description += f'[{problem_name}]({problem_url}) [{problem_rating}] ({self.days_ago(sub_time)})\n'

        await inter.send(content=f'Recently solved problems by `{handle}`', embed = embed)

def setup(bot):
    bot.add_cog(Playground(bot))