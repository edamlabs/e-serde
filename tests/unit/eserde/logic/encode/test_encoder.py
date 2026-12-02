"""Jsonable encoder dispatch coverage."""

from __future__ import annotations

import base64
import dataclasses
import enum
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import PurePosixPath
from uuid import UUID

import msgspec
import pytest

from eserde.infra.errors import EncoderError
from eserde.logic.encode.encoder import encode


class _Color(enum.StrEnum):
    RED = "red"
    BLUE = "blue"


class _Int(enum.IntEnum):
    ONE = 1


@dataclasses.dataclass(slots=True, frozen=True)
class _Point:
    x: int
    y: int


class _Vec(msgspec.Struct, frozen=True):
    x: int
    y: int


class _Opaque:
    def __str__(self) -> str:
        return "opaque"


class _Bag(msgspec.Struct, frozen=True, rename="camel"):
    held_value: object
    point: object = None


_PRIMITIVE_CASES: list[tuple[object, object]] = [
    (None, None),
    (True, True),
    (False, False),
    (1, 1),
    (1.5, 1.5),
    ("text", "text"),
]


@pytest.mark.parametrize(
    ("obj", "expected"),
    _PRIMITIVE_CASES,
    ids=["none", "bool-true", "bool-false", "int", "float", "str"],
)
async def test_encode_primitives_passthrough(obj: object, expected: object) -> None:
    assert encode(obj) == expected


async def test_encode_bytes_returns_base64() -> None:
    assert encode(b"hello") == base64.b64encode(b"hello").decode("ascii")


async def test_encode_bytearray_returns_base64() -> None:
    assert encode(bytearray(b"hello")) == base64.b64encode(b"hello").decode("ascii")


async def test_encode_dict_recurses() -> None:
    assert encode({"a": 1, "b": [2, 3]}) == {"a": 1, "b": [2, 3]}


async def test_encode_dict_coerces_non_string_keys() -> None:
    assert encode({1: "a", 2.5: "b"}) == {"1": "a", "2.5": "b"}


async def test_encode_dict_none_key() -> None:
    assert encode({None: 1}) == {"null": 1}


async def test_encode_list_and_tuple_and_set() -> None:
    assert encode([1, 2, 3]) == [1, 2, 3]
    assert encode((1, 2, 3)) == [1, 2, 3]
    assert encode(frozenset([1])) == [1]


async def test_encode_range() -> None:
    assert encode(range(3)) == [0, 1, 2]


async def test_encode_datetime() -> None:
    dt = datetime(2026, 5, 13, 12, 0, tzinfo=UTC)
    assert encode(dt) == "2026-05-13T12:00:00+00:00"


async def test_encode_date() -> None:
    assert encode(date(2026, 5, 13)) == "2026-05-13"


async def test_encode_time() -> None:
    assert encode(time(12, 30)) == "12:30:00"


async def test_encode_timedelta() -> None:
    assert encode(timedelta(seconds=90)) == 90.0


async def test_encode_uuid() -> None:
    uid = UUID("12345678-1234-5678-1234-123456781234")
    assert encode(uid) == "12345678-1234-5678-1234-123456781234"


async def test_encode_decimal() -> None:
    assert encode(Decimal("3.14159")) == "3.14159"


async def test_encode_path() -> None:
    assert encode(PurePosixPath("/srv/app/data")) == "/srv/app/data"


async def test_encode_complex() -> None:
    assert encode(2 + 3j) == {"real": 2.0, "imag": 3.0}


async def test_encode_strenum() -> None:
    assert encode(_Color.RED) == "red"


async def test_encode_intenum() -> None:
    assert encode(_Int.ONE) == 1


async def test_encode_dataclass() -> None:
    assert encode(_Point(1, 2)) == {"x": 1, "y": 2}


async def test_encode_msgspec_struct_frozen() -> None:
    assert encode(_Vec(1, 2)) == {"x": 1, "y": 2}


async def test_encode_struct_fields_take_the_hooks() -> None:
    ### a foreign object inside a Struct meets the same rules as anywhere else; the Struct's own config still holds.
    bag = _Bag(held_value=_Opaque(), point=_Point(1, 2))
    assert encode(bag, default=str) == {"heldValue": "opaque", "point": {"x": 1, "y": 2}}


async def test_encode_struct_foreign_field_without_default_raises() -> None:
    with pytest.raises(EncoderError, match="_Opaque"):
        encode(_Bag(held_value=_Opaque()))


async def test_encode_nested_combination() -> None:
    payload = {"point": _Point(1, 2), "color": _Color.BLUE, "tags": {"a", "b"}}
    encoded = encode(payload)
    assert isinstance(encoded, dict)
    assert encoded["point"] == {"x": 1, "y": 2}
    assert encoded["color"] == "blue"
    tags = encoded["tags"]
    assert isinstance(tags, list)
    assert sorted(map(str, tags)) == ["a", "b"]


async def test_encode_object_with_model_dump() -> None:
    class _FakeModel:
        def model_dump(self, *, mode: str = "python") -> dict[str, object]:
            return {"mode": mode, "a": 1}

    assert encode(_FakeModel()) == {"mode": "json", "a": 1}


async def test_encode_jsonable_key_from_sequence() -> None:
    assert encode({(1, 2): "v"}) == {"[1, 2]": "v"}


async def test_encode_jsonable_key_from_textual() -> None:
    uid = UUID("12345678-1234-5678-1234-123456781234")
    assert encode({uid: "v"}) == {"12345678-1234-5678-1234-123456781234": "v"}


async def test_encode_unsupported_raises() -> None:
    class _Opaque:
        __slots__ = ()

    with pytest.raises(EncoderError):
        encode(_Opaque())


##### HOOKS #####


class _Tag:
    __slots__ = ("value",)

    def __init__(self, value: int) -> None:
        self.value = value


async def test_encode_default_transforms_unknown_type() -> None:
    assert encode({"t": _Tag(3)}, default=lambda tag: tag.value) == {"t": 3}


async def test_encode_default_result_is_rewalked() -> None:
    assert encode(_Tag(1), default=lambda tag: {"v": datetime(2020, 1, 1, tzinfo=UTC)}) == {
        "v": "2020-01-01T00:00:00+00:00"
    }


async def test_encode_default_raises_through_when_hook_fails() -> None:
    def _boom(_obj: object) -> object:
        msg = "nope"
        raise ValueError(msg)

    with pytest.raises(ValueError, match="nope"):
        encode(_Tag(1), default=_boom)


async def test_encode_encoders_preempt_builtin_rules() -> None:
    assert encode({"d": date(2020, 1, 2)}, encoders={date: lambda d: str(d.year)}) == {"d": "2020"}


async def test_encode_encoders_match_exact_type_only() -> None:
    assert encode({"dt": datetime(2020, 1, 2, 3, 4, tzinfo=UTC)}, encoders={date: lambda d: "shadowed"}) == {
        "dt": "2020-01-02T03:04:00+00:00",
    }


async def test_encode_encoders_compose_with_default() -> None:
    encoded = encode({"a": _Tag(1), "b": Fraction(1, 2)}, encoders={_Tag: lambda t: t.value}, default=float)
    assert encoded == {"a": 1, "b": 0.5}


async def test_encode_default_none_keeps_legacy_error() -> None:
    with pytest.raises(EncoderError):
        encode(_Tag(1))


async def test_encode_register_extends_global_rules() -> None:
    class _Registered:
        __slots__ = ()

    encode.register(_Registered)(lambda _obj: "registered")
    assert encode([_Registered()]) == ["registered"]
