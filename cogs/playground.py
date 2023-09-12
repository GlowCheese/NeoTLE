import asyncio
import time
import math
import random
import logging
import disnake
from util.errors import *
from util.embeds import *
from disnake import embeds
import util.cf_api as cf_api
from disnake.ext import commands
from util.wrapper import handle_check
from util.components import User, Problem
from util.paginator import chunkify, paginate
from util.cache import contestdat, problemdat, userdat
from disnake import ApplicationCommandInteraction as CommandInteraction

logger = logging.getLogger(__name__)

class Playground(commands.Cog, description = "You want to play? Let's play!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description = "Suggest Codeforces problem")
    @handle_check()
    async def gimme(self, inter: CommandInteraction,
                    rating: commands.Range[int, 800, 3500]=None,
                    tags: str=None):
        """
        Parameters
        ----------
        rating: Rating of the problem to be suggested
        tags: Tags for the problem (separated by commas)
        """

        await inter.response.defer()

        # process inputs
        cfuser = userdat.get(user_id=inter.author.id)
        assert cfuser
        cfuser = cfuser[0]
        handle = cfuser.handle

        if not rating: rating = cfuser.effective_rating
        if rating % 100 != 0:
            raise OrdinaryError('Problem rating should be a multiple of 100.')

        query_tags: list[str] = []
        if tags:
            query_tags = [tag.lower().strip() for tag in tags.split(',')]

        excluded_tags = [tag[1:] for tag in query_tags if tag[0] == '~']
        query_tags = [tag for tag in query_tags if tag[0] != '~']

        # fetching problemset
        problemset = problemdat.get(rating=rating)
        submissions = await cf_api.user.status(handle=handle)
        blacklist = list(set(sub.problem.name for sub in submissions if sub.verdict == 'OK'))

        unsolved_problems: list[Problem] = [
            problem for problem in problemset
            if problem.rating == rating
            and problem.tag_matches(query_tags) is not None
            and problem.tag_matches_or(excluded_tags) is None
            and problem.name not in blacklist
        ]

        if not unsolved_problems:
            await inter.send(embed = embed_neutral(
                f"No unsolved problems within the parameters for user {handle}."))
            return
        
        # unsolved problems exist -> responding
        current_index: int = 0
        total: int = len(unsolved_problems)
        random.shuffle(unsolved_problems)
        
        async def create_problem_embed() -> disnake.Embed:
            problem = unsolved_problems[current_index]

            problem_name = f"{problem.index}. {problem.name}"
            contest_id = problem.contestId
            
            embed = disnake.Embed(title=problem_name, url=problem.url, color=disnake.Colour(0xff8c00))
            embed.description = contestdat.get(contest_id=contest_id)[0].name
            embed.add_field(name="Rating", value=str(rating))
            
            tag_matched = problem.tag_matches_or(query_tags=query_tags)
            if tag_matched:
                tags = ', '.join(tag_matched)
                embed.add_field(name="Matched tags", value=tags)
            if excluded_tags:
                tags = ', '.join(excluded_tags)
                embed.add_field(name="Excluded tags", value=tags)

            return embed
        
        if total == 1:
            await inter.send(
                content=f"Recommended problem for `{handle}`",
                embed = await create_problem_embed()
            )
        
        # if total number of problems is more than 1,
        # send the embed with a "Next Problem" button
        
        next_problem = disnake.ui.Button(
            label=f"Next Problem (1/{total})",
            style=disnake.ButtonStyle.green,
            emoji="➡️"
        )
        view = disnake.ui.View(timeout=None)

        async def button_pressed_callback(button_inter: disnake.MessageInteraction):
            nonlocal current_index
            await button_inter.response.defer()

            if button_inter.author.id != inter.author.id:
                content = "You don\'t have permission to press this button!"
                await button_inter.send(content=content, ephemeral=True, delete_after=5)
            else:
                current_index += 1
                next_problem.label = f"Next Problem ({current_index + 1}/{total})"
                if current_index + 1 == total: next_problem.disabled = True
                view.clear_items().add_item(next_problem)

                await inter.edit_original_message(
                    content=f"Recommended problem for `{handle}`",
                    embed=await create_problem_embed(), view=view
                )

        next_problem.callback = button_pressed_callback
        view.add_item(next_problem)

        # send embed
        await inter.send(
            content=f"Recommended problem for `{handle}`",
            embed=await create_problem_embed(), view=view
        )

        await asyncio.sleep(850)
        next_problem.disabled = True
        view.clear_items().add_item(next_problem)
        await inter.edit_original_message(view=view)

    def days_ago(self, t):
        days = (time.time() - t)/(60*60*24)
        if days < 1:
            return 'today'
        if days < 2:
            return 'yesterday'
        return f'{math.floor(days)} days ago'

    @commands.slash_command(description = "Stalk a user")
    async def stalk(self, inter: CommandInteraction, handle: str = None, param: str = None): # type: ignore
        """
        Parameters
        ----------
        handle: handle of the user you want to stalk
        param: (hardest)
        """
        await inter.response.defer()

        if not param: param = ""
        param: list[str] = param.split()

        invoker = inter.author.mention
        if not handle:
            cfuser = userdat.get(user_id=inter.author.id)
            if cfuser: handle = cfuser[0].handle
            else: raise NoHandleSet(inter.author)

        else:
            cfuser = await cf_api.user.info(handles=[handle])
            if cfuser: handle = cfuser[0].handle
            else: raise HandleNotFoundError(handle=handle)

        submissions = await cf_api.user.status(handle=handle)
        submissions = [sub for i, sub in enumerate(submissions) if sub.verdict == 'OK'
                       and all(sub.problem.name != anoth.problem.name
                               for anoth in submissions[:i] if anoth.verdict == 'OK')]
        if not submissions:
            await inter.send(embed=embed_alert(f'User `{handle}` doesn\'t have any submission.'))
            return

        if 'hardest' in param:
            submissions.sort(key=lambda sub: -sub.problem.rating if sub.problem.rating else 0)

        sub_chunk = chunkify(submissions[:100], 10)
        pages: list[str, list[disnake.Embed]] = []
        content = ('Hardest' if 'hardest' in param else 'Recently') + f' solved problems by `{handle}`'
        for chunk in sub_chunk:
            embed = disnake.Embed(description="", colour=0xff8c00)
            for sub in chunk:
                problem = sub.problem
                name = problem.name
                url = problem.url
                rating = problem.rating or '?'
                subtime = sub.creationTimeSeconds 
                embed.description += f'[{name}]({url}) [{rating}] ({self.days_ago(subtime)})\n'
            pages.append([content, embed])

        await paginate(inter.author, await inter.original_message(), pages, self.bot, wait_time=180)

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Playground(bot))