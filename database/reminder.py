from database import _client
db = _client.collection('reminder')


def update_timezone(guild_id: int, timezone: str = None):
    """
    Update timezone for guild.
    """

    doc_ref = db.document(str(guild_id))
    data = doc_ref.get().to_dict()
    if timezone is None and 'timezone' not in data:
        doc_ref.update({'timezone': 'UTC'})
    elif timezone is not None:
        doc_ref.update({'timezone': timezone})


def create(guild_id: int, channel_id: int, role_id: int, before: int):
    """
    Create reminder settings for guild
    """

    db.document(str(guild_id)).set({
        'before': before,
        'role_id': role_id,
        'channel_id': channel_id
    })
    update_timezone(guild_id)


def fetch(guild_id: int) -> dict[str, int | str] | None:
    """
    Return reminder settings for guild
    """

    doc = db.document(str(guild_id)).get()
    return doc.to_dict() if doc.exists else None


def remove(guild_id: int):
    """
    Delete reminder settings for guild
    """

    db.document(str(guild_id)).delete()