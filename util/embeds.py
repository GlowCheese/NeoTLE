import disnake
import random

_ALERT_AMBER = 0xFFBF00
_SUCCESS_GREEN = 0x28A745
_NEUTRAL_GRAY = disnake.Color.light_gray()
_CF_COLORS = (0xFFCA1F, 0x198BCC, 0xFF2020)

def embed_neutral(**kwargs):
    return disnake.Embed(**kwargs, color=_NEUTRAL_GRAY)

def embed_success(**kwargs):
    return disnake.Embed(**kwargs, color=_SUCCESS_GREEN)

def embed_alert(**kwargs):
    return disnake.Embed(**kwargs, color=_ALERT_AMBER)

def embed_cheese(**kwargs):
    return disnake.Embed(**kwargs, color=0xff8c00)

def random_cf_color():
    return random.choice(_CF_COLORS)

def cf_color_embed(**kwargs):
    return disnake.Embed(**kwargs, color=random_cf_color())