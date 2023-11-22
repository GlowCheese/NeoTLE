import pytz
import json
import logging
import disnake
import asyncio
import datetime as dt

from pathlib import Path
from disnake.ext import commands
from recordtype import recordtype
from collections import defaultdict

# local imports
from util.wrapper import *
from util.paginator import *
from core.constants import *
from util.embeds_etc import *
from util.rounds import Round
import util.clist_api as clist
from util.common_utils import *
from database.firebase import reminder


logger = logging.getLogger(__name__)


_CONTESTS_PER_PAGE = 5
_FINISHED_CONTESTS_LIMIT = 10
_CONTEST_REFRESH_PERIOD = 10 * 60  # seconds



def _contest_start_time_format(contest, tz):
    start = contest.start_time.replace(tzinfo=dt.timezone.utc).astimezone(tz)
    tz = str(tz)
    tz_abbr = pytz.timezone(tz).localize(dt.datetime.now()).tzname()
    return f'{start.strftime("%d %b %y, %H:%M")} ({tz_abbr})'


def _contest_duration_format(contest):
    duration_days, duration_hrs, duration_mins, _ = time_format(
        contest.duration.total_seconds())
    duration = f'{duration_hrs}h {duration_mins}m'
    if duration_days > 0:
        duration = f'{duration_days}d ' + duration
    return duration


def _get_formatted_contest_desc(
        start,
        duration,
        url,
        max_duration_len):
    em = '\N{EN SPACE}'
    sq = '\N{WHITE SQUARE WITH UPPER RIGHT QUADRANT}'
    desc = (f'`{em}{start}{em}|'
            f'{em}{duration.rjust(max_duration_len, em)}{em}|'
            f'{em}`[`link {sq}`]({url} "Link to contest page")')
    return desc


def _get_embed_fields_from_contests(contests, localtimezone):
    infos = [(contest.name,
              _contest_start_time_format(contest,
                                         localtimezone),
              _contest_duration_format(contest),
              contest.url) for contest in contests]
    max_duration_len = max(len(duration) for _, _, duration, _ in infos)

    fields = []
    for name, start, duration, url in infos:
        value = _get_formatted_contest_desc(
            start, duration, url, max_duration_len)
        fields.append((name, value))
    return fields


async def _send_reminder_at(channel: disnake.TextChannel, role, contests, before_secs, send_time,
                            localtimezone: pytz.timezone):
    delay = send_time - dt.datetime.utcnow().timestamp()
    if delay <= 0:
        return
    await asyncio.sleep(delay)
    values = time_format(before_secs)

    def make(value, label):
        tmp = f'{value} {label}'
        return tmp if value == 1 else tmp + 's'

    labels = 'day hr min sec'.split()
    before_str = ' '.join(make(value, label)
                          for label, value in zip(labels, values) if value > 0)
    desc = f'About to start in {before_str}'
    embed = cf_color_embed(description=desc)
    for name, value in _get_embed_fields_from_contests(
            contests, localtimezone):
        embed.add_field(name=name, value=value)
    message = await channel.send(embed=embed)
    if role: await message.edit(role.mention)



class Reminder(commands.Cog, description = "Follow upcoming CP contests with our contest reminders"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.contest_cache = None
        self.future_contests = None
        self.active_contests = None
        self.finished_contests = None
        self.start_time_map = defaultdict(list)
        self.task_map = defaultdict(list)

        self.member_converter = commands.MemberConverter()
        self.role_converter = commands.RoleConverter()

    @commands.Cog.listener()
    async def on_ready(self):
        asyncio.create_task(self._update_task())

    async def _update_task(self):
        self._generate_contest_cache()
        current_time = dt.datetime.utcnow()

        self.future_contests = [
            contest for contest in self.contest_cache
            if contest.start_time > current_time
        ]
        self.finished_contests = [
            contest for contest in self.contest_cache
            if contest.start_time + contest.duration < current_time
        ]
        self.active_contests = [
            contest for contest in self.contest_cache
            if contest.start_time <= current_time <= contest.start_time + contest.duration
        ]

        self.active_contests.sort(key=lambda contest: contest.start_time)
        self.finished_contests.sort(
            key=lambda contest: contest.start_time + contest.duration,
            reverse=True
        )
        self.future_contests.sort(key=lambda contest: contest.start_time)
        # Keep most recent _FINISHED_LIMIT
        self.finished_contests = self.finished_contests[:_FINISHED_CONTESTS_LIMIT]
        self.start_time_map.clear()
        for contest in self.future_contests:
            self.start_time_map[time.mktime(contest.start_time.timetuple())].append(contest)
        self._reschedule_all_tasks()

        logger.info(f'Reminder tasks updated.')
        await asyncio.sleep(_CONTEST_REFRESH_PERIOD)
        asyncio.create_task(self._update_task())

    def _generate_contest_cache(self):
        clist.cache(forced=False)
        db_file = Path(CONTESTS_DB)
        with db_file.open() as f:
            data = json.load(f)
        contests = [Round(contest) for contest in data['objects']]
        self.contest_cache = contests

    def _reschedule_all_tasks(self):
        for guild in self.bot.guilds:
            self._reschedule_tasks(guild.id)

    def _reschedule_tasks(self, guild_id):
        for task in self.task_map[guild_id]:
            task.cancel()
        self.task_map[guild_id].clear()
        if not self.start_time_map:
            return
        settings = reminder.fetch(guild_id)
        if settings is None: return
        channel_id = settings['channel_id']
        role_id = settings['role_id']
        before = settings['before']
        localtimezone = settings['timezone']
        localtimezone = pytz.timezone(localtimezone or 'GMT')

        guild = self.bot.get_guild(guild_id)
        channel, role = guild.get_channel(channel_id), guild.get_role(role_id)
        for start_time, contests in self.start_time_map.items():
            if not contests:
                continue
            before_secs = 60 * before
            task = asyncio.create_task(
                _send_reminder_at(
                    channel,
                    role,
                    contests,
                    before_secs,
                    start_time -
                    before_secs, localtimezone)
            )
            self.task_map[guild_id].append(task)

    @staticmethod
    def _make_contest_pages(contests, localtimezone):
        pages = []
        chunks = chunkify(contests, _CONTESTS_PER_PAGE)
        for chunk in chunks:
            embed = cf_color_embed()
            for name, value in _get_embed_fields_from_contests(
                    chunk, localtimezone):
                embed.add_field(name=name, value=value, inline=False)
            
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
        if channel is None:
            await inter.edit_original_message(embed=embed_alert(description='Reminder channel missing. Please configure a new reminder channel by using `/remind config`.'), view = None)
            return False
        if role and not role.mentionable:
            await inter.edit_original_message(embed=embed_alert(description=f'Role `{role.name}` must be mentionable.'), view = None)
            return False
        if channel.type not in [disnake.ChannelType.text, disnake.ChannelType.news]:
            await inter.edit_original_message(embed=embed_alert(description=f'{channel.mention} is not a text channel.'), view = None)
            return False
        if channel.permissions_for(inter.guild.me).send_messages == False:
            await inter.edit_original_message(embed=embed_alert(description=f'Permission for {self.bot.user.mention} to send messages in channel {channel.mention} is required.'), view = None)
            return False
        return True    

    @commands.slash_command(description='Commands for contest reminders')
    async def remind(self, inter):
        pass

    @remind.sub_command(description='Set contest reminder to current channel')
    @is_admin()
    async def here(self, inter: disnake.ApplicationCommandInteraction,
                   role: disnake.Role = None, before: commands.Range[int, 0, ...] = 300):
        """
        Sets reminder channel to current channel, role to the given role, and reminder times to the given values in minutes.

        Parameters
        ----------
        role: Member role to be mentioned when a new contest release
        before: Number of minutes to remind before a contest starts
        """
        await inter.response.defer(ephemeral = True)

        if not await self._verify_reminder_settings(inter, inter.channel, role): return

        role_id = role.id if role else None
        reminder.create(inter.guild.id, inter.channel.id, role_id, before, None)

        await inter.edit_original_message(embed=embed_success(description=
            "Contest reminder has successfully been created!"
            "\nType `/remind settings` to show current settings."
        ))

        self._reschedule_tasks(inter.guild.id)

    @remind.sub_command(description='Set contest reminder in a specified channel')
    @is_admin()
    async def inchannel(self, inter: disnake.ApplicationCommandInteraction,
                        channel: disnake.TextChannel, role: disnake.Role = None, before: commands.Range[int, 0, ...] = 300):
        """
        Sets reminder channel to a specified channel, role to the given role, and reminder times to the given values in minutes.

        Parameters
        ----------
        channel: Channel to set contest reminder in
        role: Member role to be mentioned when a new contest release
        before: Number of minutes to remind before a contest starts
        """
        await inter.response.defer(ephemeral = True)

        if not await self._verify_reminder_settings(inter, channel, role): return

        role_id = role.id if role else None
        reminder.create(inter.guild.id, channel.id, role_id, before, None)

        await inter.edit_original_message(embed=embed_success(description=
            "Contest reminder has successfully been created!"
            "\nType `/remind settings` to show current settings."                                           
        ))

        self._reschedule_tasks(inter.guild.id)

    @remind.sub_command(description='Configure contest reminder settings')
    @is_admin()
    async def config(self, inter: disnake.ApplicationCommandInteraction,
                               channel: disnake.TextChannel = None, role: disnake.Role = None, before: commands.Range[int, 0, ...] = None):
        await inter.response.defer(ephemeral = True)

        if not (settings := reminder.fetch(inter.guild.id)):
            return await inter.edit_original_message(embed=embed_neutral(
                description="Contest reminder has not been set in this server.\n"
                "Set a contest reminder by using `/remind here` or `/remind inchannel`."
            ))
        
        if channel: reminder.update(inter.guild.id, channel_id=channel.id)
        if role: reminder.update(inter.guild.id, role_id=role.id)
        if before: reminder.update(inter.guild.id, before=before)

        message = "Contest reminder has successfully been updated!" \
                  "\nType `/remind settings` to show new settings."
        await inter.edit_original_message(embed=embed_success(description=message))
        self._reschedule_tasks(inter.guild.id)

    @remind.sub_command(description='Show reminder settings')
    @is_admin()
    async def settings(self, inter: disnake.ApplicationCommandInteraction):
        """
        Shows the reminders role, channel, times, and timezone settings."""
        # load settings
        await inter.response.defer()

        if not (settings := reminder.fetch(inter.guild.id)):
            return await inter.edit_original_message(embed=embed_neutral(
                description="Contest reminder has not been set in this server.\n"
                "Set a contest reminder by using `/remind here` or `/remind inchannel`."
            ))
        
        channel = inter.guild.get_channel(settings['channel_id'])
        role_id = settings['role_id']
        role = inter.guild.get_role(role_id).mention if role_id else 'Not set'

        before = settings['before']
        tz = settings['timezone']
        tz = pytz.timezone(tz).localize(dt.datetime.now()).tzname() if tz else 'Not set'

        embed = embed_success(description='Type `/remind config` configure these settings.')
        embed.title = 'Current reminder settings'
        embed.add_field(name='Channel', value=channel.mention, inline=False)
        embed.add_field(name='Role', value=role, inline=False)
        embed.add_field(name='Before', value=f'At {before} mins before contest', inline=False)
        embed.add_field(name='Timezone', value=tz, inline=False)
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
        if self.bot.is_owner(inter.author):
            await inter.response.defer()

            if not (settings := reminder.fetch(inter.guild.id)):
                return await inter.edit_original_message(embed=embed_neutral(
                    description="Contest reminder has not been set in this server.\n"
                    "Set a contest reminder by using `/remind here` or `/remind inchannel`."
                ))
            
            if not (timezone in pytz.all_timezones):
                desc = 'The given timezone is invalid\n'
                desc += 'All valid timezones can be found [here](https://pastebin.com/cydNeAyr)\n\n'
                desc += 'Examples of valid timezones:\n'
                desc += '```\n' + '\n'.join(random.sample(pytz.all_timezones, 5)) + '\n```'
                return await inter.edit_original_message(embed=embed_alert(description=desc))
            reminder.update(inter.guild.id, timezone=str(pytz.timezone(timezone)))
            await inter.edit_original_message(embed=embed_success(
                description=f'Succesfully set the server timezone to {timezone}'
            ))
        else:
            await inter.send(ephemeral=True, embed=embed_alert(description=
                "This feature is undermaintenence.\nPlease come back later!"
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

    @clist.sub_command(description='List future contests')
    async def future(self, inter: disnake.ApplicationCommandInteraction):
        """List future contests."""
        await inter.response.defer()

        contests = self.future_contests
        await self._send_contest_list(
            inter, contests, title='Future contests',
            empty_msg='No future contests scheduled')

    @clist.sub_command(description='List active contests')
    async def active(self, inter):
        """List active contests."""
        await inter.response.defer()

        contests = self.active_contests
        await self._send_contest_list(
            inter, contests, title='Active contests',
            empty_msg='No contests currently active')

    @clist.sub_command(description='List recent finished contests')
    async def finished(self, inter):
        """List recently concluded contests."""
        await inter.response.defer()

        contests = self.finished_contests
        await self._send_contest_list(
            inter, contests, title='Recently finished contests',
            empty_msg='No finished contests found')


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Reminder(bot))
