"""Ambiguous ticker page lists candidates and no market figures."""

from fastapi.testclient import TestClient

from proofline.api.app import create_app
from proofline.claims.models import Candidate
from proofline.report_run import ReportOutcome


def test_ambiguous_ticker_shows_candidates_and_no_figures(tmp_path, monkeypatch) -> None:
    outcome = ReportOutcome(
        kind="ambiguous",
        path=None,
        report_id="none",
        memo=None,
        blocked=None,
        candidates=[
            Candidate(name="Alpha", symbol="ALP"),
            Candidate(name="Beta", symbol="BET"),
        ],
    )

    def _run(*args: object, **kwargs: object) -> ReportOutcome:
        return outcome

    monkeypatch.setattr("proofline.api.routes_reports.run_report", _run)
    client = TestClient(create_app(tmp_path, judge_passcode="secret"))
    response = client.post(
        "/",
        data={"query": "ALP", "mode": "live", "passcode": "secret"},
    )
    assert response.status_code == 409
    assert "Ambiguous ticker" in response.text
    assert "Alpha (ALP)" in response.text
    assert "Beta (BET)" in response.text
    assert "No memo and no market figures" in response.text
    assert "not available from CoinGecko" not in response.text
    assert "$" not in response.text
    assert list(tmp_path.glob("*.json")) == []
