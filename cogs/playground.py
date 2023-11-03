import random
import logging
import disnake
import asyncio
from disnake.ext import commands

# local imports
from typing import List
from util import cf_api
from util.wrapper import *
from database.cache import *
from util.paginator import *
from util.cf_compos import *
from util.embeds_etc import *
from util.common_utils import *
from util.error_handler import *

logger = logging.getLogger(__name__)

async def find_problem(
    handle: str,
    rating: int,
    query_tags: List[str] = [],
    excluded_tags: List[str] = [],
    strict: bool = False
) -> List[Problem]:
    if rating % 100 != 0: return []

    # fetching problemset
    problemset = problemdat.get(rating=rating)
    submissions = await cf_api.user.status(handle=handle, silent=True)
    blacklist = list(set(sub.problem.name for sub in submissions if sub.verdict == 'OK'))

    unsolved_problems: List[Problem] = [
        problem for problem in problemset
        if problem.rating == rating
        and "*special" not in problem.tags
        and (
            not query_tags
            or problem.matching_tags(query_tags)
        )
        and not problem.matching_tags(excluded_tags)
        and problem.name not in blacklist
    ]

    if strict:
        unsolved_problems = [
            problem for problem in unsolved_problems
            if problem.all_tag_matched(query_tags)
        ]

    return unsolved_problems

class Playground(commands.Cog, description = "You want to play? Let's play!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description = "Suggest Codeforces problem")
    @handle_check()
    async def gimme(self, inter: disnake.ApplicationCommandInteraction,
                    rating: commands.Range[int, 800, 3500]=None,
                    tags: str=None):
        """
        Parameters
        ----------
        rating: Rating of the problem to be suggested
        tags: Problem's tags (separated by spaces)
        """

        await inter.response.defer()

        # process inputs
        cfuser = userdat.get(user_id=inter.author.id)
        handle = cfuser.handle

        if not rating: rating = cfuser.opt_rating
        if rating % 100 != 0:
            raise OrdinaryError('Problem rating should be a multiple of 100.')

        query_tags: List[str] = []
        if tags: query_tags = [tag.lower().strip() for tag in tags.split(' ')]

        excluded_tags = [tag[1:] for tag in query_tags if tag[0] == '~']
        query_tags = [tag for tag in query_tags if tag[0] != '~']

        query_tags = translate_tags(query_tags)
        excluded_tags = translate_tags(excluded_tags)

        unsolved_problems = await find_problem(handle, rating, query_tags, excluded_tags)
        if not unsolved_problems:
            await inter.send(embed = embed_neutral(description=
                f"No unsolved problems within the parameters for user {handle}."))
            return
        
        # unsolved problems exist -> responding
        current_index: int = 0
        total: int = len(unsolved_problems)
        random.shuffle(unsolved_problems)
        
        async def create_problem_embed() -> disnake.Embed:
            problem = unsolved_problems[current_index]

            contest_id = problem.contestId
            
            embed = embed_cheese(title=problem.long_name, url=problem.url)
            embed.description = contestdat.get(contest_id=contest_id)[0].name
            embed.add_field("Rating", f"`{rating}`")
            
            if query_tags:
                tags = ', '.join(problem.matching_tags(query_tags))
                embed.add_field("Matched tags", tags)
            if excluded_tags:
                tags = ', '.join(excluded_tags)
                embed.add_field("Excluded tags", tags)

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

    @commands.slash_command(description = "Stalk a user")
    async def stalk(self, inter: disnake.ApplicationCommandInteraction, handle: str = None, param: str = None):
        """
        Parameters
        ----------
        handle: handle of the user you want to stalk
        param: (hardest) (tags)
        """
        await inter.response.defer()

        if not param: param = ""
        param: List[str] = param.split()
        hardest = "hardest" in param
        if hardest: param.remove("hardest")

        if not handle:
            cfuser = userdat.get(user_id=inter.author.id)
            if cfuser: handle = cfuser.handle
            else: raise NoHandleSet(inter.author)

        param = translate_tags(param)
        submissions: List[Submission] = [
            sub for i, sub
            in enumerate(await cf_api.user.status(handle=handle, silent=True))
            if sub.verdict == 'OK' and sub.problem.all_tag_matched(param)
            and all(sub.problem.name != o.problem.name for o in submissions[:i])
        ]

        if not submissions:
            await inter.send(embed=embed_alert(description=f'User `{handle}` doesn\'t have any submission.'))
            return

        if hardest: submissions.sort(key=lambda sub: -sub.problem.rating if sub.problem.rating else 0)

        sub_chunk = chunkify(submissions[:100], 10)
        pages: List[disnake.Embed] = []
        for chunk in sub_chunk:
            embed = embed_cheese(description="")
            for sub in chunk:
                problem = sub.problem
                name = problem.name
                url = problem.url
                rating = problem.rating or '?'
                subtime = sub.creationTimeSeconds 
                embed.description += f'[{name}]({url}) [{rating}] ({days_ago(subtime)})\n'
            pages.append(embed)

        title = 'Hardest' if hardest else 'Recently'
        await inter.edit_original_message(
            content=f'{title} solved problems by `{handle}`'
        )
        await paginate(inter.author, await inter.original_message(), pages, self.bot)

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Playground(bot))