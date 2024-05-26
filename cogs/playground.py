import random
import logging
import disnake

from PIL import ImageFont
from disnake.ext import commands

import constants

from cfobjs import Party, Submission
from api import cf_api, cf_dat, dc_api

from lv0.time_utils import days_ago
from lv0.common import enhanced_choices
from lv0.embeds_etc import embed_success
from lv0.error_handler import OrdinaryWarning
from lv0.common import chunkify, SlashInteraction
from lv0.embeds_etc import embed_cheese, embed_random

from lv1.paginator import paginate
from lv1.subfilter import SubFilter
from lv1.api_utils import find_problems
from lv1.wrapper import interaction_check


logger = logging.getLogger(__name__)


class Playground(commands.Cog,
                 description="Miscellaneous entertaining commands"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.font = ImageFont.truetype(constants.CJK_REGULAR, size=150)

    @commands.slash_command(description="Suggest Codeforces problem")
    @commands.bot_has_permissions(embed_links=True)
    async def gimme(self, inter: SlashInteraction, args: str = "",
                    rating: commands.Range[int, 800, 3500] = None):
        """
        Parameters
        ----------
        rating: Rating of the problem to be suggested
        args: (+tags) (~notags)
        """

        await inter.response.defer()

        # process inputs
        cfuser = await dc_api.info(inter.author.id)
        handle = cfuser.handle

        if not rating:
            rating = cfuser.opt_rating
        if rating % 100 != 0:
            raise OrdinaryWarning(
                'Problem rating should be a multiple of 100.')

        args += f" r>={rating} r<={rating}"
        filt = SubFilter(args)

        unsolved_problems = await find_problems([handle], args)
        if not unsolved_problems:
            raise OrdinaryWarning(
                "No unsolved problems within "
                f"the parameters for user {handle}."
            )

        # unsolved problems exist -> responding
        total: int = len(unsolved_problems)
        random.shuffle(unsolved_problems)

        async def create_problem_embed() -> disnake.Embed:
            problem = unsolved_problems[-1]

            embed = embed_cheese(title=problem.long_name, url=problem.url)
            contest, = await cf_dat.contest.info([problem.contestId])
            embed.description = contest.name
            embed.add_field("Rating", f"`{rating}`")

            if filt.tags:
                tags = ', '.join(set(problem.tags) & set(filt.tags))
                embed.add_field("Matched tags", tags)
            if "*special" in filt.notags:
                filt.notags.remove("*special")
            if filt.notags:
                tags = ', '.join(filt.notags)
                embed.add_field("Excluded tags", tags)

            return embed

        await inter.send(
            f"Recommended problem for `{handle}`",
            embed = await create_problem_embed()
        )
        if total == 1:
            return

        # if total number of problems is more than 1,
        # send the embed with a "Next Problem" button

        next_problem = disnake.ui.Button(
            label=f"Next Problem (1/{total})",
            style=disnake.ButtonStyle.green,
            emoji="➡️"
        )
        view = disnake.ui.View(timeout=10*60)

        current_index = 1
        @interaction_check(inter.author.id)
        async def button_pressed_callback(
                button_inter: disnake.MessageInteraction):
            nonlocal current_index
            await button_inter.response.defer()

            current_index += 1
            unsolved_problems.pop()

            next_problem.label = f"Next Problem ({current_index}/{total})"
            if current_index == total:
                next_problem.disabled = True
                view.clear_items().add_item(next_problem)
            
            await inter.edit_original_response(
                view=view,
                embed=await create_problem_embed()
            )

        async def on_timeout():
            next_problem.disabled = True
            view.clear_items().add_item(next_problem)
            try:
                await inter.edit_original_response(view=view)
            except disnake.errors.HTTPException:
                pass

        next_problem.callback = button_pressed_callback
        view.on_timeout = on_timeout
        await inter.edit_original_response(
            view = view.add_item(next_problem)
        )

    @commands.slash_command(
            description="Upsolve problems you failed to solve in contests")
    @commands.cooldown(1, 60, commands.BucketType.user)
    async def upsolve(self, inter: SlashInteraction):
        await inter.response.defer()

        handle = await dc_api.handle(inter.author.id)
        submissions = await cf_api.user.status(handle)

        problems = set()
        blacklist = set()

        for sub in submissions:
            if sub.verdict == Submission.Verdict.OK:
                blacklist.add(sub.problem)
            elif sub.party.type == Party.Type.CONTESTANT:
                problems.add(sub.problem)

        problems.difference_update(blacklist)
        problems = list(problems)
        random.shuffle(problems)

        if not (problems := list(enumerate(problems, 1))):
            desc = "Spectacular! Currently you have no problem to upsolve!"
            return await inter.send(embed=embed_success(description=desc))

        embeds = []
        size = len(problems)
        for chunk in chunkify(list(problems), 10):
            embed = embed_random(description="")
            for i, problem in chunk:
                embed.description += (
                    f"{i}. [{problem.name}]"
                    f"({problem.url}) ({problem.rating})\n"
                )
            embed.set_footer(text=f"You have {size} problems to upsolve.")
            embeds.append(embed)

        await paginate(inter.author.id, await inter.original_response(), embeds)

    @commands.slash_command(description="Stalk a user")
    async def stalk(self, inter: SlashInteraction,
                    handle: str = None, args: str = "",
                    period: str = "d>=2009 d<=3000"):
        """
        Parameters
        ----------
        handle: handle of the user you want to stalk
        args: (+hardest) (+tags) (r>=rating) (r<=rating)
        period: (d>=[[dd]mm]yyyy) (d<=[[dd]mm]yyyy))
        """

        await inter.response.defer()
        handle = handle or await dc_api.handle(inter.author.id)

        hardest = '+hardest' in args
        submissions = await cf_api.user.status(handle, args=f"{args} {period} +ac +unique")

        if not submissions:
            desc = f"User `{handle}` doesn't have any submission."
            raise OrdinaryWarning(desc)

        if hardest:
            submissions.sort(
                reverse=True,
                key=lambda s: s.problem.rating or 0
            )

        sub_chunk = chunkify(submissions[:100], 10)
        pages: list[disnake.Embed] = []
        for chunk in sub_chunk:
            embed = embed_cheese(description="")
            for sub in chunk:
                problem = sub.problem
                name = problem.name
                url = problem.url
                rating = problem.rating or '?'
                subtime = sub.creationTime
                embed.description += f'[{name}]({url}) [{rating}] ({
                    days_ago(subtime)})\n'
            pages.append(embed)

        title = 'Hardest' if hardest else 'Recently'
        await inter.edit_original_response(
            content=f'{title} solved problems by `{handle}`'
        )
        await paginate(inter.author.id, await inter.original_response(), pages)

    @commands.slash_command(description="Create mashup contest.")
    @commands.bot_has_permissions(embed_links=True)
    async def mashup(self, inter: SlashInteraction,
                     handles: str = None, tags: str = "",
                     count: commands.Range[int, 1, 15] = 5,
                     avg_rating: commands.Range[int, 800, 3500] = None):
        """
        Parameters
        ----------
        handles: List of handles separated by spaces
        tags: List of included tags separated by commas
        count: Number of problems in a mashup
        avg_rating: Average rating of the mashup
        """

        await inter.response.defer()

        if handles:
            handles = handles.split()
        else:
            handles = [await dc_api.handle(inter.author.id)]

        cfusers = await cf_dat.user.info(handles)
        handles = [cfuser.handle for cfuser in cfusers]

        if avg_rating is None:
            sum_rating = sum(cfuser.rating for cfuser in cfusers)
            avg_rating = sum_rating // len(cfusers)
            avg_rating = int(100 * round(avg_rating / 100))

        args  = f" r<={max(1000, avg_rating + count * 50)}"
        args += f" r>={min(3100, avg_rating - count * 50)}"
        problems = await find_problems(handles, args)
        problems.sort(key=lambda p: p.rating)

        if (takes := min(count, len(problems))) == 0:
            raise OrdinaryWarning(
                "No unsolved problems within the "
                "parameters for the provided handles."
            )

        desc = ""
        problems = enhanced_choices(problems, takes)
        for i, p in enumerate(problems):
            desc += f"{i + 1}. [{p.long_name}]({p.url}) ({p.rating})\n"

        filt = SubFilter(args)
        embed = embed_random(description=desc)
        if filt.tags:
            tags = ', '.join(filt.tags)
            embed.add_field("Matched tags", tags)
        if "*special" in filt.notags:
            filt.notags.remove("*special")
        if filt.notags:
            tags = ', '.join(filt.notags)
            embed.add_field("Excluded tags", tags)

        title = f"Mashup contest for {', '.join(handles)}."
        await inter.send(title, embed=embed)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Playground(bot))
