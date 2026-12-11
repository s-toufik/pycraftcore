from pycraftcore.templating import path_value, references, resolve, resolve_all

CONTEXT = {"fetch": {"body": {"items": [{"name": "milk"}], "count": 2}}, "trigger": "manual"}


def test_a_path_walks_maps_and_lists() -> None:
    assert path_value(CONTEXT, "fetch.body.items.0.name") == "milk"
    assert path_value(CONTEXT, "fetch.body.items.9") is None
    assert path_value(CONTEXT, "fetch.missing.deeper") is None


def test_placeholders_are_replaced_and_unknown_ones_kept() -> None:
    text = resolve("{{ trigger }}: {{fetch.body.count}} items, {{ other.x }}", CONTEXT)

    assert text == "manual: 2 items, {{ other.x }}"


def test_a_structured_value_becomes_json() -> None:
    assert resolve("{{ fetch.body.items }}", CONTEXT) == '[{"name": "milk"}]'


def test_every_string_of_a_structure_is_resolved() -> None:
    resolved = resolve_all(
        {"a": ["{{ trigger }}", 3], "b": {"c": "{{ fetch.body.count }}"}}, CONTEXT
    )

    assert resolved == {"a": ["manual", 3], "b": {"c": "2"}}


def test_references_name_each_source_once() -> None:
    assert references("{{ a.x }} {{ b }} {{ a.y }}") == ("a", "b")
