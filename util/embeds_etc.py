import disnake
import random

_CF_COLORS = (0xFFCA1F, 0x198BCC, 0xFF2020)

def embed_neutral(**kwargs):
    return disnake.Embed(**kwargs, color=0x979c9f)

def embed_success(**kwargs):
    return disnake.Embed(**kwargs, color=0x2ecc71)

def embed_alert(**kwargs):
    return disnake.Embed(**kwargs, color=0xe9967a)

def embed_cheese(**kwargs):
    return disnake.Embed(**kwargs, color=0xff8c00)

def embed_white(**kwargs):
    return disnake.Embed(**kwargs, color=0xffffff)

def random_cf_color():
    return random.choice(_CF_COLORS)

def cf_color_embed(**kwargs):
    return disnake.Embed(**kwargs, color=random_cf_color())

def attach_image(embed: disnake.Embed, img_file: disnake.File):
    embed.set_image(url=f'attachment://{img_file.filename}')

def set_author_footer(embed: disnake.Embed, user: disnake.User):
    embed.set_footer(text=f'Requested by {user}', icon_url=user.display_avatar)