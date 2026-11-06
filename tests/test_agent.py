from types import SimpleNamespace

from notes_keeper.agent import Conversation, _to_openai_tools, _tool_output


def test_conversation_keeps_last_turns():
    conversation = Conversation(limit=4)
    for index in range(4):
        conversation.add_turn(f"u{index}", f"a{index}")

    assert [message["content"] for message in conversation.messages] == [
        "u2",
        "a2",
        "u3",
        "a3",
    ]


def test_conversation_limit_is_even_and_at_least_two():
    assert Conversation(limit=3).limit == 2
    assert Conversation(limit=8).limit == 8


def test_to_openai_tools_maps_mcp_schema():
    tool = SimpleNamespace(
        name="append_note",
        description="Save a note.",
        input_schema={"type": "object", "properties": {}},
    )

    assert _to_openai_tools([tool]) == [
        {
            "type": "function",
            "function": {
                "name": "append_note",
                "description": "Save a note.",
                "parameters": {"type": "object", "properties": {}},
            },
        }
    ]


def test_tool_output_reads_text_blocks():
    result = SimpleNamespace(
        content=[SimpleNamespace(text="ok")],
        is_error=False,
    )

    assert _tool_output(result) == "ok"


def test_tool_output_marks_errors():
    result = SimpleNamespace(
        content=[SimpleNamespace(text="bad input")],
        is_error=True,
    )

    assert _tool_output(result) == "ERROR: bad input"
