import asyncio
import logging
import random
import disnake
from util import cf_api
from util.embeds import *
from util.wrapper import *
import util.database as db
from disnake.ext import commands
from util.database import gitguddb
from util.comp import Problem
from cogs.playground import find_problem
from util.cache import userdat, contestdat
from util.paginator import chunkify, maketable, paginate
from util.cf_common import rating2rank, pretty_time_format


logger = logging.getLogger(__name__)

class Gitgud(commands.Cog, description = "Time for the CHALLENGE!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command()
    async def gitgud(self, inter: disnake.ApplicationCommandInteraction):
        pass

    @gitgud.sub_command(description="Start a challenge")
    @handle_check()
    @gitgud_register()
    @user_guard(group="gitgud", msg="You used this command twice in a row, did you? 🤨")
    async def start(self, inter: disnake.ApplicationCommandInteraction,
                    tag: commands.option_enum(db.GITGUD_TAGS) = None):
        
        await inter.response.defer()

        user_id = inter.author.id
        cfuser, = userdat.get(user_id=user_id)
        handle = cfuser.handle
        
        prob_name, prob_url = gitguddb.get_active_prob(user_id)
        if prob_name:
            desc = f"You have an active challenge [{prob_name}]({prob_url})."
            await inter.send(embed=embed_alert(desc))
            return
        
        if not tag: tag = gitguddb.next_tag(user_id)
        tag_stats = gitguddb.get_stats(user_id)[tag]
        rating = max(800, min(3500, tag_stats[0]))

        unsolved_problems: list[Problem] = []
        while rating <= 3500:
            unsolved_problems = await find_problem(handle, rating, [tag])
            if unsolved_problems: break
            rating += 100

        if not unsolved_problems:
            await inter.send("🤨")
            return
        
        problem = random.choice(unsolved_problems)

        # create embed
        problem_name = f"{problem.index}. {problem.name}"
        contest_id = problem.contestId
        
        embed = disnake.Embed(title=problem_name, url=problem.url, color=disnake.Colour(0xff8c00))
        embed.description = contestdat.get(contest_id=contest_id)[0].name
        embed.add_field("Rating", f"`{tag_stats[0]}`")
        embed.add_field("Query Tag", tag)
        embed.add_field("AC Streak", f"`{tag_stats[3]}` in a row")

        cancel_button = disnake.ui.Button(
            label=f"Cancel Challenge",
            style=disnake.ButtonStyle.red
        )
        async def cancel_callback(button_inter: disnake.MessageInteraction):
            await inter.edit_original_message(
                embed=embed_neutral("Challenge has been cancelled."),
                view=None, content=None
            )
            await button_inter.response.defer()
            cancel_button.disabled = True
        async def cancelled():
            while not cancel_button.disabled:
                await asyncio.sleep(1)
        cancel_button.callback = cancel_callback

        view = disnake.ui.View(timeout=20)
        view.add_item(cancel_button)

        invoker = inter.author.mention
        await inter.send(f"{invoker}, here's my challenge!", embed=embed, view=view)

        await asyncio.wait([
            asyncio.create_task(view.wait()),
            asyncio.create_task(cancelled())
        ], return_when=asyncio.FIRST_COMPLETED)

        if cancel_button.disabled: return
        cancel_button.disabled = True
        view.clear_items().add_item(cancel_button)
        await inter.edit_original_message(view=view)

        gitguddb.set_active_prob(user_id, problem, tag)
        gitguddb.write_log(user_id, handle, 'Ongoing')

    @gitgud.sub_command(description="Complete a challenge")
    @handle_check()
    @gitgud_register()
    @user_guard(group="gitgud", msg="Wow! You solved this challenge under 20 seconds? 🤨")
    async def complete(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        
        user_id = inter.author.id
        prob_name, prob_url = gitguddb.get_active_prob(user_id)
        if not prob_name:
            await inter.send(embed=embed_alert("You don't have any active challenge"))
            return

        tag = gitguddb.get_tag(user_id)
        cfuser, = userdat.get(user_id=user_id)
        submissions = await cf_api.user.status(handle=cfuser.handle)
        if all(sub.problem.long_name != prob_name for sub in submissions):
            await inter.send(embed=embed_alert("You haven't solve this problem yet, have you?"))
            return

        old_stats = gitguddb.get_stats(user_id)[tag]
        delta, double_rankup = gitguddb.ok(user_id)
        new_stats = gitguddb.get_stats(user_id)[tag]

        embeds = []
        if rating2rank(old_stats[0]) != rating2rank(new_stats[0]):
            desc = f"You have been ranked up to: **{rating2rank(new_stats[0]).title}**"
            embeds.append(embed_success(desc))

        embed = embed_success(title="Rating Changes")
        embed.set_footer(text=prob_name, icon_url=cfuser.titlePhoto)
        embed.add_field("Query Tag", tag)
        embed.add_field("AC Streak", f"`{new_stats[3]}` in a row")

        embed.add_field("ΔRR", f"`+{delta}`")
        embed.add_field("New RR", f"`{new_stats[0]} (+{new_stats[1]})`")
        embed.add_field("Rank Title", f"`{rating2rank(new_stats[0]).title}`")
        embed.description = f"RR left until rank-up: `{80-new_stats[1]}RR`\n"
        embed.description += "Well done! You have accomplished this challenge!"

        embeds.append(embed)
        if double_rankup:
            desc = "💡  Double rank-up has been applied as\n"\
                   "a reward to your outstanding performance!"
            embeds.append(embed_success(desc))

        await inter.send(embeds=embeds)
        issue_time = gitguddb.get_issue_time(user_id)
        gitguddb.change_log_status(user_id, issue_time, "Ok")
        gitguddb.reset_challenge(user_id)

    @gitgud.sub_command(description="Resign a challenge")
    @handle_check()
    @gitgud_register()
    @user_guard(group="gitgud", msg="Excuse me, what are you trying to do? 🤨")
    async def resign(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        
        user_id = inter.author.id
        prob_name, _ = gitguddb.get_active_prob(user_id)
        if not prob_name:
            await inter.send(embed=embed_alert("You don't have any active challenge"))
            return
        
        tag = gitguddb.get_tag(user_id)
        old_stats = gitguddb.get_stats(user_id)[tag]
        delta = gitguddb.fail(user_id)
        new_stats = gitguddb.get_stats(user_id)[tag]

        embeds = []
        cfuser, = userdat.get(user_id=user_id)

        if rating2rank(old_stats[0]) != rating2rank(new_stats[0]):
            desc = f"You have been deranked to: **{rating2rank(new_stats[0]).title}**"
            embeds.append(embed_neutral(desc))

        embed = embed_neutral(title="Rating Changes")
        embed.set_footer(text=prob_name, icon_url=cfuser.titlePhoto)
        embed.add_field("Query Tag", tag)
        embed.add_field("AC Streak", f"`0` in a row")

        embed.add_field("ΔRR", f"`{delta}`")
        embed.add_field("New RR", f"`{new_stats[0]} (+{new_stats[1]})`")
        embed.add_field("Rank Title", f"`{rating2rank(new_stats[0]).title}`")
        embed.description = f"RR left until rank-up: `{80-new_stats[1]}RR`"
        embed.description += "\nCome on! I know you will do better ✊"

        embeds.append(embed)
        await inter.send(embeds=embeds)
        issue_time = gitguddb.get_issue_time(user_id)
        gitguddb.change_log_status(user_id, issue_time, "Fail")
        gitguddb.reset_challenge(user_id)

    @commands.slash_command(description="Show gitgud history")
    async def gitlog(self, inter: disnake.ApplicationCommandInteraction, member: disnake.Member = None):
        await inter.response.defer()

        if not member: member = inter.author
        invoker = member.mention
        history = gitguddb.get_log(member.id)
        if not history:
            return await inter.send(f"{invoker} haven't taken any challenge.")

        for x in history: x['prob_name'] = x['prob_name'].split('.')[0]
        def time_spent(x: dict) -> str:
            return pretty_time_format(x['time_spent'], shorten=True) if x['status'] == 'Ok' else ''

        fixed = [[str(i+1), x['prob_name'], x['tag'], str(x['rating']),
                  x['status'], time_spent(x)] for i, x in enumerate(history)]
        
        chunks = chunkify(fixed, 15)
        pages: list[disnake.Embed] = [
            disnake.Embed(
                color=0xff8c00,
                description="```" + maketable([['#', 'Problem', 'Tag', 'Rating',
                            'Status', 'Time']] + chunk, '><<<<<<') + "```"
            )
            for chunk in chunks
        ]

        await inter.edit_original_message(f"Gitgud history of `{member.name}`")
        await paginate(member, await inter.original_message(), pages, self.bot)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Gitgud(bot))