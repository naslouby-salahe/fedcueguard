import re
import subprocess
from pathlib import Path

from tests.architecture.source_index import REPOSITORY_ROOT

RULES = REPOSITORY_ROOT / "rules" / "semgrep" / "architecture.yml"
SEMGREP = "semgrep@1.188.0"
VIOLATIONS = {
    "no-production-any": "from typing import Any\nitem: Any = None\n",
    "no-print-in-production": "print('x')\n",
    "no-catch-all": "try:\n    run()\nexcept Exception as error:\n    raise\n",
    "no-production-cast": "item = cast(int, raw)\n",
    "no-production-reflection": "item = getattr(owner, name)\n",
    "no-enum-value-access": "item = option.value\n",
    "no-yaml-parsing-outside-config": "item = yaml.safe_load(text)\n",
    "no-environment-configuration": "item = os.getenv(name)\n",
    "no-compatibility-shims": "OldName = NewName\n",
}


def test_every_semgrep_rule_has_a_violation_case() -> None:
    declared = set(re.findall(r"^  - id: (\S+)$", RULES.read_text(encoding="utf-8"), re.MULTILINE))
    assert declared == set(VIOLATIONS)


def test_each_semgrep_rule_flags_its_violation(tmp_path: Path) -> None:
    package = tmp_path / "src" / "fedcueguard"
    package.mkdir(parents=True)
    for rule, source in VIOLATIONS.items():
        (package / f"{rule.replace('-', '_')}.py").write_text(source, encoding="utf-8")
    result = subprocess.run(
        ["uvx", SEMGREP, "--config", str(RULES), "--vim", "--no-git-ignore", "."],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    lines = result.stdout.splitlines()
    for rule in VIOLATIONS:
        filename = f"{rule.replace('-', '_')}.py"
        assert any(filename in line and rule in line for line in lines), (rule, result.stderr)
