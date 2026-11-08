"""Gemini provider: parse the real `agy -p /quota --output-format json` payload (captured 2026-11-08)."""
from datetime import datetime, timezone

from claude_quota.gemini import parse_agy_quota
from claude_quota.server import render_gemini_markdown

PAYLOAD = {
    "conversation_id": "", "status": "SUCCESS", "num_turns": 0,
    "command": {"name": "usage", "data": {
        "description": "Within each group, models share a weekly limit and a 5-hour limit.",
        "groups": [
            {"name": "Gemini Models", "buckets": [
                {"id": "gemini-weekly", "window": "weekly", "remaining_fraction": 0.5900805592536926,
                 "reset_time": "2026-11-15T13:17:41Z"},
                {"id": "gemini-5h", "window": "5h", "remaining_fraction": 0.5685673952102661,
                 "reset_time": "2026-11-08T23:17:41Z"}]},
            {"name": "Claude and GPT models", "buckets": [
                {"id": "3p-weekly", "window": "weekly", "remaining_fraction": 1,
                 "reset_time": "2026-11-15T20:57:55Z"}]},
            {"name": "Empty", "buckets": [{"id": "x", "window": "5h", "remaining_fraction": 0,
                                           "reset_time": "2026-11-08T22:00:00Z"}]},
        ]}},
}
NOW = datetime(2026, 11, 8, 21, 0, 0, tzinfo=timezone.utc)


def test_parse_buckets_to_percent_used():
    status = parse_agy_quota(PAYLOAD, now=NOW)
    by_id = {lim["bucket_id"]: lim for lim in status["limits"]}
    assert len(by_id) == 4
    assert by_id["gemini-weekly"]["percent_used"] == 41.0
    assert by_id["gemini-5h"]["percent_used"] == 43.1
    assert by_id["gemini-5h"]["minutes_until_reset"] == 137
    assert by_id["3p-weekly"]["percent_used"] == 0.0
    assert by_id["x"]["severity"] == "exceeded"
    assert by_id["gemini-weekly"]["group"] == "Gemini Models"


def test_no_groups_means_none():
    # /quota typed as a prompt (e.g. MSYS path conversion) returns a model reply, no command data
    assert parse_agy_quota({"status": "SUCCESS", "response": "It looks like you typed /quota"}) is None


def test_markdown_rows():
    text = render_gemini_markdown(parse_agy_quota(PAYLOAD, now=NOW))
    assert "| Gemini Models | 5-hour | 43.1% | 2h 17m |" in text
    assert "| Gemini Models | Weekly | 41.0% | 6d 16h |" in text
    assert "unavailable" in render_gemini_markdown({"error": "agy failed"})
