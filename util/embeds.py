import disnake
import random

_ALERT_AMBER = 0xFFBF00
_SUCCESS_GREEN = 0x28A745
_CF_COLORS = (0xFFCA1F, 0x198BCC, 0xFF2020)

def embed_neutral(desc="", title="", color=disnake.Color.light_gray()):
    return disnake.Embed(title=title, description=str(desc), color=color)

def embed_success(desc="", title=""):
    return disnake.Embed(title=title, description=str(desc), color=_SUCCESS_GREEN)

def embed_alert(desc=""):
    return disnake.Embed(description=str(desc), color=_ALERT_AMBER)

def random_cf_color():
    return random.choice(_CF_COLORS)

def cf_color_embed(**kwargs):
    return disnake.Embed(**kwargs, color=random_cf_color())