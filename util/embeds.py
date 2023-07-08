import disnake
from util.cf_common import rating2rank

_ALERT_AMBER = 0xFFBF00
_SUCCESS_GREEN = 0x28A745

def embed_neutral(desc, color=None):
    return disnake.Embed(description=str(desc), color=color)

def embed_success(desc):
    return disnake.Embed(description=str(desc), color=_SUCCESS_GREEN)

def embed_alert(desc):
    return disnake.Embed(description=str(desc), color=_ALERT_AMBER)

def get_rating_color(rating):
    rank = rating2rank(rating)
    return disnake.Colour(rank.color_embed)