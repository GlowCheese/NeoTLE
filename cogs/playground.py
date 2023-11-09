import io
import random
import logging
import disnake
import random
import asyncio
from disnake.ext import commands
from PIL import Image, ImageDraw, ImageFont

# local imports
import constants
from util import cf_api
from typing import List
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
    minRating: int = 800,
    maxRating: int = 3500,
    query_tags: List[str] = [],
    excluded_tags: List[str] = [],
    strict: bool = False
) -> List[Problem]:
    # input validation
    if minRating % 100 != 0: return []
    if maxRating % 100 != 0: return []

    # fetching problemset
    submissions = await cf_api.user.status(handle=handle, silent=True)
    Submission.filter(submissions, verdict='OK', unique=True)
    problemset = problemdat.get(minRating=minRating, maxRating=maxRating)
    blacklist = [sub.problem.alias for sub in submissions]

    unsolved_problems: List[Problem] = [
        problem for problem in problemset
        if "*special" not in problem.tags
        and (
            not query_tags
            or problem.matching_tags(query_tags)
        )
        and problem.alias not in blacklist
        and not problem.matching_tags(excluded_tags)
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
        self.font = ImageFont.truetype(constants.CJK_REGULAR, size=150)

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
        if tags: query_tags = [tag.lower().strip() for tag in tags.split()]

        excluded_tags = [tag[1:] for tag in query_tags if tag[0] == '~']
        query_tags = [tag for tag in query_tags if tag[0] != '~']

        query_tags = translate_tags(query_tags)
        excluded_tags = translate_tags(excluded_tags)

        unsolved_problems = await find_problem(handle, rating, rating, query_tags, excluded_tags)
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

        @interaction_check(inter, "Hey, don't press this button!")
        async def button_pressed_callback(button_inter: disnake.MessageInteraction):
            nonlocal current_index
            await button_inter.response.defer()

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
    async def stalk(self, inter: disnake.ApplicationCommandInteraction, handle: str = None, param: str = ""):
        """
        Parameters
        ----------
        handle: handle of the user you want to stalk
        param: (hardest) (tags)
        """
        await inter.response.defer()

        param = param.split() if param else []
        hardest = "hardest" in param
        if hardest: param.remove("hardest")

        if not handle:
            cfuser = userdat.get(user_id=inter.author.id)
            if cfuser: handle = cfuser.handle
            else: raise NoHandleSet(inter.author)

        param = translate_tags(param)
        submissions = await cf_api.user.status(handle=handle, silent=True)
        Submission.filter(submissions, verdict='OK', unique=True, tags=param)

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

    @commands.slash_command(description = "Play a game of Tic Tac Toe")
    async def tictactoe(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        content="Wanna play first or second?"
        
        first = disnake.ui.Button(
            label="First",
            style=disnake.ButtonStyle.blurple
        )

        second = disnake.ui.Button(
            label="Second",
            style=disnake.ButtonStyle.blurple
        )

        view = disnake.ui.View(timeout=None)

        @interaction_check(inter, "Hey, don't press this button!")
        async def button_pressed_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()
            await inter.edit_original_message(view=None)

            await self.tictactoe_game_scene(inter, button_inter.component.label == "First")

        first.callback = button_pressed_callback
        second.callback = button_pressed_callback
        view.add_item(first).add_item(second)

        await inter.send(embed=embed_cheese(description=content), view=view)

    async def tictactoe_game_scene(self, inter: disnake.ApplicationCommandInteraction, first: bool):
        board = [' '] * 9
        player = 'X' if first else 'O'
        cmpter = 'O' if first else 'X'

        def who_wins(board: List[str]) -> int:
            for i in range(3):
                if board[i*3] == board[i*3+1] == board[i*3+2] != ' ':
                    return 1 if board[i*3] == 'X' else -1
                if board[i] == board[i+3] == board[i+6] != ' ':
                    return 1 if board[i] == 'X' else -1
            if board[0] == board[4] == board[8] != ' ':
                return 1 if board[0] == 'X' else -1
            if board[2] == board[4] == board[6] != ' ':
                return 1 if board[2] == 'X' else -1
            return 0

        def minimax(board: List[str], is_maximizing: bool) -> int:
            score = who_wins(board)
            if score != 0: return score
            if ' ' not in board: return 0

            if is_maximizing:
                drawable = False
                for i in range(9):
                    if board[i] == ' ':
                        board[i] = 'X'
                        score = minimax(board, False)
                        board[i] = ' '
                        if score == 1: return 1
                        if score == 0: drawable = True
                return 0 if drawable else -1
            else:
                drawable = False
                for i in range(9):
                    if board[i] == ' ':
                        board[i] = 'O'
                        score = minimax(board, True)
                        board[i] = ' '
                        if score == -1: return -1
                        if score == 0: drawable = True
                return 0 if drawable else 1
            
        def cmpter_move(board: List[str]):
            move = -1

            order = list(range(9))
            random.shuffle(order)
            for i in order:
                if board[i] == ' ':
                    board[i] = cmpter
                    score = minimax(board, cmpter == 'O')
                    board[i] = ' '
                    if (cmpter == 'X' and score == 1) or (cmpter == 'O' and score == -1):
                        board[i] = cmpter
                        return
                    if score == 0: move = i
                    elif move == -1: move = i

            board[move] = cmpter

        if not first: cmpter_move(board)
        embed = embed_cheese(description="Your turn!")

        async def set_tictactoe_image(board: List[str]):
            img = Image.new('RGB', (900, 900), color = (255, 255, 255))
            d = ImageDraw.Draw(img)

            for i in range(1, 3):
                d.line([i*300, 0, i*300, 900], fill=(0,0,0), width=10)
                d.line([0, i*300, 900, i*300], fill=(0,0,0), width=10)

            for i in range(9):
                if board[i] == 'X':
                    d.line([i%3*300+75, i//3*300+75, i%3*300+225, i//3*300+225], fill=(255,0,0), width=10)
                    d.line([i%3*300+225, i//3*300+75, i%3*300+75, i//3*300+225], fill=(255,0,0), width=10)
                elif board[i] == 'O':
                    d.ellipse([i%3*300+75, i//3*300+75, i%3*300+225, i//3*300+225], outline=(0,0,255), width=10)
                else:
                    d.text([i%3*300+150, i//3*300+150], str(i+1), fill=(0,0,0), font=self.font, anchor='mm')

            img = img.resize((200, 200), Image.ANTIALIAS)
            
            buffer = io.BytesIO()
            img.save(buffer, format='PNG')
            buffer.seek(0)

            file = disnake.File(buffer, filename='image.png')
            embed.set_image(url='attachment://image.png')
            await inter.edit_original_message(file=file)

        await set_tictactoe_image(board)

        view = disnake.ui.View(timeout=None)
        buttons = [
            disnake.ui.Button(
                label=f"{i}",
                style=disnake.ButtonStyle.blurple,
            )
            for i in range(1, 10)
        ]

        def reset_buttons():
            view.clear_items()
            for i in range(9):
                if board[i] == ' ':
                    view.add_item(buttons[i])

        @interaction_check(inter, "Hey, don't press this button!")
        async def button_pressed_callback(button_inter: disnake.MessageInteraction):
            nonlocal player, cmpter
            await button_inter.response.defer()

            index = int(button_inter.component.label) - 1
            board[index] = player
            await set_tictactoe_image(board)

            if who_wins(board) != 0:
                embed.description = "You win!"
                await inter.edit_original_message(embed=embed, view=None)
                return
            
            if ' ' not in board:
                embed.description = "It's a draw!"
                await inter.edit_original_message(embed=embed, view=None)
                return

            cmpter_move(board)
            await set_tictactoe_image(board)

            if who_wins(board) != 0:
                embed.description = "You lose!"
                await inter.edit_original_message(embed=embed, view=None)
                return
            
            if ' ' not in board:
                embed.description = "It's a draw!"
                await inter.edit_original_message(embed=embed, view=None)
                return

            reset_buttons()
            await inter.edit_original_message(embed=embed, view=view)

        for button in buttons:
            button.callback = button_pressed_callback

        reset_buttons()
        await inter.edit_original_message(embed=embed, view=view)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Playground(bot))