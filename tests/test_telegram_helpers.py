from notes_keeper.telegram_bot import _is_allowed, _split_message


def test_is_allowed_checks_user_id():
    allowed = frozenset({11, 22})

    assert _is_allowed(11, allowed)
    assert not _is_allowed(33, allowed)


def test_split_message_keeps_short_text_whole():
    assert _split_message("hello", limit=10) == ["hello"]


def test_split_message_cuts_long_text():
    assert _split_message("abcdefghij", limit=4) == ["abcd", "efgh", "ij"]
