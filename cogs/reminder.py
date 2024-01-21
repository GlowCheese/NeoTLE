import pytz
import logging
import disnake
import asyncio
import datetime as dt

from pytz import tzinfo
from disnake.ext import commands
from collections import defaultdict

from lv0 import *
from lv1.wrapper import *
from database.cache import *
from database.firebase import reminder

logger = logging.getLogger(__name__)


_EM = '\N{EN SPACE}'
_CONTESTS_PER_PAGE = 5
_CONTEST_REFRESH_PERIOD = 10 * 60  # seconds


class NoReminderSet(OrdinaryError):
    def __init__(self) -> None:
        super().__init__(
            "Contest reminder has not been set in this server.\n"
            "Set a contest reminder by using `/remind create`."
        )

def _contests_embed_fields(contests: list[ContestRound], localtz: tzinfo.DstTzInfo):
    max_duration_len = max(len(x.duration_format()) for x in contests)
    return [
        (contest.name, desc) for contest in contests
        for desc in [contest.description(max_duration_len, localtz)]
    ]

class Remind:
    bot: commands.AutoShardedInteractionBot = None
    task_map: dict[int, list[asyncio.Task]] = defaultdict(list)
    start_time_map: dict[int, list[ContestRound]] = defaultdict(list)

    @staticmethod
    def initialize(bot: commands.AutoShardedInteractionBot):
        Remind.bot = bot
        asyncio.create_task(Remind._update_task())

    @staticmethod
    async def _update_task():
        Remind.start_time_map.clear()
        for contest in rounddat.future_contests():
            start_time = time.mktime(contest.start_time.timetuple())
            Remind.start_time_map[start_time].append(contest)
        Remind._reschedule_all_tasks()

        logger.info(f'Reminder tasks updated.')
        await asyncio.sleep(_CONTEST_REFRESH_PERIOD)
        asyncio.create_task(Remind._update_task())

    @staticmethod
    def _reschedule_all_tasks():
        for guild in Remind.bot.guilds:
            Remind._reschedule_tasks(guild.id)

    @staticmethod
    def _reschedule_tasks(guild_id: int):
        for task in Remind.task_map[guild_id]:
            task.cancel()
        Remind.task_map[guild_id].clear()
        if not Remind.start_time_map: return

        settings = reminder.fetch(guild_id)
        if settings is None: return
        guild = Remind.bot.get_guild(guild_id)

        before = settings['before']
        role = guild.get_role(settings['role_id'])
        channel = guild.get_channel(settings['channel_id'])
        localtz = pytz.timezone(settings['timezone'] or 'GMT')

        for start_time, contests in Remind.start_time_map.items():
            if not contests: continue
            before_secs = 60 * before
            send_time = start_time - before_secs
            task = asyncio.create_task(
                Remind._send_reminder(
                    channel, role, contests,
                    before_secs, send_time, localtz
                )
            )
            Remind.task_map[guild_id].append(task)

    @staticmethod
    async def _send_reminder(
        channel: disnake.TextChannel,
        role: disnake.Role,
        contests: ContestRound,
        before_secs: int,
        send_time: int,
        localtz: tzinfo.DstTzInfo
    ):
        delay = send_time - dt.datetime.utcnow().timestamp()
        if delay <= 0: return

        await asyncio.sleep(delay)
        values = time_format(before_secs)

        def make(value, label):
            if value == 0: return ''
            tmp = f'{value} {label}'
            return tmp if value == 1 else tmp + 's'

        labels = 'day hr min sec'.split()
        before_str = ' '.join(
            make(value, label)
            for label, value in zip(labels, values)
        )

        desc = f'About to start in {before_str}'
        embed = embed_random(description=desc)
        contests = _contests_embed_fields(contests, localtz)
        for name, value in contests: embed.add_field(name, value)
        
        # await channel.send(role.mention, embed=embed)
        message = await channel.send(embed=embed)
        if role: await message.edit(role.mention)


class Reminder(commands.Cog, description = "Follow upcoming CP contests with our contest reminders"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        Remind.initialize(self.bot)

    @staticmethod
    def _make_contest_pages(contests, localtz: tzinfo.DstTzInfo):
        pages = []
        chunks = chunkify(contests, _CONTESTS_PER_PAGE)
        for chunk in chunks:
            embed = embed_random()
            contests = _contests_embed_fields(chunk, localtz)
            for name, value in contests:
                embed.add_field(name, value, inline=False)
            pages.append(embed)
            
        return pages

    async def _send_contest_list(self, inter: disnake.ApplicationCommandInteraction,
                                 contests, *, title, empty_msg):
        if contests is None:
            return await inter.edit_original_message(embed=embed_neutral(description='Contest list not present'))
        if len(contests) == 0:
            return await inter.edit_original_message(embed=embed_neutral(description=empty_msg))

        settings = reminder.fetch(inter.guild.id)
        zone = settings['timezone'] if settings and settings['timezone'] else 'GMT'

        await inter.edit_original_message(title)
        pages = self._make_contest_pages(contests, pytz.timezone(zone))
        await paginate(inter.author, await inter.original_message(), pages, self.bot)

    async def _verify_reminder_settings(self, inter, channel, role):
        err = None
        if role and not role.mentionable:
            err = f'Role `{role.name}` must be mentionable.'
        if channel.type not in [disnake.ChannelType.text, disnake.ChannelType.news]:
            err = f'Channel `{channel.name}` is not a text channel.'
        if channel.permissions_for(inter.guild.me).send_messages == False:
            err = (f'Permission for {self.bot.user.mention} to '
                   f'send messages in channel {channel.mention} is required.')
        if err: raise OrdinaryError(err)

    @commands.slash_command(description='Commands for contest reminders')
    async def remind(self, inter):
        pass

    @remind.sub_command(description='Set contest reminder in a specified channel')
    @is_admin()
    async def create(
        self,
        inter: disnake.ApplicationCommandInteraction,
        channel: disnake.TextChannel = None,
        role: disnake.Role = None,
        before: commands.Range[int, 0, ...] = 300
    ):
        """
        Parameters
        ----------
        channel: Channel to send the reminder
        role: Role to be mentioned in a reminder
        before: Time before contest to send reminder (in minutes)
        """

        await inter.response.defer(ephemeral = True)

        role_id = role.id if role else None
        channel_id = channel.id if channel else inter.channel.id

        if settings := reminder.fetch(inter.guild.id):
            if not before: before = settings['before']
            if not role_id: role_id = settings['role_id']
            if not channel_id: channel_id = settings['channel_id']
        
        role = inter.guild.get_role(role_id)
        channel = inter.guild.get_channel(channel_id)
        await self._verify_reminder_settings(inter, channel, role)
        reminder.create(inter.guild.id, channel.id, role.id, before)

        await inter.edit_original_message(
            embed=embed_success(description=(
                "Contest reminder has successfully been created!"
                "\nType `/remind settings` to show current settings."                                           
            ))
        )

        Remind._reschedule_tasks(inter.guild.id)

    @remind.sub_command(description='Show reminder settings')
    @is_admin()
    async def settings(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        settings = reminder.fetch(inter.guild.id)
        if not settings: raise NoReminderSet()
        
        channel = inter.guild.get_channel(settings['channel_id'])
        role = inter.guild.get_role(settings['role_id'])
        role = role.mention if role else 'Not set'
        before = settings['before']
        localtz = settings['timezone'] or 'Not set'

        embed = embed_success(
            title='Current reminder settings',
            description='Type `/remind create` to change these settings.'
        )
        embed.add_field(name='Channel', value=channel.mention, inline=False)
        embed.add_field(name='Role', value=role, inline=False)
        embed.add_field(name='Before', value=f'At {before} mins before contest', inline=False)
        embed.add_field(name='Timezone', value=localtz, inline=False)
        await inter.edit_original_message(content = '', embed=embed)

    @remind.sub_command(description='Clear all reminder settings')
    @is_admin()
    async def disable(self, inter):
        await inter.response.defer()

        reminder.remove(inter.guild.id)
        await inter.edit_original_message(embed=embed_success(
            description='Contest reminder has been disabled for this server.'
        ))
        self._reschedule_tasks(inter.guild.id)

    @remind.sub_command(description="Set the server\'s timezone")
    async def timezone(self, inter: disnake.ApplicationCommandInteraction, timezone: str):
        ok = timezone in pytz.all_timezones
        if await self.bot.is_owner(inter.author) or ok:
            await inter.response.defer()
            if not reminder.fetch(inter.guild.id): raise NoReminderSet()
            
            reminder.update_timezone(inter.guild.id, timezone)
            await inter.edit_original_message(
                embed=embed_success(description=(
                    f'Succesfully set the server timezone to `{timezone}`'
                ))
            )
        elif await self.bot.is_owner(inter.author):
            desc = 'The given timezone is invalid\n'
            desc += 'All valid timezones can be found [here](https://pastes.io/raw/x14fms3z0o)\n\n'
            desc += 'Examples of valid timezones:\n'
            desc += '```\n' + '\n'.join(random.sample(pytz.all_timezones, 5)) + '\n```'
            return await inter.edit_original_message(embed=embed_alert(description=desc))
        else:
            await inter.send(ephemeral=True, embed=embed_alert(description=
                "This feature is not fully functioned.\nPlease come back later!"
            ))

    #     """
        
    #     Parameters
    #     ----------
    #     timezone: Your local area's timezone
    #     """
    #     await inter.response.defer()

    #     modal = disnake.ui.Modal(title="Choose your timezone")
    #     modal.add_text_input(label="Timezone", custom_id="timezone", placeholder="Your selection")

    #     input = disnake.ui.TextInput(
    #         label="Timezone",
    #         custom_id="timezone",
    #         placeholder="Your selection",
    #     )

    #     modal = disnake.ui.Modal(components=[input], custom_id="timezone")
        

    #     class ReplyModal(disnake.ui.Modal):
    #         def __init__(self, msg: disnake.Message) -> None:
    #             components = [
    #                 disnake.ui.TextInput(
    #                     label="Reply",
    #                     custom_id="reply_message",
    #                     placeholder="Write your reply message",
    #                 )
    #             ]
    #             self.msg = msg
    #             super().__init__(title="Reply", custom_id="reply", components=components)

    #         async def callback(self, inter: disnake.ModalInteraction) -> None:
    #             await self.msg.reply(inter.text_values['reply_message'])
    #             await inter.send("Sent!", ephemeral = True, delete_after=1)

    #     if not (timezone in pytz.all_timezones):
    #         desc = 'The given timezone is invalid\n'
    #         desc += 'All valid timezones can be found [here](https://pastebin.com/cydNeAyr)\n\n'
    #         desc += 'Examples of valid timezones:\n'
    #         desc += '```\n' + '\n'.join(random.sample(pytz.all_timezones, 5)) + '\n```'
    #         return await inter.edit_original_message(embed=embed_alert(description=desc))
    #     reminder.update(inter.guild.id, timezone=str(pytz.timezone(timezone)))
    #     await inter.edit_original_message(embed=embed_success(
    #         description=f'Succesfully set the server timezone to {timezone}'
    #     ))

    @commands.slash_command(description='Commands for listing contests')
    async def clist(self, inter: disnake.ApplicationCommandInteraction):
        pass

    @commands.bot_has_permissions(add_reactions=True)
    @clist.sub_command(description='List future contests')
    async def future(self, inter: disnake.ApplicationCommandInteraction):
        """List future contests."""
        await inter.response.defer()

        contests = rounddat.future_contests()
        await self._send_contest_list(
            inter, contests, title='Future contests',
            empty_msg='No future contests scheduled')

    @commands.bot_has_permissions(add_reactions=True)
    @clist.sub_command(description='List active contests')
    async def active(self, inter):
        """List active contests."""
        await inter.response.defer()

        contests = rounddat.active_contests()
        await self._send_contest_list(
            inter, contests, title='Active contests',
            empty_msg='No contests currently active')

    @commands.bot_has_permissions(add_reactions=True)
    @clist.sub_command(description='List recent finished contests')
    async def finished(self, inter):
        """List recently concluded contests."""
        await inter.response.defer()

        contests = rounddat.finished_contests()
        await self._send_contest_list(
            inter, contests, title='Recently finished contests',
            empty_msg='No finished contests found')
        
    @commands.bot_has_permissions(add_reactions=True)
    @commands.slash_command(description="Show ranklist for given contest")
    async def ranklist(
        self, inter: disnake.ApplicationCommandInteraction,
        contest_id: commands.Range[int, 1, ...] = None, args: str = ""
    ):
        """
        Parameters
        ----------
        contest_id: Contest's ID (or ongoing contest if blank)
        args: (+server) (!handles...)
        """
        await inter.response.defer()

        if not contest_id and ranklistdat.empty():
            desc = 'No active contest found!'
            embed = embed_white(description=desc)
            return await inter.edit_original_message(embed=embed)
            
        filt = SubFilter()
        if '+server' in filt.parse(args):
            for userid, cfuser in userdat._users:
                if inter.guild.get_member(userid):
                    filt.handles.append(cfuser.handle)
            if not filt.handles:
                desc = ("No member of this server has "
                        "participated in this contest.")
                embed = embed_neutral(description=desc)
                return await inter.edit_original_message(embed=embed)

        if contest_id:
            ranklist = await ranklistdat.generate(contest_id)
        else:
            ranklist = ranklistdat.top()
            contest_id = ranklist.contest.id

        now = time.time()
        contest = ranklist.contest

        #-----------------------#
        # create embed number 1 #
        #-----------------------#

        embed = embed_random(title=contest.name, url=contest.url)
        phase = contest.phase.capitalize().replace('_', ' ')
        embed.add_field(name='Phase', value=phase)
        if ranklist.is_rated:
            embed.add_field('Deltas', ranklist.deltas_status)

        if contest.phase == 'CODING':
            elapsed = pretty_time_format(now - contest.startTimeSeconds, shorten=True)
            remaining = pretty_time_format(contest.end_time - now, shorten=True)
            msg = f'{elapsed} elapsed{_EM}|{_EM}{remaining} remaining'
            embed.add_field(name='Tick tock', value=msg, inline=False)
        else:
            duration = contest.duration_format()
            since = pretty_time_format(now - contest.end_time, significant=1)
            msg = f'Ended {since} ago{_EM}|{_EM}Lasted {duration}'
            embed.add_field(name='When', value=msg, inline=False)

        #-----------------------#
        # create embed number 2 #
        #-----------------------#

        deltas = None
        standings = ranklist.standing_by_id
        if filt.handles:
            standings = {handle: ranklist.get_standing_row(handle)
                         for handle in filt.handles if handle in standings}
        standings = [row for row in standings.values()][:100]
        standings.sort(key=lambda row: row.rank)
        if ranklist.is_rated:
            deltas = [ranklist.get_delta(ranklist.get_id(row)) for row in standings]

        if not standings:
            desc = f"None of the provided handles are present in this ranklist."
            embed2 = embed_neutral(description=desc)
            return await inter.edit_original_message(embeds=[embed, embed2])
        
        indices = [problem.index for problem in ranklist.problems]
        pages = self._make_standings_pages(contest, indices, standings, deltas)
        await paginate(inter.author, await inter.original_message(), pages, self.bot, [embed])

    def _make_standings_pages(self, contest: Contest, indices: list[str], standings: list[RanklistRow], deltas=None):
        standings_chunks = paginator.chunkify(standings, 10)
        deltas_chunks = [None] * len(standings_chunks)

        if contest.type == 'ICPC':
            header_style = "><^^" + "^" * len(indices)
            body_style   = "><>>" + "^" * len(indices)
            header = ['#', 'Handle', '=', '-'] + indices
        else:
            header_style = "><^" + "^" * len(indices)
            body_style   = "><>" + ">" * len(indices)
            header = ['#', 'Handle', '='] + indices
        if deltas:
            header_style += "^"
            body_style   += ">"
            header += ['\N{INCREMENT}']
            deltas_chunks = paginator.chunkify(deltas, 10)

        def maybe_int(x):
            return x if contest.type == 'IOI' else int(x)

        pages: list[disnake.Embed] = []
        for standings, deltas in zip(standings_chunks, deltas_chunks):
            matrix = []
            for i, row in enumerate(standings):
                handle = shrink(row.party.members[0].handle, 12)
                virtual = '#' if row.party.participantType == 'VIRTUAL' else ''

                tokens = [row.rank, handle + ':' + virtual]
                tokens.append(maybe_int(row.points))
                if contest.type == 'ICPC': tokens.append(row.penalty)

                for problem_result in row.problemResults:
                    if contest.type != 'ICPC':
                        score = ''
                        if problem_result.points:
                            score = maybe_int(problem_result.points)
                    else:
                        score = '+' if problem_result.points else ''
                        if problem_result.rejectedAttemptCount:
                            penalty = str(problem_result.rejectedAttemptCount)
                            if problem_result.points:
                                score += penalty
                            else:
                                score = '-' + penalty    
                    tokens.append(score)
                
                if deltas:
                    tokens.append('' if deltas[i] is None else f'{deltas[i]:+}')
                matrix.append(tokens)

            content = tableblock(header, matrix, header_style, body_style)
            pages.append(embed_random(description=content))

        return pages
    

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Reminder(bot))
