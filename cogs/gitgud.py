import asyncio
import logging
import random
import disnake
from disnake.ext import commands

# local imports
from typing import List
from util import cf_api
from util.wrapper import *
from util.cf_compos import *
from database.cache import *
from util.paginator import *
from util.embeds_etc import *
import database.firebase as db
from util.common_utils import *
from cogs.playground import find_problem
from database.firebase import gitgud, gitlog

logger = logging.getLogger(__name__)




async def start_gitgud_timer(user: disnake.User, handle: str, prob: Problem, tag: str, timer: int):
    await asyncio.sleep(timer*60)
    prob = {'name': prob.long_name, 'url': prob.url}

    # check if challenge status is still ongoing
    if gitlog.get_active_problem(user.id) != prob: return

    submissions = await cf_api.user.status(handle=handle, count=100, silent=True)
    submissions = [
        sub for sub in submissions
        if sub.verdict == "OK"
        and sub.problem.long_name == prob['name']
    ]
    
    if submissions:
        finish_time = min(sub.creationTimeSeconds for sub in submissions)
        await user.create_dm()
        await user.send(
            content="Tick tick! Time's up!",
            embeds=await gitgud_ok(user.id, prob, tag, finish_time)
        )
    else:
        await user.create_dm()
        await user.send(
            content="Tick tick! Time's up!",
            embeds=await gitgud_fail(user.id, prob, tag)
        )


async def gitgud_ok(user_id: int, prob: Problem, tag: str, finish_time: int) -> List[disnake.Embed]:
    tag: str = gitgud.get_info(user_id)['curr_tag']
    old_stats = gitgud.get_info(user_id)['statistics'][tag]
    delta = gitgud.end(user_id, True, finish_time)
    new_stats = gitgud.get_info(user_id)['statistics'][tag]

    embeds = []
    cfuser = userdat.get(user_id=user_id)

    if rating2rank(old_stats['elo']) != rating2rank(new_stats['elo']):
        desc = f"You have been ranked up to: **{rating2rank(new_stats['elo']).title}**"
        embeds.append(embed_success(description=desc))

    embed = embed_success(title="Rating Changes")
    embed.set_footer(text=prob['name'], icon_url=cfuser.titlePhoto)
    embed.add_field("Query Tag", tag)
    embed.add_field("Win Streak", f"`{new_stats['streak']}` in a row")

    time_spent = gitlog.get_last_log(user_id)['time_spent']
    embed.add_field("ΔRR", f"`+{delta}`")
    embed.add_field("New RR", f"`{new_stats['elo']} (+{new_stats['rr']})`")
    embed.add_field("Time Spent", pretty_time_format(time_spent))
    embed.description = f"RR left until rank-up: `{80-new_stats['rr']}RR`\n"
    embed.description += "Well done! You have accomplished this challenge!"

    embeds.append(embed)
    if delta >= 80:
        desc = "💡  Double rank-up has been applied as\n"\
               "a reward to your outstanding performance!"
        embeds.append(embed_success(description=desc))

    return embeds


async def gitgud_fail(user_id: int, prob: Problem, tag: str) -> List[disnake.Embed]:
    tag: str = gitgud.get_info(user_id)['curr_tag']
    old_stats = gitgud.get_info(user_id)['statistics'][tag]
    delta = gitgud.end(user_id, False)
    new_stats = gitgud.get_info(user_id)['statistics'][tag]

    embeds = []
    cfuser = userdat.get(user_id=user_id)

    if rating2rank(old_stats['elo']) != rating2rank(new_stats['elo']):
        desc = f"You have been deranked to: **{rating2rank(new_stats['elo']).title}**"
        embeds.append(embed_neutral(description=desc))

    embed = embed_neutral(title="Rating Changes")
    embed.set_footer(text=prob['name'], icon_url=cfuser.titlePhoto)
    embed.add_field("Query Tag", tag)
    embed.add_field("ΔRR", f"`{delta}`")
    embed.add_field("New RR", f"`{new_stats['elo']} (+{new_stats['rr']})`")
    embed.description = f"RR left until rank-up: `{80-new_stats['rr']}RR`"
    embed.description += "\nCome on! I know you will do better :pensive:"

    embeds.append(embed)

    return embeds


class Gitgud(commands.Cog, description = "Challenge yourself to become better!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    async def stats_table(self, member: disnake.Member) -> str:
        stats = gitgud.get_info(member.id)['statistics']
        assert isinstance(stats, dict)

        stats = list(stats.items())
        # list of tuple (tag, tag_stats)

        stats.sort(key=lambda x: (-x[1]['elo'], -x[1]['rr']))
        # sort stats in decreasing order of elo and rr

        wins = [x for x in gitlog.get_log(member.id) if x['status'] == "Ok"]
        # list of all log entries with status "Ok"

        titles = ['Tag', 'Rating', 'Streak', 'Total Wins']
        matrix = []

        for tag, x in stats:
            if (tot_tries := x['tries']) == 0: continue

            rating = f"{x['elo']} (+{x['rr']})"
            streak = f"{x['streak']} win{'s' if x['streak'] > 1 else ''}"

            tot_wins = len([x for x in wins if x['tag'] == tag])
            win_percent = int(100*tot_wins/tot_tries)

            tot = f"{tot_wins}/{tot_tries} ({win_percent}%)"
            matrix += [[tag, rating, streak, tot]]

        if matrix: return f"```{maketable(titles, matrix, '<<<<<<')}```"
        else: return f"User `{member.name}` has not solved any challenge."


    @commands.slash_command(description="Increase challenges' difficulty")
    @gitgud_register()
    async def gitinc(self, inter: disnake.ApplicationCommandInteraction,
                    tag: commands.option_enum(db.GITGUD_TAGS) = None):
        """
        Parameters
        ----------
        tag: Genre/Tag of the challenge.
        """
        await inter.response.defer()

        stats = gitgud.get_info(inter.author.id)['statistics']

        for x in db.GITGUD_TAGS:
            if tag and tag != x: continue
            if stats[x]['elo'] < 3500:
                stats[x]['elo'] += 100
            else:
                stats[x]['rr'] = 79

        gitgud.update_stats(inter.author.id, stats)
        await inter.send(embeds=[
            embed_success(description="Difficulty has been increased."),
            embed_cheese(description=await self.stats_table(inter.author)
        )])


    @commands.slash_command(description="Decrease challenges' difficulty")
    @gitgud_register()
    async def gitdec(self, inter: disnake.ApplicationCommandInteraction,
                    tag: commands.option_enum(db.GITGUD_TAGS) = None):
        """
        Parameters
        ----------
        tag: Genre/Tag of the challenge.
        """
        await inter.response.defer()

        stats = gitgud.get_info(inter.author.id)['statistics']

        for x in db.GITGUD_TAGS:
            if tag and tag != x: continue
            if stats[x]['elo'] > 800:
                stats[x]['elo'] -= 100
            else:
                stats[x]['rr'] = 0

        gitgud.update_stats(inter.author.id, stats)
        await inter.send(embeds=[
            embed_success(description="Difficulty has been decreased."),
            embed_cheese(description=await self.stats_table(inter.author)
        )])
                

    @commands.slash_command(description="Start a challenge")
    @gitgud_register()
    @user_guard(group="gitgud", msg="You used this command twice in a row, did you? 🤨")
    async def gitgud(
        self, inter: disnake.ApplicationCommandInteraction,
        tag: commands.option_enum(db.GITGUD_TAGS) = None,
        timer: commands.Range[int, 1, 120] = None                 
    ):
        """
        Parameters
        ----------
        tag: Genre/Tag of the challenge.
        timer: Time limit of the challenge (in minutes).
        """
        
        await inter.response.defer()

        user_id = inter.author.id
        invoker = inter.author.mention
        cfuser = userdat.get(user_id=user_id)
        
        # check if user has active challenge
        if prob := gitlog.get_active_problem(user_id):
            desc = f"You have an active challenge [{prob['name']}]({prob['url']})."
            return await inter.send(embed=embed_alert(description=desc))
        
        # fetch user's gitgud information
        info = gitgud.get_info(user_id)
        if not tag: tag = gitgud.next_tag(user_id)
        stats = info['statistics'][tag]
        rating = max(800, min(3500, stats['elo']))

        # problem suggestion
        problem: Problem = None
        problemset = await find_problem(cfuser.handle, rating, tags=[tag], strict=True, mini=True)
        if problemset: problem = random.choice(problemset)
        else:
            desc = "No unsolved problems within the parameters for user {}."
            return await inter.send(desc.format(cfuser.handle))

        # create embed
        embed = embed_cheese(title=problem.long_name, url=problem.url)
        embed.description = contestdat.get(contest_id=problem.contestId)[0].name
        embed.add_field("Rating", f"`{rating}`")
        embed.add_field("Query Tag", tag)
        embed.add_field("Win Streak", f"`{stats['streak']}` in a row")

        # cancel button and callback
        cancel_button = disnake.ui.Button(
            label=f"Cancel Challenge",
            style=disnake.ButtonStyle.red
        )

        @interaction_check(inter, "Hey, don't press this button!")
        async def cancel_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()
            await inter.edit_original_message(
                view=None, content=None,
                embed=embed_neutral(description="Challenge has been cancelled.")
            )
            cancel_button.disabled = True
        cancel_button.callback = cancel_callback

        # send challenge
        view = disnake.ui.View(timeout=30)
        view.add_item(cancel_button)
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
        if cancel_button.disabled: return

        # user accepted challenge
        cancel_button.disabled = True
        view.clear_items().add_item(cancel_button)
        await inter.edit_original_message(view=view)

        # assign active problem to user
        gitgud.set_active_problem(user_id, problem, tag)

        # start timer
        if not timer: return
        asyncio.create_task(start_gitgud_timer(inter.author, cfuser.handle, problem, tag, timer-0.5))


    @commands.slash_command(description="Complete a challenge")
    @gitgud_register()
    @user_guard(group="gitgud", msg="Wow! You solved this challenge under 30 seconds? 🤨")
    async def gotgud(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        
        user_id = inter.author.id
        prob = gitlog.get_active_problem(user_id)
        if not prob:
            desc = "You don't have any active challenge."
            return await inter.send(embed=embed_alert(description=desc))
        
        tag = gitgud.get_info(user_id)['curr_tag']
        cfuser = userdat.get(user_id=user_id)
        submissions = await cf_api.user.status(handle=cfuser.handle, count=100, silent=True)

        submissions = [
            sub for sub in submissions
            if sub.verdict == "OK"
            and sub.problem.long_name == prob['name']
        ]

        if not submissions:
            desc = "You have not solved this problem."
            return await inter.send(embed=embed_alert(description=desc))

        finish_time = min(sub.creationTimeSeconds for sub in submissions)
        await inter.send(embeds=await gitgud_ok(user_id, prob, tag, finish_time))


    @commands.slash_command(description="Resign a challenge")
    @gitgud_register()
    @user_guard(group="gitgud", msg="Excuse me, what are you doing? 🤨")
    async def nogud(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        
        user_id = inter.author.id
        prob = gitlog.get_active_problem(user_id)
        if not prob:
            desc = "You don't have any active challenge"
            return await inter.send(embed=embed_alert(description=desc))
        
        tag = gitgud.get_info(user_id)['curr_tag']
        await inter.send(embeds=await gitgud_fail(user_id, prob, tag))


    @commands.slash_command(description="Show gitgud history")
    @gitgud_register()
    async def gitlog(self, inter: disnake.ApplicationCommandInteraction, member: disnake.Member = None):
        """
        Parameters
        ----------
        member: Show gitgud history of this member.
        """
        await inter.response.defer()

        if not member: member = inter.author
        invoker = member.mention
        history = gitlog.get_log(member.id)
        if not history:
            return await inter.send(f"{invoker} haven't taken any challenge.")

        for x in history: x['name'] = x['name'].split('.')[0]
        def time_spent(x: dict) -> str:
            return pretty_time_format(x['time_spent'], shorten=True) if x['time_spent'] else ''

        fixed = [[str(i+1), x['name'], x['tag'], str(x['rating']),
                  x['status'], time_spent(x)] for i, x in enumerate(history)]
        
        chunks = chunkify(fixed, 15)
        titles = ['#', 'Problem', 'Tag', 'Rating', 'Status', 'Time']
        pages: List[disnake.Embed] = [
            embed_cheese(description=f"```{maketable(titles, chunk, '><<<<<<')}```")
            for chunk in chunks
        ]

        await inter.edit_original_message(f"Gitgud history of `{member.name}`")
        await paginate(member, await inter.original_message(), pages, self.bot)


    @commands.slash_command(description="Show gitgud statistics")
    @gitgud_register()
    async def gitstats(self, inter: disnake.ApplicationCommandInteraction, member: disnake.Member = None):
        """
        Parameters
        ----------
        member: Show gitgud statistics of this member.
        """
        
        await inter.response.defer()
        if not member: member = inter.author

        await inter.send(embed=embed_cheese(
            description=await self.stats_table(member)
        ), content=f"Gitgud statistics of `{member.name}`")



def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Gitgud(bot))