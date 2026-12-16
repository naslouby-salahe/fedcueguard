import hashlib
from pathlib import Path

import pytest
from pydantic import field_serializer
from pydantic_core import PydanticSerializationError

from fedcueguard.storage import file_digest, write_record
from fedcueguard.types import DatasetName, FrozenRecord


class _Note(FrozenRecord):
    dataset: DatasetName


class _Unserializable(FrozenRecord):
    dataset: DatasetName

    @field_serializer("dataset")
    def refuse(self, _value: DatasetName) -> DatasetName:
        raise ValueError("cannot serialize")


def test_file_digest_is_the_sha256_of_the_bytes(tmp_path: Path) -> None:
    target = tmp_path / "payload"
    target.write_bytes(b"abc")
    assert file_digest(target) == hashlib.sha256(b"abc").hexdigest()


def test_record_is_written_into_a_new_directory(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "note.json"
    write_record(target, _Note(dataset=DatasetName("first")))
    assert _Note.model_validate_json(target.read_bytes()).dataset == "first"
    assert list(target.parent.iterdir()) == [target]


def test_failed_write_keeps_the_previous_record_and_leaves_no_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "note.json"
    write_record(target, _Note(dataset=DatasetName("first")))

    def refuse(_source: Path, _target: Path) -> Path:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "replace", refuse)
    with pytest.raises(OSError, match="disk full"):
        write_record(target, _Note(dataset=DatasetName("second")))
    assert _Note.model_validate_json(target.read_bytes()).dataset == "first"
    assert list(tmp_path.iterdir()) == [target]


def test_record_that_cannot_be_serialized_leaves_nothing_behind(tmp_path: Path) -> None:
    with pytest.raises(PydanticSerializationError):
        write_record(tmp_path / "note.json", _Unserializable(dataset=DatasetName("first")))
    assert not list(tmp_path.iterdir())
