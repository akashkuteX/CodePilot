from types import SimpleNamespace

from backend.app.evaluation.hybrid_runner import compare_hits


def metric(case_id, hit):
    return SimpleNamespace(
        case_id=case_id,
        hit=hit
    )


def test_recovered_queries():

    semantic = [metric("001", 0)]
    hybrid = [metric("001", 1)]

    result = compare_hits(semantic, hybrid)

    assert result["recovered"] == ["001"]
    assert result["regressed"] == []


def test_regressed_queries():

    semantic = [metric("001", 1)]
    hybrid = [metric("001", 0)]

    result = compare_hits(semantic, hybrid)

    assert result["regressed"] == ["001"]
    assert result["recovered"] == []


def test_both_modes_succeed():

    semantic = [metric("001", 1)]
    hybrid = [metric("001", 1)]

    result = compare_hits(semantic, hybrid)

    assert result["both_hit"] == ["001"]
    assert result["recovered"] == []
    assert result["regressed"] == []


def test_both_modes_fail():

    semantic = [metric("001", 0)]
    hybrid = [metric("001", 0)]

    result = compare_hits(semantic, hybrid)

    assert result == {
        "recovered": [],
        "regressed": [],
        "both_hit": []
    }


def test_mixed_results():

    semantic = [
        metric("001", 1),
        metric("002", 0),
        metric("003", 1)
    ]

    hybrid = [
        metric("001", 0),
        metric("002", 1),
        metric("003", 1)
    ]

    result = compare_hits(semantic, hybrid)

    assert result["recovered"] == ["002"]
    assert result["regressed"] == ["001"]
    assert result["both_hit"] == ["003"]