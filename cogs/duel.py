from lv0 import *
from lv1 import *
from database import quest
import database.duel as duo
from database.cache import contestdat
from database.duel import PLACEMENT_DUELS

logger = logging.getLogger(__name__)


def rating_change(player, opponent, verdict):
    actual_outcome = (
        1 if verdict == "Win"  else 
        0 if verdict == "Loss" else 0.5
    )
    K = 128 if player['total'] < PLACEMENT_DUELS else 32
    difference = opponent['elo'] - player['elo']
    expected_outcome = 1 / (1 + 10**(difference / 400))
    return int(K * (actual_outcome - expected_outcome))


class Duel(commands.Cog, description="Coding challenge with people around the world!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
    
    @commands.Cog.listener()
    async def on_ready(self):
        duo.cancel_all_pending_logs()
        duo.matching_task = asyncio.create_task(duo.matching_loop())


    async def _duel_get_ready(self, challenger: disnake.User, mode: str):
        log = duo.fetch_last_log(challenger.id)
        challengee = await self.bot.fetch_user(log['challengee'])
        challenger_handle = userdat.get(userid=challenger.id).handle
        challengee_handle = userdat.get(userid=challengee.id).handle

        await challenger.create_dm()
        await challengee.create_dm()

        ready_msg = "Ready :white_check_mark:"
        waiting_msg = "Waiting <a:Loading:1203230894782160936>"

        embed = embed_random(description="Click the button below to get ready!")
        embed.add_field("You", waiting_msg)
        embed.set_author(name="Match Found!", icon_url=self.bot.user.display_avatar)

        embed1=embed.copy().add_field(challengee_handle, waiting_msg)
        embed2=embed.copy().add_field(challenger_handle, waiting_msg)
        msg1 = await challenger.send(embed=embed1)
        msg2 = await challengee.send(embed=embed2)

        view1 = disnake.ui.View(timeout=30)
        view2 = disnake.ui.View(timeout=30)
        ready_button1 = disnake.ui.Button(
            emoji="✅", label="Ready",
            style=disnake.ButtonStyle.green
        )
        ready_button2 = disnake.ui.Button(
            emoji="✅", label="Ready",
            style=disnake.ButtonStyle.green
        )

        players_ready = 0
        @callback_handler
        async def ready_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()

            if button_inter.user.id == challenger.id:
                ready_button1.disabled = True
                view1.clear_items().add_item(ready_button1)
                embed1.set_field_at(0, "You", ready_msg)
                embed2.set_field_at(1, challenger_handle, ready_msg)
                await msg1.edit(embed=embed1, view=view1)
                await msg2.edit(embed=embed2, view=view2)
            else:
                ready_button2.disabled = True
                view2.clear_items().add_item(ready_button2)
                embed2.set_field_at(0, "You", ready_msg)
                embed1.set_field_at(1, challengee_handle, ready_msg)
                await msg2.edit(embed=embed2, view=view2)
                await msg1.edit(embed=embed1, view=view1)

            nonlocal players_ready
            players_ready += 1

        ready_button1.callback = ready_callback
        ready_button2.callback = ready_callback
        await msg1.edit(view=view1.add_item(ready_button1))
        await msg2.edit(view=view2.add_item(ready_button2))

        async def ready_wait():
            while players_ready < 2:
                await asyncio.sleep(1)

        ready_task = asyncio.create_task(ready_wait())
        timeout_task = asyncio.create_task(view1.wait())
        
        done, _ = await asyncio.wait(
            [ready_task, timeout_task],
            return_when=asyncio.FIRST_COMPLETED
        )

        if ready_task in done:
            timeout_task.cancel()
            await self._duel_start(challenger, challengee, mode)
        else:
            ready_task.cancel()
            desc = "One of the players didn't ready in time!"
            embed = embed_neutral(description=desc)
            embed.set_author(name="Match Cancelled!", icon_url=self.bot.user.display_avatar)
            await msg1.edit(embed=embed, view=None)
            await msg2.edit(embed=embed, view=None)
            duo.update_status(challenger.id, "Cancelled")
                

    async def _duel_start(self, challenger: disnake.User, challengee: disnake.User, mode: str):
        desc = f"Challenge will start in a few seconds! Good luck ⚔️"
        await challenger.send(embed=embed_random(description=desc), delete_after=5)
        await challengee.send(embed=embed_random(description=desc), delete_after=5)

        challenger_handle = userdat.get(userid=challenger.id).handle
        challengee_handle = userdat.get(userid=challengee.id).handle
        challenger_rating: int = duo.get_duelist(challenger.id)['elo']
        challengee_rating: int = duo.get_duelist(challengee.id)['elo']

        try:
            problems = await find_problems(
                [challenger_handle, challengee_handle],
                f"r>={min(3200, challenger_rating, challengee_rating)}"
            )
            problems.sort(key=lambda x: x.rating)

            size = 1 if mode == "classic" else 9
            max_rating = problems[size-1].rating
            problems = [p for p in problems if p.rating <= max_rating]
            random.shuffle(problems)
            duo.update_problemset(challenger.id, problems[:size])
        except Exception as e:
            duo.update_status(challenger.id, "Cancelled")
            desc = "Failed to prepare problems! Please try again later."
            await challenger.send(embed=embed_alert(description=desc))
            await challengee.send(embed=embed_alert(description=desc))
            log_error(logger, "Failed to prepare problems!", e)
        else:
            duo.update_status(challenger.id, "Ongoing")
            if mode == "classic": await self._duel_classic(challenger, challengee)


    async def _duel_classic(self, challenger: disnake.User, challengee: disnake.User):
        log = duo.fetch_last_log(challenger.id)

        prob_name, prob = list(log['problems'].items())[0]
        await challenger.send(f"{challenger.mention}, here's your challenge!")
        await challengee.send(f"{challengee.mention}, here's your challenge!")

        embed = embed_cheese(title=prob_name, url=prob['url'])
        contest = contestdat.get_by_id(prob['contestId'])
        embed.description = contest.name
        embed.add_field("Rating", f"`{prob['rating']}`")

        view = disnake.ui.View().add_item(
            disnake.ui.Button(
                url=prob['url'],
                label="Open the challenge!"
            )
        )

        await challenger.send(embed=embed, view=view)
        await challengee.send(embed=embed, view=view)


    async def _duel_refresh(self, challenger: disnake.User, challengee: disnake.User):
        mode = duo.fetch_last_log(challenger.id)['mode']
        if mode == "classic": return await self._refresh_classic(challenger, challengee)


    async def _refresh_classic(self, challenger: disnake.User, challengee: disnake.User):
        log = duo.fetch_last_log(challenger.id)
        prob_name, _ = list(log['problems'].items())[0]
        
        sub1 = await has_submission(
            userdat.get(userid=challenger.id).handle,
            prob_name, f"df>={log['issue_time']} +ac"
        )
        sub2 = await has_submission(
            userdat.get(userid=challengee.id).handle,
            prob_name, f"df>={log['issue_time']} +ac"
        )

        if sub1 and (not sub2 or sub1.creationTimeSeconds < sub2.creationTimeSeconds):
            await self._duel_end(challenger, challengee, "Win")
            return True
        elif sub2:
            await self._duel_end(challenger, challengee, "Loss")
            return True
        
        return False
    

    async def _show_rating_change(self, user: disnake.User, delta: int):
        info = duo.get_duelist(user.id)
        log = duo.format_log(user.id, duo.fetch_last_log(user.id))
        time_spent = pretty_time_format(log['time_spent'], significant=1)
        charts = ["chart_with_upwards_trend", "chart_with_downwards_trend"]

        embed = embed_random()
        embed.set_author(name="Rating Change", icon_url=user.display_avatar)
        embed.add_field("New Rating", f"**{info['elo']}**")
        embed.add_field("ΔRR", f"**{delta:+}**")
        embed.description = (
            f"Your rating has been updated! :{charts[delta < 0]}:"
        )
        embed.add_field("Time Spent", time_spent)
        embed.set_footer(text=f"Streak: {info['streak']}")

        await user.send(embed=embed)


    async def _duel_end(self, challenger: disnake.User, challengee: disnake.User, status: str):
        finish_time = int(time.time())
        issue_time = duo.fetch_last_log(challenger.id)['issue_time']
        if finish_time - issue_time >= 120:
            if status == "Win":  quest.add_duels(challenger.id)
            if status == "Loss": quest.add_duels(challengee.id)
        duo.update_status(challenger.id, status, finish_time)
        
        challenger_ = duo.get_duelist(challenger.id)
        challengee_ = duo.get_duelist(challengee.id)
        challenger_handle = userdat.get(userid=challenger.id).handle
        challengee_handle = userdat.get(userid=challengee.id).handle

        status2 = duo.opposite_status(status)
        delta1 = rating_change(challenger_, challengee_, status)
        delta2 = rating_change(challengee_, challenger_, status2)
        duo.update_duelist(challenger.id, delta=delta1, result=status)
        duo.update_duelist(challengee.id, delta=delta2, result=status2)

        draw_desc = "The duel has ended in a draw! :handshake:"
        win_desc = "Congrats! You have bested `{0}` in a duel! :trophy:"
        loss_desc = "Aww man! `{0}` has bested you in a duel! :cry:"

        if status == "Win":
            await challenger.send(embed=embed_success(
                description=win_desc.format(challengee_handle)))
            await challengee.send(embed=embed_random(
                description=loss_desc.format(challenger_handle)))
        elif status == "Loss":
            await challenger.send(embed=embed_random(
                description=loss_desc.format(challengee_handle)))
            await challengee.send(embed=embed_success(
                description=win_desc.format(challenger_handle)))
        else:
            await challenger.send(embed=embed_neutral(description=draw_desc))
            await challengee.send(embed=embed_neutral(description=draw_desc))

        await self._show_rating_change(challenger, delta1)
        await self._show_rating_change(challengee, delta2)


    @commands.slash_command(description="General duel command group")
    async def duel(self, inter):
        pass

        
    @duel.sub_command(description="Offer a draw to your opponent")
    @user_guard(group='duel draw', msg='Draw already offered!')
    @commands.bot_has_permissions(send_messages=True)
    @duo.has_ongoing_duel
    async def draw(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        log = duo.fetch_last_log(inter.author.id)
        
        if inter.author.id == log['challenger']:
            opponent = await self.bot.fetch_user(log['challengee'])
        else:
            opponent = await self.bot.fetch_user(log['challenger'])

        desc = f"{inter.author.mention} has offered a draw!"
        embed = embed_random(description=desc)
        message = await opponent.send(embed=embed, delete_after=110)

        view = disnake.ui.View(timeout=120)
        accept_button = disnake.ui.Button(
            emoji="✅", label="Accept",
            style=disnake.ButtonStyle.green
        )
        decline_button = disnake.ui.Button(
            emoji="❌", label="Decline",
            style=disnake.ButtonStyle.red
        )
        log_id = duo.fetch_last_log(inter.author.id)['id']

        async def on_view_timeout():
            accept_button.disabled = True
        view.on_timeout = on_view_timeout

        @callback_handler
        async def draw_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()
            log = duo.fetch_last_log(inter.author.id)
            if log["id"] != log_id or log["status"] != "Ongoing":
                raise OrdinaryWarning("This duel has already ended!")

            if button_inter.component.custom_id == accept_button.custom_id:
                desc = "Draw accepted! The match has ended."
                embed = embed_success(description=desc)
                try:
                    await message.edit(embed=embed, view=None)
                    await inter.author.send(embed=embed)
                except:
                    pass
                await self._duel_end(inter.author, opponent, "Draw")
            else:
                embed = embed_neutral(description="Draw declined!")
                await message.edit(embed=embed, view=None)
                embed.description="Draw declined by your opponent!"
                await inter.author.send(embed=embed)
                
            accept_button.disabled = True

        accept_button.callback = draw_callback
        decline_button.callback = draw_callback
        view.add_item(accept_button).add_item(decline_button)

        await message.edit(view=view)
        desc = "Draw offer has been sent!"
        await inter.send(embed=embed_random(description=desc))
        while not accept_button.disabled: await asyncio.sleep(1)

    
    @duel.sub_command(description="Resign from the ongoing duel")
    @user_guard(group='duel resign', msg='Resignation already offered!')
    @commands.bot_has_permissions(send_messages=True)
    @duo.has_ongoing_duel
    async def resign(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        log = duo.fetch_last_log(inter.author.id)
        
        if inter.author.id == log['challenger']:
            opponent = await self.bot.fetch_user(log['challengee'])
        else:
            opponent = await self.bot.fetch_user(log['challenger'])

        desc = "Are you sure you want to resign?"
        embed = embed_random(description=desc)
        await inter.send(embed=embed, delete_after=110)

        view = disnake.ui.View(timeout=120)
        confirm_button = disnake.ui.Button(
            emoji="✅", label="Confirm",
            style=disnake.ButtonStyle.green
        )
        cancel_button = disnake.ui.Button(
            emoji="❌", label="Cancel",
            style=disnake.ButtonStyle.red
        )
        log_id = duo.fetch_last_log(inter.author.id)['id']

        async def on_view_timeout():
            confirm_button.disabled = True
        view.on_timeout = on_view_timeout

        @callback_handler
        async def resign_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()
            log = duo.fetch_last_log(inter.author.id)
            if log["id"] != log_id or log["status"] != "Ongoing":
                raise OrdinaryWarning("This duel has already ended!")

            if button_inter.component.custom_id == confirm_button.custom_id:
                desc = "You resigned! The match has ended."
                embed = embed_neutral(description=desc)
                try:
                    await inter.edit_original_response(embed=embed, view=None)
                    embed.description = desc.replace("You", "Your opponent")
                    embed.color = disnake.Color.green()
                    await opponent.send(embed=embed)
                except:
                    pass
                if inter.author.id == log['challenger']:
                    await self._duel_end(inter.author, opponent, "Loss")
                else:
                    await self._duel_end(opponent, inter.author, "Win")
            else:
                embed = embed_neutral(description="Resignation cancelled!")
                await inter.edit_original_response(embed=embed, view=None)
            confirm_button.disabled = True

        confirm_button.callback = resign_callback
        cancel_button.callback = resign_callback
        view.add_item(confirm_button).add_item(cancel_button)

        await inter.edit_original_response(view=view)
        while not confirm_button.disabled: await asyncio.sleep(1)


    @duel.sub_command(description="Refresh ongoing duel status")
    @commands.bot_has_permissions(send_messages=True)
    @duo.has_ongoing_duel
    async def refresh(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        log = duo.fetch_last_log(inter.author.id)

        if inter.author.id == log['challenger']:
            opponent = await self.bot.fetch_user(log['challengee'])
            has_changed = await self._duel_refresh(inter.author, opponent)
        else:
            opponent = await self.bot.fetch_user(log['challenger'])
            has_changed = await self._duel_refresh(opponent, inter.author)

        if has_changed:
            desc = "Duel status has been updated!"
            embed = embed_success(description=desc)
        else:
            desc = "No change in duel status."
            embed = embed_neutral(description=desc)

        await inter.send(embed=embed, ephemeral=True)


    @duel.sub_command(description="Start a duel challenge!")
    @commands.bot_has_permissions(send_messages=True, embed_links=True)
    @duo.duel_register
    async def start(
        self, inter: disnake.ApplicationCommandInteraction,
        mode: commands.option_enum(duo.GAME_MODES)="classic"
    ):
        """
        Parameters
        ----------
        mode: Gamemode of the challenge (default is `classic`).
        """
        await inter.response.defer()

        duo.check_available_for_duel(inter.author.id)
        if mode == "tictactoe":
            raise OrdinaryWarning("This gamemode will be available soon!")

        author = inter.author
        desc = "Finding a worthy opponent <a:Loading:1203230894782160936>"
        embed = embed_random(description=desc)
        embed.set_author(name=author.name, icon_url=author.display_avatar)

        message = await inter.channel.send(embed=embed)
        await inter.delete_original_response()

        view = disnake.ui.View(timeout=None)
        cancel_button = disnake.ui.Button(
            emoji="⛔", label="Cancel",
            style=disnake.ButtonStyle.red
        )
        readme_button = disnake.ui.Button(
            label="Read Me!",
            style=disnake.ButtonStyle.gray
        )

        @interaction_check(inter.author.id)
        async def cancel_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()

            cancel_button.disabled = True
            embed.color = disnake.Color.dark_gray()
            embed.description = "Challenge has been cancelled!"

            await message.edit(embed=embed, view=None)
        cancel_button.callback = cancel_callback

        @callback_handler
        async def readme_callback(button_inter: disnake.MessageInteraction):
            await button_inter.send(embed=DUEL_CLASSIC_GUIDE, ephemeral=True)
        readme_button.callback = readme_callback

        async def cancelled():
            while not cancel_button.disabled:
                await asyncio.sleep(1)

        view.add_item(cancel_button).add_item(readme_button)
        await message.edit(embed=embed, view=view)

        cancel_task = asyncio.create_task(cancelled())
        matching_task = asyncio.create_task(duo.wait_until_matched(author.id, mode))
    
        done, _ = await asyncio.wait([cancel_task, matching_task], return_when=asyncio.FIRST_COMPLETED)
        if cancel_task in done: return matching_task.cancel()

        cancel_task.cancel()
        embed.color = disnake.Color.green()
        embed.description = "Match found! Check your DMs."
        try:
            await message.edit(embed=embed, view=None)
        finally:
            if author.id == duo.fetch_last_log(author.id)['challenger']:
                await self._duel_get_ready(author, mode)


    @duel.sub_command(description="Show recent duel history")
    @commands.bot_has_permissions(add_reactions=True)
    async def recent(self, inter: disnake.ApplicationCommandInteraction,
                     duelist: disnake.Member = None):
        await inter.response.defer()

        if not duelist: duelist = inter.author
        if not duo.has_duelist(duelist.id):
            raise OrdinaryWarning(f"{duelist.mention} is not a duelist!")

        logs = [log for log in duo.fetch_formatted_logs(duelist.id)
                if log['status'] != "Cancelled"][:100]
        
        if not logs:
            raise OrdinaryWarning("You don't have any duel history!")

        pages: list[disnake.Embed] = []
        titles = ["#", "Opponent", "Mode", "Status", "Time Spent"]
        def time_spent(x: dict) -> str:
            return '' if not x['time_spent'] \
            else pretty_time_format(x['time_spent'], significant=1)
        
        for chunk in chunkify(list(enumerate(logs, start=1)), 10):
            matrix = []
            for i, log in chunk:
                opponent = await self.bot.fetch_user(log['opponent'])
                matrix.append([
                    i, opponent, log['mode'],
                    log['status'], time_spent(log)
                ])
            content = tableblock(titles, matrix, ">^^^^", "><^^<")
            pages.append(embed_random(description=content))

        message = await inter.original_response()
        await paginate(inter.author, message, pages)


    @duel.sub_command(description="Show duelist profile")
    async def profile(self, inter: disnake.ApplicationCommandInteraction,
                      duelist: disnake.Member = None):
        """
        Parameters
        ----------
        duelist: Show profile of this duelist (default is you)
        """
        await inter.response.defer()

        if not duelist: duelist = inter.author
        if not duo.has_duelist(duelist.id):
            raise OrdinaryWarning(f"{duelist.mention} is not a duelist!")
        cfuser = userdat.get(userid=duelist.id)

        info = duo.get_duelist(duelist.id)
        if info['total'] == 0:
            raise OrdinaryWarning(f"{duelist.mention} hasn't played any duel yet!")
        
        rating = f"**{info['elo']}**"
        if rating != "**Unrated**": rating += f" (max. **{info['max_elo']}**)"
        win_rate = int(100*info['wins']/info['total'])
        streak = f"**{info['streak']}** wins (best. **{info['best_streak']}**)"
        last_duel = duo.fetch_last_log(duelist.id)['issue_time']

        desc = f"Showing duelist profile of [{cfuser.handle}]({cfuser.url})"
        embed = embed_random(description=desc)
        embed.add_field("Duel Rating", f"**{info['elo']}**")
        embed.add_field("Duels", f"**{info['total']}** played")
        embed.add_field("Total Wins", f"**{info['wins']}** wins ({win_rate}%)")
        embed.add_field("Current Streak", streak)
        embed.add_field("Last duel", f"<t:{last_duel}:R>")
        embed.set_thumbnail(url=cfuser.titlePhoto)

        await inter.send(embed=embed)
        

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Duel(bot))