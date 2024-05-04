import random
import disnake
import logging
import asyncio
import functools

from disnake.ext import commands

import database.gitgud as gg
from api import cf_dat, dc_api
from cfobjs import rating2color
from cfobjs import User, Problem, Rank
from database import GITGUD_TAGS, gitlog

from lv0.common import EM, chunkify
from lv0.time_utils import pretty_time_format
from lv0.embeds_etc import embed_alert, embed_cheese
from lv0.embeds_etc import embed_success, embed_neutral
from lv0.error_handler import OrdinaryError, OrdinaryWarning

from lv1.guide import GITGUD_GUIDE
from lv1.wrapper import user_guard
from lv1.paginator import tableblock, paginate
from lv1.api_utils import has_submission, find_problems
from lv1.wrapper import interaction_check, callback_handler

logger = logging.getLogger(__name__)


def gitgud_register(fun):
    @functools.wraps(fun)
    async def f(self, inter: disnake.ApplicationCommandInteraction,
                *args, **kwargs):
        cf = await dc_api.info(inter.author.id)
        if not gg.has_user(inter.author.id):
            gg.new_user(inter.author.id, max(800, cf.rating))
        return await fun(self, inter, *args, **kwargs)
    return f


async def start_gitgud_timer(
        user: disnake.User, cfuser: User, prob: Problem, tag: str, timer: int):
    await asyncio.sleep(timer * 60)
    prob = {'name': prob.long_name, 'url': prob.url}

    # check if challenge status is still ongoing
    if gitlog.get_active_problem(user.id) != prob:
        return

    submission = await has_submission(cfuser.handle, prob['name'], "+ac")

    if submission:
        finish_time = submission.creationTime
        await user.create_dm()
        await user.send(
            content="Tick tick! Time's up!",
            embeds=await gitgud_ok(user.id, cfuser, prob, tag, finish_time)
        )
    else:
        await user.create_dm()
        await user.send(
            content="Tick tick! Time's up!",
            embeds=await gitgud_fail(user.id, cfuser, prob, tag)
        )


async def gitgud_ok(userid: int, cfuser: User, prob: Problem,
                    tag: str, finish_time: int) -> list[disnake.Embed]:
    old_stats = gg.fetch(userid)['statistics'][tag]
    delta = gg.end(userid, finish_time)
    new_stats = gg.fetch(userid)['statistics'][tag]

    embeds = []
    if rating2color(old_stats['elo']) != rating2color(new_stats['elo']):
        title = Rank.from_rating(new_stats['elo']).title
        desc = f"You have been ranked up to: **{title}**"
        embeds.append(embed_success(description=desc))

    embed = embed_success(title="Rating Change")
    embed.set_footer(text=prob['name'], icon_url=cfuser.avatar)
    embed.add_field("Query Tag", tag)
    embed.add_field("Win Streak", f"`{new_stats['streak']}` in a row")

    time_spent = gitlog.fetch_last_log(userid)['time_spent']
    embed.add_field("ΔRR", f"`+{delta}`")
    embed.add_field("New RR", f"`{new_stats['elo']} (+{new_stats['rr']})`")
    embed.add_field(
        "Time Spent",
        pretty_time_format(
            time_spent,
            significant=2))
    embed.description = f"RR left until rank-up: `{80 - new_stats['rr']}RR`\n"
    embed.description += "Well done! You have accomplished this challenge!"

    embeds.append(embed)
    return embeds


async def gitgud_fail(userid: int, cfuser: User,
                      prob: Problem, tag: str) -> list[disnake.Embed]:
    old_stats = gg.fetch(userid)['statistics'][tag]
    delta = gg.end(userid)
    new_stats = gg.fetch(userid)['statistics'][tag]

    embeds = []
    if rating2color(old_stats['elo']) != rating2color(new_stats['elo']):
        title = Rank.from_rating(new_stats['elo']).title
        desc = f"You have been deranked to: **{title}**"
        embeds.append(embed_neutral(description=desc))

    embed = embed_neutral(title="Rating Change")
    embed.set_footer(text=prob['name'], icon_url=cfuser.avatar)
    embed.add_field("Query Tag", tag)
    embed.add_field("ΔRR", f"`{delta}`")
    embed.add_field("New RR", f"`{new_stats['elo']} (+{new_stats['rr']})`")
    embed.description = f"RR left until rank-up: `{80 - new_stats['rr']}RR`"
    embed.description += "\nCome on! I know you will do better :pleading_face:"

    embeds.append(embed)
    return embeds


async def stats_table(user: disnake.User) -> str:
    stats = gg.fetch(user.id)['statistics']
    assert isinstance(stats, dict)

    stats = list(stats.items())
    stats.sort(key=lambda x: (-x[1]['elo'], -x[1]['rr']))
    wins = [x for x in gitlog.fetch_logs(user.id, "Ok")]

    matrix = []
    for tag, x in stats:
        if (tot_tries := x['tries']) == 0:
            continue

        rating = f"{x['elo']} (+{x['rr']})"
        streak = f"{x['streak']} win{'s' if x['streak'] > 1 else ''}"

        tot_wins = len([x for x in wins if x['tag'] == tag])
        win_percent = int(100 * tot_wins / tot_tries)

        tot = f"{tot_wins}/{tot_tries} ({win_percent}%)"
        matrix.extend([[tag, rating, streak, tot]])

    titles = ['Tag', 'Rating', 'Streak', 'Total Wins']
    if matrix:
        return tableblock(titles, matrix, '^^^^', '<<<<')
    else:
        return f"User `{user.name}` has not solved any challenge."


class Gitgud(commands.Cog, description="Challenge yourself to become better!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description="Start a coding challenge.")
    @gitgud_register
    @user_guard(group="gitgud",
                msg="You used this command twice in a row, didn't you? 🤨")
    async def gitgud(
        self, inter: disnake.ApplicationCommandInteraction,
        tag: commands.option_enum(GITGUD_TAGS) = None,  # type: ignore
        timer: commands.Range[int, 1, 120] = None
    ):
        """
        Parameters
        ----------
        tag: Genre/Tag of the challenge.
        timer: Time limit of the challenge (in minutes).
        """

        await inter.response.defer()

        userid = inter.author.id
        invoker = inter.author.mention
        cfuser = await dc_api.info(userid)

        # check if user has active challenge
        if prob := gitlog.get_active_problem(userid):
            desc = f"You have an active challenge [{
                prob['name']}]({prob['url']})."
            raise OrdinaryWarning(desc)

        # fetch user's gitgud information
        if not tag:
            tag = gg.next_tag(userid)
        stats = gg.fetch(userid)['statistics'][tag]
        rating = max(800, min(3500, stats['elo']))

        # problem suggestion
        problemset = await find_problems([cfuser.handle], f"r>={rating} +{tag.split()[0]}")
        if problemset:
            min_rating = min(prob.rating for prob in problemset)
            problemset = [p for p in problemset if p.rating == min_rating]
            problem = random.choice(problemset)
        else:
            desc = "No unsolved problems within the parameters for user {}."
            raise OrdinaryError(desc.format(cfuser.handle))

        # create embed
        embed = embed_cheese(title=problem.long_name, url=problem.url)
        contest, = await cf_dat.contest.info([problem.contestId])
        embed.description = contest.name
        embed.add_field("Rating", f"`{problem.rating}`")
        embed.add_field("Query Tag", tag)

        # buttons and callbacks
        cancel_button = disnake.ui.Button(
            label="Cancel Challenge",
            style=disnake.ButtonStyle.red
        )
        readme_button = disnake.ui.Button(
            label="Read Me!",
            style=disnake.ButtonStyle.gray
        )

        @interaction_check(inter.author.id)
        async def cancel_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()
            desc = f"**ℹ️{EM}|{EM}**Challenge has been cancelled."
            await inter.edit_original_response(
                view=None, content=None,
                embed=embed_neutral(description=desc)
            )
            cancel_button.disabled = True
        cancel_button.callback = cancel_callback

        @callback_handler
        async def readme_callback(button_inter: disnake.MessageInteraction):
            await button_inter.send(embed=GITGUD_GUIDE, ephemeral=True)
        readme_button.callback = readme_callback

        # send challenge
        view = disnake.ui.View(timeout=30)
        view.add_item(cancel_button).add_item(readme_button)
        await inter.send(f"{invoker}, here's your challenge!", embed=embed, view=view)

        # wait for user to cancel or timeout
        async def cancelled():
            while not cancel_button.disabled:
                await asyncio.sleep(1)

        await asyncio.wait([
            asyncio.create_task(view.wait()),
            asyncio.create_task(cancelled())
        ], return_when=asyncio.FIRST_COMPLETED)

        # user cancelled challenge
        if cancel_button.disabled:
            return

        # user accepted challenge
        cancel_button.disabled = True
        view.clear_items().add_item(cancel_button)
        await inter.edit_original_response(view=view)

        # assign active problem to user
        gg.set_active_problem(userid, problem, tag)

        # start timer
        if not timer:
            return
        asyncio.create_task(
            start_gitgud_timer(
                inter.author, cfuser,
                problem, tag, timer - 0.5
            )
        )

    @commands.slash_command(description="Complete the challenge.")
    @gitgud_register
    @user_guard(group="gitgud",
                msg="Wow! You solved this challenge under 30 seconds? 🤨")
    async def gotgud(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        # fetch active challenge
        userid = inter.author.id
        if not (prob := gitlog.get_active_problem(userid)):
            raise OrdinaryWarning("You don't have any active challenge.")

        tag = gg.fetch(userid)['curr_tag']
        cfuser = await dc_api.info(userid)

        if sub := await has_submission(cfuser.handle, prob['name'], "+ac"):
            finish_time = sub.creationTime
            embeds = await gitgud_ok(userid, cfuser, prob, tag, finish_time)
            await inter.send(embeds=embeds)
        else:
            desc = f"**ℹ️{EM}|{EM}**You have not solved this problem!"
            await inter.send(embed=embed_alert(description=desc))

    @commands.slash_command(description="Give up on the challenge.")
    @gitgud_register
    @user_guard(group="gitgud", msg="Excuse me, what are you doing? 🤨")
    async def nogud(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        # fetch active challenge
        userid = inter.author.id
        if not (prob := gitlog.get_active_problem(userid)):
            raise OrdinaryWarning("You don't have any active challenge")

        tag = gg.fetch(userid)['curr_tag']
        cfuser = await dc_api.info(userid)

        await inter.send(embeds=await gitgud_fail(userid, cfuser, prob, tag))

    @commands.slash_command(description="Show your gitgud history.")
    @gitgud_register
    async def gitlog(
            self, inter: disnake.ApplicationCommandInteraction, user: disnake.User = None):
        """
        Parameters
        ----------
        user: Show gitgud history of this user.
        """
        await inter.response.defer()

        # fetch user informations
        if not user:
            user = inter.author
        if not gg.has_user(user.id):
            raise OrdinaryWarning(f"{user.mention} is not a gitgudder!")

        invoker = user.mention
        if not (history := gitlog.fetch_logs(user.id)):
            raise OrdinaryWarning(f"{invoker} haven't taken any challenge.")

        # reformat informations
        for x in history:
            x['name'] = x['name'].split('.')[0]

        def time_spent(x: dict) -> str:
            return '' if not x['time_spent'] \
                else pretty_time_format(x['time_spent'], significant=1)

        fixed = []
        tag = {"data structures": "datastruct",
               "constructive algorithms": "constructive"}
        for i, x in enumerate(history):
            prob = f"{x["name"]}"
            tag_ = f"*{x["rating"]}, {tag.get(x["tag"], x["tag"])}"
            fixed.append([str(i + 1), prob, tag_, x["status"], time_spent(x)])

        # make pages
        chunks = chunkify(fixed, 15)
        titles = ["#", "Problem", "Tags", "Status", "Time"]
        pages: list[disnake.Embed] = [
            embed_cheese(description=tableblock(
                titles, chunk, '>^^^^', '><<^^'
            )) for chunk in chunks
        ]

        # show pages
        await inter.edit_original_response(f"Gitgud history of `{user.name}`")
        await paginate(inter.author.id, await inter.original_response(), pages)

    @commands.slash_command(description="Show your gitgud statistics.")
    @gitgud_register
    async def gitstats(
            self, inter: disnake.ApplicationCommandInteraction, user: disnake.User = None):
        """
        Parameters
        ----------
        user: Show gitgud statistics of this user.
        """

        await inter.response.defer()
        if not user:
            user = inter.author
        if not gg.has_user(user.id):
            raise OrdinaryWarning(f"{user.mention} is not a gitgudder!")

        await inter.send(embed=embed_cheese(
            description=await stats_table(user)
        ), content=f"Gitgud statistics of `{user.name}`")


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Gitgud(bot))
