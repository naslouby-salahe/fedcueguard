import numpy as np
import pytest

from fedcueguard.protocol.detector import detector_scores, encode_detector
from fedcueguard.protocol.release import ReleaseManifest, bind_release
from fedcueguard.protocol.request import (
    Request,
    parse_request,
    predict,
    render_predictions,
    validate_request,
)
from fedcueguard.types import (
    ColumnName,
    ProtocolError,
    ScoreValue,
    TableText,
    Verdict,
)
from tests.support.detectors import release_context, sample_detector
from tests.support.tables import (
    population,
    settings,
    unknown_manifests,
    with_rules,
    write_tables,
)

NAMES = ("alpha", "beta", "gamma")


@pytest.fixture(autouse=True)
def three_columns() -> None:
    programs = population()
    write_tables(programs, settings(programs, unknown_manifests(), {"network_columns": NAMES}))


def _text(header: str, *rows: str) -> TableText:
    return TableText("\n".join([header, *rows]) + "\n")


def _names() -> tuple[ColumnName, ...]:
    return tuple(ColumnName(name) for name in NAMES)


def _windows() -> np.ndarray:
    return np.random.default_rng(8).normal(size=(30, 3)).astype(np.float32)


def _manifest(threshold: ScoreValue | None) -> ReleaseManifest:
    runs = 90 if threshold is not None else 3
    detector = sample_detector(threshold, width=3)
    return bind_release(encode_detector(detector), release_context(runs))


def test_a_request_is_a_header_of_ordered_names_and_rows_of_finite_numbers() -> None:
    request = parse_request(_text(",".join(NAMES), "1,2,3", "4.5,-6,7e2"))
    assert request.columns == _names()
    np.testing.assert_array_equal(
        request.windows, np.array([[1, 2, 3], [4.5, -6, 700]], np.float32)
    )
    validate_request(request, _manifest(None))


@pytest.mark.parametrize(
    "text",
    [
        _text("alpha,beta,gamma", "1,2"),
        _text("alpha,beta,gamma", "1,2,x"),
        _text("alpha,beta,gamma", "1,2,nan"),
        _text("alpha,beta,gamma", "1,2,inf"),
        _text("alpha,beta,gamma", "1,2,1e60"),
        _text("alpha,beta,gamma"),
        TableText(""),
    ],
)
def test_malformed_or_nonfinite_or_empty_requests_are_refused(text: TableText) -> None:
    with pytest.raises(ProtocolError):
        parse_request(text)


@pytest.mark.parametrize(
    "header", ["beta,alpha,gamma", "alpha,beta,delta", "alpha,beta", "alpha,beta,gamma,host"]
)
def test_reordered_renamed_or_extra_columns_are_refused_even_at_the_right_width(
    header: str,
) -> None:
    width = len(header.split(","))
    request = parse_request(_text(header, ",".join("1" for _ in range(width))))
    manifest = _manifest(None)
    with pytest.raises(ProtocolError):
        validate_request(request, manifest)


def test_predictions_are_the_detector_scores_with_a_strict_threshold() -> None:
    windows = _windows()
    detector = sample_detector(None, width=3)
    scores = detector_scores(detector, windows.astype(np.float64))
    threshold = ScoreValue(np.median(scores).item())
    found = predict(sample_detector(threshold, width=3), Request(_names(), windows))
    assert found.verdicts.count(Verdict.ABSTAIN) == 0
    alerts = np.array([verdict is Verdict.ALERT for verdict in found.verdicts])
    np.testing.assert_array_equal(alerts, found.scores > threshold)
    assert Verdict.CLEAR in found.verdicts
    assert Verdict.ALERT in found.verdicts


def test_a_release_without_a_threshold_abstains_on_every_window() -> None:
    found = predict(sample_detector(None, width=3), Request(_names(), _windows()))
    assert set(found.verdicts) == {Verdict.ABSTAIN}
    assert len(found.scores) == 30


def test_predictions_render_one_line_per_window_with_a_lossless_score() -> None:
    found = predict(sample_detector(None, width=3), Request(_names(), _windows()))
    lines = render_predictions(found).splitlines()
    assert lines[0] == "score,verdict"
    assert [float(line.split(",")[0]) for line in lines[1:]] == found.scores.tolist()
    assert {line.split(",")[1] for line in lines[1:]} == {"abstain"}


def test_predict_uses_adaptive_conformal_inference_when_aci_step_is_positive() -> None:
    programs = population()
    doc = settings(programs, unknown_manifests(), {"network_columns": NAMES})
    write_tables(programs, with_rules(doc, "calibration", {"aci_step": 0.05}))
    windows = np.ones((40, 3), dtype=np.float32) * 5.0
    detector = sample_detector(ScoreValue(-10.0), width=3)
    found = predict(detector, Request(_names(), windows))
    assert found.verdicts[0] is Verdict.ALERT
    assert Verdict.CLEAR in found.verdicts[-10:]
