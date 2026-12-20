from collections.abc import Iterator, Sequence
from pathlib import Path

from pyarrow import RecordBatch, Table

class Schema:
    names: list[str]

class ParquetFile:
    schema_arrow: Schema
    def __init__(self, path: Path) -> None: ...
    def read(self, columns: Sequence[str]) -> Table: ...
    def iter_batches(self, batch_size: int, columns: Sequence[str]) -> Iterator[RecordBatch]: ...

def write_table(table: Table, where: Path) -> None: ...
