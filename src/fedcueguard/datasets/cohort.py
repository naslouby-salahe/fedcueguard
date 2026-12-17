from pathlib import Path

from fedcueguard.datasets.prepare import read_programs, read_windows, sorted_tables
from fedcueguard.datasets.programs import Programs, assemble
from fedcueguard.paths import cohort_archive_paths
from fedcueguard.runtime.logs import step
from fedcueguard.types import ItemCount


@step
def load_cohort(directory: Path) -> Programs:
    program_path, window_path = cohort_archive_paths(directory)
    source_programs = read_programs(program_path)
    source_windows = read_windows(window_path, ItemCount(len(source_programs.names)))
    return assemble(sorted_tables(source_programs, source_windows))
