"""Strict parameter boundary exposed by the browser build API."""
from urllib.parse import parse_qs

from tools.serve import parse_params


def parsed(query):
    return parse_params(parse_qs(query, keep_blank_values=True))


def test_api_accepts_a_closed_room_fit_proposal():
    params, violations = parsed(
        "miao=2&ang=3&runs=30,25,24,23,22&inner_runs=27,25,24,22"
        "&slope=.3&grade=8&fang_length=180&jixin=1"
    )
    assert violations == []
    assert params.puzuo == 8
    assert params.runs == [30, 25, 24, 23, 22]
    assert params.inner_runs == [27, 25, 24, 22]


def test_api_rejects_unsupported_topology_before_geometry():
    params, violations = parsed("miao=0&ang=2&runs=30,30&inner_runs=30,30")
    assert params is None
    assert any("requires miao/ang" in row for row in violations)


def test_api_rejects_nonfinite_and_wrong_length_parameters():
    for query in (
        "miao=1&ang=1&runs=30,nan&inner_runs=30,30",
        "miao=1&ang=1&runs=30&inner_runs=30,30",
        "miao=1&ang=1&runs=30,30&inner_runs=30,30&slope=inf",
        "miao=1&ang=1&runs=30,30&inner_runs=30,30&fang_length=nan",
    ):
        params, violations = parsed(query)
        assert params is None
        assert violations


def test_api_never_treats_touxin_as_a_release_preset():
    params, violations = parsed(
        "miao=1&ang=1&runs=30,30&inner_runs=30,30&jixin=0"
    )
    assert params is None
    assert any("偷心 requires unsafe" in row for row in violations)
