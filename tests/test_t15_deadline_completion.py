"""A source-specific extension must include both prior diagnostic costs."""
import pytest

from scripts.run_t15_deadline_completion import actual_prior_usage,CAPS


def test_extension_stays_within_approved_global_envelope():
    prior=actual_prior_usage()
    assert prior['responses']==1156
    assert prior['estimated_usd']==pytest.approx(1.0993587)
    assert prior['responses']+sum(n for c,n in CAPS.values())<=1800
    assert prior['estimated_usd']+sum(c for c,n in CAPS.values())<=5
