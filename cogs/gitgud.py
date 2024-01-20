import asyncio
import logging
import random
import disnake
from disnake.ext import commands

from lv0 import *
from lv1 import cf_api
from lv1.wrapper import *
from database.cache import *
import database.firebase as db
from lv1.api_utils import find_problem
from database.firebase import gitgud, gitlog

logger = logging.getLogger(__name__)


async def start_gitgud_timer(user: disnake.User, cfuser: User, prob: Problem, tag: str, timer: int):
    await asyncio.sleep(timer*60)
    prob = {'name': prob.long_name, 'url': prob.url}

    # check if challenge status is still ongoing
    if gitlog.get_active_problem(user.id) != prob: return

    submissions = await cf_api.user.status(cfuser.handle, count=100)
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
            embeds=await gitgud_ok(user.id, cfuser, prob, tag, finish_time)
        )
    else:
        await user.create_dm()
        await user.send(
            content="Tick tick! Time's up!",
            embeds=await gitgud_fail(user.id, cfuser, prob, tag)
        )


async def gitgud_ok(userid: int, cfuser: User, prob: Problem, tag: str, finish_time: int) -> list[disnake.Embed]:
    tag: str = gitgud.fetch(userid)['curr_tag']
    old_stats = gitgud.fetch(userid)['statistics'][tag]
    delta = gitgud.end(userid, finish_time)
    new_stats = gitgud.fetch(userid)['statistics'][tag]

    embeds = []
    if rating2rank(old_stats['elo']) != rating2rank(new_stats['elo']):
        desc = f"You have been ranked up to: **{rating2rank(new_stats['elo']).title}**"
        embeds.append(embed_success(description=desc))

    embed = embed_success(title="Rating Changes")
    embed.set_footer(text=prob['name'], icon_url=cfuser.titlePhoto)
    embed.add_field("Query Tag", tag)
    embed.add_field("Win Streak", f"`{new_stats['streak']}` in a row")

    time_spent = gitlog.fetch_last_log(userid)['time_spent']
    embed.add_field("ΔRR", f"`+{delta}`")
    embed.add_field("New RR", f"`{new_stats['elo']} (+{new_stats['rr']})`")
    embed.add_field("Time Spent", pretty_time_format(time_spent, significant=2))
    embed.description = f"RR left until rank-up: `{80-new_stats['rr']}RR`\n"
    embed.description += "Well done! You have accomplished this challenge!"

    embeds.append(embed)
    if delta >= 80:
        desc = "💡  Double rank-up has been applied as\n"\
               "a reward to your outstanding performance!"
        embeds.append(embed_success(description=desc))

    return embeds


async def gitgud_fail(userid: int, cfuser: User, prob: Problem, tag: str) -> list[disnake.Embed]:
    tag: str = gitgud.fetch(userid)['curr_tag']
    old_stats = gitgud.fetch(userid)['statistics'][tag]
    delta = gitgud.end(userid)
    new_stats = gitgud.fetch(userid)['statistics'][tag]

    embeds = []
    if rating2rank(old_stats['elo']) != rating2rank(new_stats['elo']):
        desc = f"You have been deranked to: **{rating2rank(new_stats['elo']).title}**"
        embeds.append(embed_neutral(description=desc))

    embed = embed_neutral(title="Rating Changes")
    embed.set_footer(text=prob['name'], icon_url=cfuser.titlePhoto)
    embed.add_field("Query Tag", tag)
    embed.add_field("ΔRR", f"`{delta}`")
    embed.add_field("New RR", f"`{new_stats['elo']} (+{new_stats['rr']})`")
    embed.description = f"RR left until rank-up: `{80-new_stats['rr']}RR`"
    embed.description += "\nCome on! I know you will do better :pleading_face:"

    embeds.append(embed)
    return embeds


async def stats_table(member: disnake.Member) -> str:
    stats = gitgud.fetch(member.id)['statistics']
    assert isinstance(stats, dict)

    stats = list(stats.items())
    stats.sort(key=lambda x: (-x[1]['elo'], -x[1]['rr']))
    wins = [x for x in gitlog.fetch_logs(member.id) if x['status'] == "Ok"]

    matrix = []
    for tag, x in stats:
        if (tot_tries := x['tries']) == 0: continue

        rating = f"{x['elo']} (+{x['rr']})"
        streak = f"{x['streak']} win{'s' if x['streak'] > 1 else ''}"

        tot_wins = len([x for x in wins if x['tag'] == tag])
        win_percent = int(100*tot_wins/tot_tries)

        tot = f"{tot_wins}/{tot_tries} ({win_percent}%)"
        matrix.extend([[tag, rating, streak, tot]])

    titles = ['Tag', 'Rating', 'Streak', 'Total Wins']
    if matrix: return tableblock(titles, matrix, '^^^^', '<<<<')
    else: return f"User `{member.name}` has not solved any challenge."


class Gitgud(commands.Cog, description = "Challenge yourself to become better!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot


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

        userid = inter.author.id
        invoker = inter.author.mention
        cfuser = userdat.get(userid=userid)
        
        # check if user has active challenge
        if prob := gitlog.get_active_problem(userid):
            desc = f"You have an active challenge [{prob['name']}]({prob['url']})."
            return await inter.send(embed=embed_alert(description=desc))
        
        # fetch user's gitgud information
        info = gitgud.fetch(userid)
        if not tag: tag = gitgud.next_tag(userid)
        stats = info['statistics'][tag]
        rating = max(800, min(3500, stats['elo']))

        # problem suggestion
        problem: Problem = None
        problemset = await find_problem([cfuser.handle], f"r>={rating} +{tag.split()[0]}")
        if problemset:
            min_rating = min(prob.rating for prob in problemset)
            problemset = [p for p in problemset if p.rating == min_rating]
            problem = random.choice(problemset)
        else:
            desc = "No unsolved problems within the parameters for user {}."
            return await inter.send(desc.format(cfuser.handle))
        
        # create embed
        embed = embed_cheese(title=problem.long_name, url=problem.url)
        embed.description = contestdat.get_by_id(contest_id=problem.contestId).name
        embed.add_field("Rating", f"`{rating}`")
        embed.add_field("Query Tag", tag)
        embed.add_field("Win Streak", f"`{stats['streak']}` in a row")

        # cancel button and callback
        cancel_button = disnake.ui.Button(
            label=f"Cancel Challenge",
            style=disnake.ButtonStyle.red
        )

        @interaction_check(inter)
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
        gitgud.set_active_problem(userid, problem, tag)

        # start timer
        if not timer: return
        asyncio.create_task(start_gitgud_timer(inter.author, cfuser, problem, tag, timer-0.5))


    @commands.slash_command(description="Complete a challenge")
    @gitgud_register()
    @user_guard(group="gitgud", msg="Wow! You solved this challenge under 30 seconds? 🤨")
    async def gotgud(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        
        # fetch active challenge
        userid = inter.author.id
        if not (prob := gitlog.get_active_problem(userid)):
            desc = "You don't have any active challenge."
            return await inter.send(embed=embed_alert(description=desc))
        
        tag = gitgud.fetch(userid)['curr_tag']
        cfuser = userdat.get(userid=userid)

        for sub in await cf_api.user.status(cfuser.handle, count=100):
            if sub.verdict == "OK" and sub.problem.long_name == prob['name']:
                finish_time = sub.creationTimeSeconds
                embeds = await gitgud_ok(userid, cfuser, prob, tag, finish_time)
                return await inter.send(embeds=embeds)

        desc = "You have not solved this problem."
        await inter.send(embed=embed_alert(description=desc))


    @commands.slash_command(description="Resign a challenge")
    @gitgud_register()
    @user_guard(group="gitgud", msg="Excuse me, what are you doing? 🤨")
    async def nogud(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        
        # fetch active challenge
        userid = inter.author.id
        if not (prob := gitlog.get_active_problem(userid)):
            desc = "You don't have any active challenge"
            return await inter.send(embed=embed_alert(description=desc))
        
        tag = gitgud.fetch(userid)['curr_tag']
        cfuser = userdat.get(userid=userid)

        await inter.send(embeds=await gitgud_fail(userid, cfuser, prob, tag))


    @commands.slash_command(description="Show gitgud history")
    @gitgud_register()
    @commands.bot_has_permissions(add_reactions=True)
    async def gitlog(self, inter: disnake.ApplicationCommandInteraction, member: disnake.Member = None):
        """
        Parameters
        ----------
        member: Show gitgud history of this member.
        """
        await inter.response.defer()

        # fetch member informations
        if not member: member = inter.author
        invoker = member.mention
        if not (history := gitlog.fetch_logs(member.id)):
            return await inter.send(f"{invoker} haven't taken any challenge.")

        # reformat informations
        for x in history: x['name'] = x['name'].split('.')[0]
        def time_spent(x: dict) -> str:
            return '' if not x['time_spent'] else pretty_time_format(
                x['time_spent'],
                shorten=True, significant=2, always_seconds=False 
            )
        fixed = [[str(i+1), x['name'], x['tag'], str(x['rating']),
                  x['status'], time_spent(x)] for i, x in enumerate(history)]
        
        # make pages
        chunks = chunkify(fixed, 15)
        titles = ['#', 'Problem', 'Tag', 'Rating', 'Status', 'Time']
        pages: list[disnake.Embed] = [
            embed_cheese(description=tableblock(titles, chunk, '>^^^^^', '><<^^<'))
            for chunk in chunks
        ]

        # show pages
        await inter.edit_original_message(f"Gitgud history of `{member.name}`")
        await paginate(inter.author, await inter.original_message(), pages, self.bot)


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
            description=await stats_table(member)
        ), content=f"Gitgud statistics of `{member.name}`")



def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Gitgud(bot))