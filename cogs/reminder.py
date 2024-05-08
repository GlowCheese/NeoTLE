import pytz
import time
import random
import asyncio
import logging
import disnake

from pytz import tzinfo
from disnake import ButtonStyle
from disnake.ext import commands
from collections import defaultdict

from database import reminder
from api import dc_api, cf_dat, clist_api
from cfobjs import Contest, RanklistRow, Party

from lv0.rounds import Round
from lv0.common import SlashInteraction
from lv0.time_utils import pretty_time_format
from lv0.error_handler import InvalidArgument
from lv0.common import EM, chunkify, shrink, log_error
from lv0.error_handler import OrdinaryWarning, OrdinaryError
from lv0.embeds_etc import embed_random, embed_success, embed_neutral

from lv1.subfilter import SubFilter
from lv1.paginator import paginate, tableblock
from lv1.wrapper import is_administrator, no_dm_channel


logger = logging.getLogger(__name__)


_CONTESTS_PER_PAGE = 6
_CONTEST_REFRESH_PERIOD = 20 * 60  # 20 minutes


class NoReminderSet(OrdinaryWarning):
    def __init__(self) -> None:
        super().__init__(
            "Contest reminder has not been set in this server.\n"
            "Set a contest reminder by using `/remind create`."
        )


def _make_contests_embed(contests: list[Round], localtz: tzinfo.DstTzInfo):
    max_duration_len = max(len(x.duration_format()) for x in contests)
    embed = embed_random()
    for contest in contests:
        embed.add_field(
            name=contest.name, inline=False,
            value=contest.description(max_duration_len, localtz)
        )
    return embed


class Reminder(commands.Cog, description="Never miss any upcoming contests again!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.start_time_map: dict[int, list[Round]] = defaultdict(list)
        self.task_map: dict[int, list[asyncio.Task]] = defaultdict(list)

    @commands.Cog.listener()
    async def on_ready(self):
        await self._update_tasks()

    async def _update_tasks(self):
        while True:
            self.start_time_map.clear()
            for contest in await clist_api.future():
                start_time = contest.startTime.timestamp()
                self.start_time_map[start_time].append(contest)

            for guild in reminder.fetchall():
                try:
                    self._reschedule_tasks(guild.id)
                except Exception:
                    pass

            logger.info("Reminder tasks updated")
            await asyncio.sleep(_CONTEST_REFRESH_PERIOD)

    def _reschedule_tasks(self, guild_id: int):
        for task in self.task_map[guild_id]:
            task.cancel()
        self.task_map[guild_id].clear()
        if not self.start_time_map:
            return

        settings = reminder.get(guild_id)
        guild = self.bot.get_guild(guild_id)
        if not settings or not guild:
            return

        role = guild.get_role(settings['role_id'])
        localtz = pytz.timezone(settings['timezone'])
        channel = guild.get_channel(settings['channel_id'])
        if not channel:
            return

        for start_time, contests in self.start_time_map.items():
            contests = [
                contest for contest in contests
                if contest.website in settings['resources']
            ]
            if not contests:
                continue
            for before in settings['befores']:
                before = 60 * before  # convert to seconds
                self.task_map[guild_id].append(
                    asyncio.create_task(
                        self._send_reminder(
                            channel, role, contests,
                            before, start_time, localtz
                        )
                    )
                )

    async def _send_reminder(
        self, channel, role, contests,
        before, start_time, localtz
    ):
        send_time = start_time - before
        delay = send_time - time.time()

        if delay >= 0 and delay <= _CONTEST_REFRESH_PERIOD:
            await asyncio.sleep(delay)

            embed = _make_contests_embed(contests, localtz)
            embed.description = f'About to start <t:{int(start_time)}:R>!'

            await channel.send(role, embed=embed)

    @commands.slash_command(description='Commands for contest reminders')
    async def remind(self, inter):
        pass

    def _make_settings_embed(self, guild_id: int):
        guild = self.bot.get_guild(guild_id)
        settings = reminder.get(guild_id)
        if not settings or not guild:
            raise NoReminderSet()

        localtz = settings['timezone']
        role = guild.get_role(settings['role_id'])
        channel = guild.get_channel(settings['channel_id'])
        befores = ", ".join(map(str, settings['befores']))

        resources = []
        for resource in settings['resources']:
            resource = resource.split(".")[0].capitalize()
            resource = resource if resource != "Oj" else "VNOJ"
            resources.append(f"`{resource}`")

        embed = embed_success(
            description="Type `/remind create` to change these settings."
        ).set_author(
            name="Current Reminder Settings",
            icon_url=self.bot.user.display_avatar
        )
        embed.add_field("Channel", channel.mention)
        embed.add_field("Role", role.mention if role else "Not set")
        embed.add_field("Resources", ", ".join(resources))
        embed.add_field("When", f"{befores} mins before contest starts", inline=False)

        return embed.set_footer(text=f"Server timezone: {localtz}")

    def _reminder_buttons(self):
        return [
            disnake.ui.ActionRow()
            .add_button(
                label="Timezone?",
                style=ButtonStyle.primary,
                custom_id="change_reminder_tz"
            )
            .add_button(
                label="Resources?",
                style=ButtonStyle.success,
                custom_id="change_reminder_rs"
            )
            .add_button(
                label="Disable",
                style=ButtonStyle.danger,
                custom_id="disable_reminder"
            )
        ]

    @commands.Cog.listener("on_button_click")
    async def reminder_update_listener(self, inter: disnake.MessageInteraction):
        if not (settings := reminder.get(inter.guild.id)):
            raise NoReminderSet()

        if inter.component.custom_id == "change_reminder_tz":
            await inter.response.send_modal(
                title="Change Timezone",
                custom_id="change_reminder_tz",
                components=[
                    disnake.ui.TextInput(
                        label="Timezone",
                        custom_id="timezone",
                        min_length=1, required=True,
                        placeholder="Your desired timezone",
                        style=disnake.TextInputStyle.short,
                        value="See: https://pastebin.ai/raw/x14fms3z0o"
                    )
                ]
            )

        elif inter.component.custom_id == "change_reminder_rs":
            await inter.response.defer()

            resources_select = disnake.ui.StringSelect(
                custom_id="change_reminder_rs",
                min_values=1,
                max_values=len(clist_api.SUPPORTED_RESOURCES)
            )

            for resource in clist_api.SUPPORTED_RESOURCES:
                label = resource.split('.')[0].capitalize()
                resources_select.add_option(
                    default=resource in settings['resources'],
                    value=resource,
                    description=resource,
                    label=label if label != "Oj" else "VNOJ"
                )

            desc = "Choose the resources you want to subscribe to:"
            await inter.message.edit(
                components=resources_select,
                embed=embed_random(description=desc).set_author(
                    name="Change Resources",
                    icon_url=self.bot.user.display_avatar
                )
            )

        elif inter.component.custom_id == "disable_reminder":
            await inter.response.defer()

            reminder.remove(inter.guild.id)
            desc = "Contest reminder has been disabled for this server!"
            await inter.message.edit(
                components=[],
                embed=embed_success(description=desc)
            )
            self._reschedule_tasks(inter.guild.id)

    @commands.Cog.listener("on_modal_submit")
    async def reminder_tz_listener(self, inter: disnake.ModalInteraction):
        await inter.response.defer()
        if not reminder.get(inter.guild.id):
            raise NoReminderSet()

        timezone = inter.text_values['timezone']
        assert inter.custom_id == "change_reminder_tz"

        if timezone in pytz.all_timezones:
            reminder.update_timezone(inter.guild.id, timezone)
            await inter.message.edit(
                components=self._reminder_buttons(),
                embed=self._make_settings_embed(inter.guild.id)
            )
            await inter.delete_original_response()
        else:
            desc = "The given timezone is invalid\n"
            desc += "All valid timezones can be found [here]"
            desc += "(https://pastebin.ai/raw/x14fms3z0o)\n\n"
            desc += "Examples of valid timezones:\n"
            examples = random.sample(pytz.all_timezones, 5)
            desc += f"```\n{"\n".join(examples)}\n```"
            await inter.send(
                ephemeral=True,
                embed=embed_neutral(description=desc)
            )

    @commands.Cog.listener("on_dropdown")
    async def reminder_rs_listener(self, inter: disnake.MessageInteraction):
        await inter.response.defer()
        if not reminder.get(inter.guild.id):
            raise NoReminderSet()

        assert inter.component.custom_id == "change_reminder_rs"
        resources = inter.values
        reminder.update_resources(inter.guild.id, resources)
        await inter.message.edit(
            components=self._reminder_buttons(),
            embed=self._make_settings_embed(inter.guild.id)
        )

        self._reschedule_tasks(inter.guild.id)

    async def _verify_reminder_settings(
        self, inter,
        role: disnake.Role,
        channel: disnake.TextChannel
    ):
        err = None
        if role and not role.mentionable:
            err = f"Role `{role.name}` must be mentionable."
        if not isinstance(channel, disnake.TextChannel):
            err = f"`{channel.name}` is not a text channel."
        if not channel.permissions_for(inter.guild.me).send_messages:
            err = (
                "`Send Messages` permission is required\n"
                "to send contest reminders in this channel!"
            )
        if not channel.permissions_for(inter.guild.me).view_channel:
            err = (
                "`View Channel` permission is required\n"
                "to send contest reminders in this channel!"
            )
        if not channel.permissions_for(inter.guild.me).embed_links:
            err = (
                "`Embed Links` permission is required\n"
                "to send contest reminders in this channel!"
            )
        if err:
            raise OrdinaryWarning(err)

    @remind.sub_command(description='Set contest reminder in a specified channel')
    @is_administrator
    @commands.bot_has_permissions(view_channel=True, send_messages=True)
    async def create(
        self, inter: SlashInteraction,
        channel: disnake.TextChannel = None,
        role: disnake.Role = None,
        before: str = None
    ):
        """
        Parameters
        ----------
        channel: Channel to send the reminder
        role: Role to be mentioned in a reminder
        before: Time before contest to send reminder (in minutes)
        """

        await inter.response.defer()

        role_id = channel_id = None
        if settings := reminder.get(inter.guild.id):
            role_id = settings['role_id']
            channel_id = settings['channel_id']

        if before:
            try:
                befores = list(map(int, before.split()))
                assert all(1 <= before <= 2880 for before in befores)
            except AssertionError:
                raise OrdinaryWarning(
                    "before value should be between 1 and 2880!"
                )
            except Exception:
                raise InvalidArgument(before)
            if len(befores) > 3:
                raise OrdinaryWarning(
                    "You can set maximum of 3 before times!"
                )
        elif settings:
            befores = settings['befores']
        else:
            befores = [300]

        if role:
            role_id = role.id
        if channel:
            channel_id = channel.id
        else:
            channel_id = channel_id or inter.channel.id

        role = inter.guild.get_role(role_id)
        channel = inter.guild.get_channel(channel_id)
        await self._verify_reminder_settings(inter, role, channel)
        reminder.set(inter.guild.id, channel_id, role_id, befores)

        try:
            embed = self._make_settings_embed(inter.guild.id)
        except Exception as e:
            owner = f"@{self.bot.owner.name}"
            log_error(logger, "Failed to create contest reminder", e)
            raise OrdinaryWarning(
                "Failed to create contest reminder for this server! 😿\n"
                f"Please try again or contact {owner} for further assist!"
            )

        desc = "Contest reminder has been successfully created!"
        await inter.send(embed=embed_success(description=desc))
        await inter.channel.send(
            embed=embed,
            components=self._reminder_buttons()
        )
        self._reschedule_tasks(inter.guild.id)

    @remind.sub_command(description='Show reminder settings')
    @is_administrator
    @commands.bot_has_permissions(view_channel=True, send_messages=True)
    async def settings(self, inter: SlashInteraction):
        await inter.response.defer()
        embed = self._make_settings_embed(inter.guild.id)

        await inter.send(f"Showing reminder settings for `{inter.guild.name}`:")

        await inter.channel.send(
            embed=embed,
            components=self._reminder_buttons(),
        )

    @remind.sub_command(description='Clear all reminder settings')
    @is_administrator
    async def disable(self, inter: SlashInteraction):
        await inter.response.defer()

        reminder.remove(inter.guild.id)
        await inter.send(embed=embed_success(description=(
            f"**ℹ️{EM}|{EM}**Contest reminder "
            "has been disabled for this server."
        )))
        self._reschedule_tasks(inter.guild.id)

    @remind.sub_command(description="Set the server\'s timezone")
    @is_administrator
    async def timezone(self, inter: SlashInteraction, timezone: str = None):
        """
        Parameters
        ----------
        timezone: Your local area's timezone (leave blank for instructions)
        """

        if timezone in pytz.all_timezones:
            await inter.response.defer()
            if not reminder.get(inter.guild.id):
                raise NoReminderSet()

            reminder.update_timezone(inter.guild.id, timezone)
            await inter.edit_original_response(
                embed=embed_success(description=(
                    f'**ℹ️{EM}|{EM}**Succesfully set the server timezone to `{timezone}`'
                ))
            )

        else:
            desc = 'The given timezone is invalid\n'
            desc += 'All valid timezones can be found [here](https://pastes.io/raw/x14fms3z0o)\n\n'
            desc += 'Examples of valid timezones:\n'
            desc += '```\n' + \
                '\n'.join(random.sample(pytz.all_timezones, 5)) + '\n```'
            raise OrdinaryWarning(desc)

    @commands.slash_command(description='Commands for listing contests')
    async def clist(self, inter: SlashInteraction):
        pass

    async def _send_contest_list(self, inter: SlashInteraction, contests, title, empty_msg):
        if contests is None:
            raise OrdinaryWarning("Contest list not present")
        if len(contests) == 0:
            raise OrdinaryWarning(empty_msg)

        zone = reminder.get(inter.guild.id)
        zone = zone['timezone'] if zone else "UTC"

        await inter.send(title)
        pages = [
            _make_contests_embed(chunk, pytz.timezone(zone))
            for chunk in chunkify(contests, _CONTESTS_PER_PAGE)
        ]
        await paginate(inter.author.id, await inter.original_response(), pages)

    @clist.sub_command(description='List future contests')
    async def future(
        self, inter: SlashInteraction,
        resource: commands.option_enum(
            clist_api.SUPPORTED_RESOURCES) = None  # type: ignore
    ):
        """List future contests."""
        await inter.response.defer()

        if resource:
            resource = [resource]
        else:
            resources = clist_api.SUPPORTED_RESOURCES
        contests = await clist_api.future(resources)
        await self._send_contest_list(
            inter, contests,
            'Future contests',
            'No future contests scheduled'
        )

    @clist.sub_command(description='List active contests')
    async def active(
        self, inter: SlashInteraction,
        resource: commands.option_enum(
            clist_api.SUPPORTED_RESOURCES) = None  # type: ignore
    ):
        """List active contests."""
        await inter.response.defer()

        if resource:
            resource = [resource]
        else:
            resources = clist_api.SUPPORTED_RESOURCES
        contests = await clist_api.active(resources)
        await self._send_contest_list(
            inter, contests,
            'Active contests',
            'No contests currently active'
        )

    @clist.sub_command(description='List recent finished contests')
    async def finished(
        self, inter: SlashInteraction,
        resource: commands.option_enum(
            clist_api.SUPPORTED_RESOURCES) = None  # type: ignore
    ):
        """List recently concluded contests."""
        await inter.response.defer()

        if resource:
            resource = [resource]
        else:
            resources = clist_api.SUPPORTED_RESOURCES
        contests = await clist_api.finished(resources)
        await self._send_contest_list(
            inter, contests,
            'Finished contests',
            'No finished contests found'
        )

    @commands.slash_command(description="Show ranklist for given contest")
    @no_dm_channel
    async def ranklist(
        self, inter: SlashInteraction,
        contest_id: commands.Range[int, 1, ...] = None,
        handles: str = "", server: bool = True
    ):
        """
        Parameters
        ----------
        contest_id: Contest's ID (or ongoing contest if blank)
        handles: Handles to show their ranks (separated by spaces)
        server: True/False (default is True)
        """
        await inter.response.defer()

        filt = SubFilter()
        filt.handles = handles.split()
        if server:
            for _, cf in await dc_api.from_guild(inter.guild):
                filt.handles.append(cf.handle)
            if not filt.handles:
                raise OrdinaryWarning(
                    "No member of this server has "
                    "participated in this contest."
                )

        if contest_id:
            ranklist = await cf_dat.ranklist.info(contest_id)
        else:
            try:
                ranklist = await cf_dat.ranklist.top()
                contest_id = ranklist.contest.id
            except Exception as e:
                log_error(logger, "ranklist", e)
                raise OrdinaryError("No ongoing contest found.")

        now = time.time()
        contest = ranklist.contest

        # --------------------- #
        # create embed number 1 #
        # --------------------- #

        embed = embed_random(title=contest.name, url=contest.url)
        phase = contest.phase.name.capitalize().replace('_', ' ')
        embed.add_field('Phase', value=phase)
        if ranklist.is_rated:
            embed.add_field('Deltas', ranklist.deltas_status)

        if contest.phase == Contest.Phase.CODING:
            when = f'Started <t:{contest.startTime}:R>'
            remaining = pretty_time_format(
                contest.remainingTime,
                always_seconds=False
            )
            when += f'{EM}|{EM}`{remaining}` left'
            embed.add_field('Tick tock', when, inline=False)
        else:
            when = f'Ended <t:{contest.endTime}:R>{EM}|{EM}'
            duration = pretty_time_format(
                contest.duration,
                always_seconds=False
            )
            when += f'Lasted for `{duration}`'
            embed.add_field("When", when, inline=False)

        # --------------------- #
        # create embed number 2 #
        # --------------------- #

        standings = ranklist.rows_by_id
        if filt.handles:
            standings = {
                handle: ranklist.get_row(handle)
                for handle in filt.handles if handle in standings
            }
        standings = [row for row in standings.values()][:100]
        standings.sort(key=lambda row: row.rank)

        if not standings:
            desc = "None of the provided handles are present in this ranklist."
            raise OrdinaryWarning(desc)

        deltas = None
        if ranklist.is_rated:
            deltas = [
                ranklist.get_delta(handle)
                for row in standings
                if (handle := row.party.members[0])
            ]

        indices = [problem.index for problem in ranklist.problems]
        pages = self._make_standings_pages(contest, indices, standings, deltas)
        cache_age = pretty_time_format(
            now - ranklist.cache_time,
            shorten=True, significant=1
        )
        for embed_ in pages:
            embed_.set_footer(
                icon_url=self.bot.user.display_avatar,
                text=f"Fetched {cache_age} ago"
            )
        await paginate(inter.author.id, await inter.original_response(), pages, [embed])

    def _make_standings_pages(
            self, contest: Contest, indices: list[str],
            standings: list[RanklistRow], deltas=None):
        standings_chunks = chunkify(standings, 10)
        deltas_chunks = [None] * len(standings_chunks)

        if contest.type == Contest.Type.ICPC:
            header_style = "><^^" + "^" * len(indices)
            body_style = "><>>" + "^" * len(indices)
            header = ['#', 'Handle', '=', '-'] + indices
        else:
            header_style = "><^" + "^" * len(indices)
            body_style = "><>" + ">" * len(indices)
            header = ['#', 'Handle', '='] + indices
        if deltas:
            header_style += "^"
            body_style += ">"
            header += ['\N{INCREMENT}']
            deltas_chunks = chunkify(deltas, 10)

        def maybe_int(x):
            return x if contest.type == Contest.Type.IOI else int(x)

        pages: list[disnake.Embed] = []
        for standings, deltas in zip(standings_chunks, deltas_chunks):
            matrix = []
            for i, row in enumerate(standings):
                handle = shrink(row.party.members[0], 12)
                virtual = '#' if row.party.type == Party.Type.VIRTUAL else ''

                tokens = [row.rank, handle + ':' + virtual]
                tokens.append(maybe_int(row.points))
                if contest.type == Contest.Type.ICPC:
                    tokens.append(row.penalty)

                for problem_result in row.results:
                    if contest.type != Contest.Type.ICPC:
                        score = ''
                        if problem_result.points:
                            score = maybe_int(problem_result.points)
                    else:
                        score = '+' if problem_result.points else ''
                        if problem_result.rejected:
                            penalty = str(problem_result.rejected)
                            if problem_result.points:
                                score += penalty
                            else:
                                score = '-' + penalty
                    tokens.append(score)

                if deltas:
                    tokens.append(
                        '' if deltas[i] is None else f'{
                            deltas[i]:+}')
                matrix.append(tokens)

            content = tableblock(header, matrix, header_style, body_style)
            pages.append(embed_random(description=content))

        return pages


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Reminder(bot))
