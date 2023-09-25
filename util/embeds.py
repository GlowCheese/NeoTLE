import disnake

_ALERT_AMBER = 0xFFBF00
_SUCCESS_GREEN = 0x28A745

def embed_neutral(desc="", title="", color=disnake.Color.light_gray()):
    return disnake.Embed(title=title, description=str(desc), color=color)

def embed_success(desc="", title=""):
    return disnake.Embed(title=title, description=str(desc), color=_SUCCESS_GREEN)

def embed_alert(desc=""):
    return disnake.Embed(description=str(desc), color=_ALERT_AMBER)