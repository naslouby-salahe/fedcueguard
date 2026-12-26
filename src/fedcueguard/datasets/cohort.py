from pathlib import Path
from typing import Annotated

from pydantic import Field

from fedcueguard.datasets.prepare import read_programs, read_windows, sorted_tables
from fedcueguard.datasets.programs import Programs, assemble
from fedcueguard.paths import cohort_archive_paths, cohort_digests_path
from fedcueguard.runtime.logs import step
from fedcueguard.runtime.storage import read_record, require_digests
from fedcueguard.types import ArtifactName, FailureDetail, FileDigest, FrozenRecord, ItemCount


class _Digests(FrozenRecord):
    programs: Annotated[FileDigest, Field(alias=ArtifactName.PROGRAMS_ARCHIVE)]
    windows: Annotated[FileDigest, Field(alias=ArtifactName.WINDOWS_ARCHIVE)]


@step
def load_cohort(directory: Path) -> Programs:
    program_path, window_path = cohort_archive_paths(directory)
    digests = read_record(cohort_digests_path(directory), _Digests)
    require_digests(
        {program_path: digests.programs, window_path: digests.windows},
        FailureDetail("supply verified cohort archives"),
    )
    source_programs = read_programs(program_path)
    source_windows = read_windows(window_path, ItemCount(len(source_programs.names)))
    return assemble(sorted_tables(source_programs, source_windows))
