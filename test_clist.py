import pytest

from api import clist_api
from lv0.rounds import ContestRound

@pytest.mark.asyncio
async def test_clist():
    print()
    rounds = await clist_api.future(["codeforces.com"])
    assert isinstance(rounds[0], ContestRound)
    assert rounds[0].website == "codeforces.com"
    print(f"codeforces.com: {rounds[0].name}")
    for resource in clist_api.SUPPORTED_RESOURCES:
        rounds = await clist_api.finished([resource])
        assert isinstance(rounds[0], ContestRound)
        assert rounds[0].website == resource
        print(f"{resource}: {rounds[0].name}")
