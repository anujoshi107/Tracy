from app.evaluation.evaluator import reciprocal_rank


def test_reciprocal_rank():
    assert reciprocal_rank(["a.log", "b.log", "c.log"], ["b.log"]) == 0.5
    assert reciprocal_rank(["a.log"], ["missing.log"]) == 0.0
