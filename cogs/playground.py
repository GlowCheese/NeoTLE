from lv0 import *
from lv1 import cf_api
from lv1.paginator import *
from lv1.api_utils import *
from database.cache import *
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)


class Playground(commands.Cog, description = "Miscellaneous entertaining commands"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.font = ImageFont.truetype(CJK_REGULAR, size=150)

    @commands.slash_command(description = "Suggest Codeforces problem")
    @commands.bot_has_permissions(view_channel=True, send_messages=True, embed_links=True)
    async def gimme(self, inter: disnake.ApplicationCommandInteraction,
                    rating: commands.Range[int, 800, 3500]=None,
                    args: str=""):
        """
        Parameters
        ----------
        rating: Rating of the problem to be suggested
        args: (+tags) (~notags)
        """

        await inter.response.defer()

        # process inputs
        cfuser = userdat.get(userid=inter.author.id)
        handle = cfuser.handle

        if not rating: rating = cfuser.opt_rating
        if rating % 100 != 0:
            raise OrdinaryWarning('Problem rating should be a multiple of 100.')

        args += f" r>={rating} r<={rating}"
        filt = SubFilter(args)

        unsolved_problems = await find_problems([handle], args)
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
            embed.description = contestdat.get_by_id(contest_id).name
            embed.add_field("Rating", f"`{rating}`")
            
            if filt.tags:
                tags = ', '.join(problem.matching_tags(filt.tags))
                embed.add_field("Matched tags", tags)
            if "*special" in filt.notags:
                filt.notags.remove("*special")
            if filt.notags:
                tags = ', '.join(filt.notags)
                embed.add_field("Excluded tags", tags, inline=False)

            return embed
        
        await inter.send(f"Recommended problem for `{handle}`")
        message = await inter.channel.send(
            embed=await create_problem_embed()
        )
        if total == 1: return
        
        # if total number of problems is more than 1,
        # send the embed with a "Next Problem" button
        
        next_problem = disnake.ui.Button(
            label=f"Next Problem (1/{total})",
            style=disnake.ButtonStyle.green,
            emoji="➡️"
        )
        view = disnake.ui.View(timeout=3600)

        async def on_view_timeout():
            next_problem.disabled = True
            view.clear_items().add_item(next_problem)
            try:
                await message.edit(view=view)
            except disnake.errors.NotFound:
                pass
        view.on_timeout = on_view_timeout

        @interaction_check(inter.author.id)
        async def button_pressed_callback(button_inter: disnake.MessageInteraction):
            nonlocal current_index
            await button_inter.response.defer()

            current_index += 1
            next_problem.label = f"Next Problem ({current_index + 1}/{total})"
            if current_index + 1 == total:
                next_problem.disabled = True
                view.clear_items().add_item(next_problem)

            await message.edit(embed=await create_problem_embed(), view=view)

        next_problem.callback = button_pressed_callback
        view.add_item(next_problem)
        await message.edit(view=view)


    @commands.slash_command(description="Upsolve problems you failed to solve in contests")
    @commands.cooldown(1, 5 * 60, commands.BucketType.user)
    async def upsolve(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        handle = userdat.get(userid=inter.author.id).handle
        submissions = await cf_api.user.status(handle)

        problems  = set()
        blacklist = set()

        for sub in submissions:
            if sub.verdict == 'OK':
                blacklist.add(sub.problem)
            else:
                problems.add(sub.problem)

        problems.difference_update(blacklist)
        problems = list(problems)
        random.shuffle(problems)
        problems = list(enumerate(problems, 1))
        
        embeds = []
        for chunk in chunkify(list(problems), 10):
            embed = embed_random(description="")
            for i, problem in chunk:
                embed.description += (
                    f"{i}. [{problem.name}]"
                    f"({problem.url}) ({problem.rating})\n"
                )
            embeds.append(embed)

        await inter.send(f"{inter.author.mention}, upsolve these problems:")
        await paginate(inter.author, await inter.original_response(), embeds)


    @commands.slash_command(description = "Stalk a user")
    async def stalk(self, inter: disnake.ApplicationCommandInteraction,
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

        if not handle:
            cfuser = userdat.get(userid=inter.author.id)
            handle = cfuser.handle

        hardest = '+hardest' in args
        submissions = await cf_api.user.status(handle, args=f"{args} {period} +ac +unique")

        if not submissions:
            await inter.send(embed=embed_alert(description=f'User `{handle}` doesn\'t have any submission.'))
            return
        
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
                subtime = sub.creationTimeSeconds 
                embed.description += f'[{name}]({url}) [{rating}] ({days_ago(subtime)})\n'
            pages.append(embed)

        title = 'Hardest' if hardest else 'Recently'
        await inter.edit_original_response(
            content=f'{title} solved problems by `{handle}`'
        )
        await paginate(inter.author, await inter.original_response(), pages)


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

        @interaction_check(inter.author.id)
        async def button_pressed_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()
            await inter.edit_original_response(view=None)

            await self.tictactoe_game_scene(inter, button_inter.component.label == "First")

        first.callback = button_pressed_callback
        second.callback = button_pressed_callback
        view.add_item(first).add_item(second)

        await inter.send(embed=embed_cheese(description=content), view=view)

    async def tictactoe_game_scene(self, inter: disnake.ApplicationCommandInteraction, first: bool):
        board = [' '] * 9
        player = 'X' if first else 'O'
        cmpter = 'O' if first else 'X'

        def who_wins(board: list[str]) -> int:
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

        def minimax(board: list[str], is_maximizing: bool) -> int:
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

        def cmpter_move(board: list[str]):
            moves = [i for i in range(9) if board[i] == ' ']
            board[random.choice(moves)] = cmpter

        if not first: cmpter_move(board)
        embed = embed_cheese(description="Your turn!")

        async def set_tictactoe_image(board: list[str]):
            image = Image.new('RGB', (900, 900), color = (255, 255, 255))
            d = ImageDraw.Draw(image)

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

            image = image.resize((200, 200), Image.LANCZOS)
            image = image_to_file(image)

            embed.set_image(url='attachment://image.png')
            await inter.edit_original_response(file=image)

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

        @interaction_check(inter.author.id)
        async def button_pressed_callback(button_inter: disnake.MessageInteraction):
            nonlocal player, cmpter
            await button_inter.response.defer()

            index = int(button_inter.component.label) - 1
            board[index] = player
            await set_tictactoe_image(board)

            if who_wins(board) != 0:
                embed.description = "You win!"
                await inter.edit_original_response(embed=embed, view=None)
                return

            if ' ' not in board:
                embed.description = "It's a draw!"
                await inter.edit_original_response(embed=embed, view=None)
                return

            cmpter_move(board)
            await set_tictactoe_image(board)

            if who_wins(board) != 0:
                embed.description = "You lose!"
                await inter.edit_original_response(embed=embed, view=None)
                return

            if ' ' not in board:
                embed.description = "It's a draw!"
                await inter.edit_original_response(embed=embed, view=None)
                return

            reset_buttons()
            await inter.edit_original_response(embed=embed, view=view)

        for button in buttons:
            button.callback = button_pressed_callback

        reset_buttons()
        await inter.edit_original_response(embed=embed, view=view)
    

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Playground(bot))