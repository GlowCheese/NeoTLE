import pytest

from lv0.common import *


def test_translate_tags():
    assert translate_tags(["imple", "suffix"]) == {"implementation", "string suffix structures"}
    assert translate_tags(["string", "bfs"]) == {"strings", "dfs and similar"}
    assert translate_tags(["graph", "graph"]) == {"graph matchings", "graphs"}


def test_chunkify():
    assert chunkify([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]
    assert chunkify([1, 2, 3], 1) == [[1], [2], [3]]
    
    with pytest.raises(AssertionError):
        chunkify([1, 2], 3)


def test_shrink():
    assert shrink("Hello, World!", 20) == "Hello, World!"
    assert shrink("Hello, World!", 5) == "He..."
    assert shrink("Hello", 5) == "Hello"
    
    with pytest.raises(AssertionError):
        shrink("Hello", 0)
    
    with pytest.raises(AssertionError):
        shrink("Hello", -1)


def test_log_error(mocker):
    logger = mocker.Mock()
    exception = ValueError("An error occurred")
    
    log_error(logger, "Logging an error", exception)
    
    logger.exception.assert_called_once_with(
        "Logging an error", exc_info=(ValueError, exception, exception.__traceback__), extra=None)


def test_LNP():
    assert LNP("123ABC") == 123
    assert LNP("2021E3. Digital Village") == 2021

    with pytest.raises(ValueError):
        LNP("No digits here")


def test_enhanced_choices():
    arr = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31]
    
    for _ in range(10):
        res = enhanced_choices(arr, 4)
        assert 2 <= res[0] <= 3
        assert 5 <= res[1] <= 11
        assert 13 <= res[2] <= 19
        assert 23 <= res[3] <= 31
