import pytest

from application.timing import RunTimer, bind, record_llm, stage, summarize
from contracts.v1 import RunTimingsOut
from domain.models import GenerationResult


def _result(**kw):
    base = dict(text="", model="m", prompt_tokens=100, completion_tokens=50, finish_reason="stop", duration_ms=2000)
    return GenerationResult(**{**base, **kw})


def test_stages_accumulate_in_pipeline_order_and_match_contract():
    timer = RunTimer()
    with bind(timer):
        with stage("llm_generate"):
            pass
        for _ in range(2):
            with stage("vector_search"):
                pass
        record_llm("generate", _result(load_ms=10, prompt_eval_ms=500, eval_ms=1000))
    snap = timer.snapshot()
    assert [s["stage"] for s in snap["stages"]] == ["vector_search", "llm_generate"]
    assert snap["stages"][0]["calls"] == 2
    assert snap["llm_calls"][0]["tokens_per_second"] == 50.0
    RunTimingsOut.model_validate(snap)  # persisted shape is exactly the public contract


def test_stage_is_recorded_even_when_the_step_fails():
    timer = RunTimer()
    with bind(timer), pytest.raises(TimeoutError), stage("llm_generate"):
        raise TimeoutError
    assert [s["stage"] for s in timer.snapshot()["stages"]] == ["llm_generate"]


def test_unbound_recording_is_a_noop():
    with stage("vector_search"):
        pass
    record_llm("generate", _result())  # no timer bound: nothing to record, nothing raised


def test_summarize_percentiles_and_share():
    runs = [
        {"total_ms": 1000, "stages": [{"stage": "llm_generate", "ms": 800, "calls": 1}]},
        {"total_ms": 3000, "stages": [{"stage": "llm_generate", "ms": 2000, "calls": 1}]},
    ]
    out = summarize(runs)
    assert out["total"]["n"] == 2 and out["total"]["max_ms"] == 3000
    (gen,) = out["stages"]
    assert gen["p50_ms"] == 2000 and gen["share"] == 0.7
