import logging
from database import _client

db = _client.collection('users')
logger = logging.getLogger(__name__)



def remove_handle(handle: str):
    """
    Delete document with specified `handle`.
    """
    query = db.where('handle', '==', handle).get()

    for doc in query: doc.reference.delete()
        
        
def fetch_handle(userid: int) -> str | None:
    """
    Return a `handle` associated with specified `userid`.
    """
    doc = db.document(str(userid)).get()
    return doc.get('handle') if doc.exists else None


def retrieve_userid(handle: str) -> int | None:
    """
    Return a `userid` associated with specified `handle`.
    """
    query = db.where('handle', '==', handle).get()
    for doc in query: return int(doc.id)
    return None


def set_handle(userid: int, handle: str):
    """
    Remove old `handle` and set new `handle` for specified `userid`.
    """
    db.document(str(userid)).set({'handle': handle})


def fetchall() -> list[tuple[int, str]]:
    """
    Return a `list` of all pairs `(userid, handle)` from Firestore.
    """
    query = db.get()
    return [(int(doc.id), doc.to_dict()['handle']) for doc in query]


def count() -> int:
    """
    Return the number of users in Firestore.
    """
    return len(list(db.get()))