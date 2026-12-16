import ast
from dataclasses import dataclass

from tests.architecture.rules import Finding
from tests.architecture.source_index import REPOSITORY_ROOT


@dataclass(frozen=True)
class Exemption:
    rule: str
    path: str
    symbol: str
    detail: str
    reason: str
    regression_test: str


EXEMPTIONS: tuple[Exemption, ...] = ()


def _matches(exemption: Exemption, finding: Finding) -> bool:
    return (
        exemption.rule == finding.rule
        and finding.location.startswith(f"{exemption.path}:")
        and exemption.symbol == finding.symbol
        and finding.detail.startswith(exemption.detail)
    )


def apply_exemptions(
    findings: list[Finding], exemptions: tuple[Exemption, ...] = EXEMPTIONS
) -> tuple[list[Finding], list[Exemption]]:
    used: set[Exemption] = set()
    remaining: list[Finding] = []
    for finding in findings:
        matching = [item for item in exemptions if _matches(item, finding)]
        if matching:
            used.update(matching)
        else:
            remaining.append(finding)
    return remaining, [item for item in exemptions if item not in used]


def regression_test_exists(exemption: Exemption) -> bool:
    path_text, _, function = exemption.regression_test.partition("::")
    path = REPOSITORY_ROOT / path_text
    if not path.is_file():
        return False
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return any(
        isinstance(node, ast.FunctionDef) and node.name == function for node in ast.walk(tree)
    )
