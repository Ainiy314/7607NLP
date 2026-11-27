"""Stop thresholds for observed usage at frozen configured, uncached prices.

One in-flight response may cross the threshold. This is not an invoice hard cap.
"""
import math
from pathlib import Path
from time import sleep

from harness.fact_index import atomic_json


class BudgetStop(RuntimeError):
    pass


class UsageBudget:
    def __init__(self, prices, limit=None, max_calls=None, path=None):
        if limit is not None and (not math.isfinite(limit) or limit <= 0):
            raise ValueError('budget-usd must be finite and positive')
        if max_calls is not None and (type(max_calls) is not int or max_calls < 1):
            raise ValueError('max-calls must be a positive integer')
        self.prices, self.limit, self.max_calls = prices, limit, max_calls
        self.path = Path(path) if path else None
        self.spent, self.calls, self.reason = 0.0, 0, None

    def check(self):
        if not self.reason and self.limit is not None and self.spent >= self.limit:
            self.reason = 'Observed uncached estimate reached budget-usd'
        if not self.reason and self.max_calls is not None and self.calls >= self.max_calls:
            self.reason = 'Observed response count reached max-calls'
        self.save()
        if self.reason:
            raise BudgetStop(self.reason)

    def before(self, model):
        self.check()
        rates = self.prices.get('models', {}).get(model, {}).get('peak')
        if not isinstance(rates, dict) or any(type(rates.get(k)) not in (int, float)
                or not math.isfinite(rates[k]) or rates[k] < 0
                for k in ('input_cache_miss', 'output')):
            self.reason = 'Missing/invalid peak price for requested model; call blocked'
            self.check()

    def observe(self, row):
        self.calls += 1
        try:
            rates = self.prices['models'][row['model']]['peak']
            for key in ('input', 'output'):
                if type(row[key]) is not int or row[key] < 0:
                    raise ValueError('Invalid observed usage')
            self.spent += (row['input'] * rates['input_cache_miss'] + row['output'] * rates['output']) / 1e6
        except (KeyError, TypeError, ValueError):
            self.reason = 'Observed usage cannot be priced; further calls blocked'
        self.save()

    def save(self):
        if self.path:
            status = dict(limit_usd=self.limit, max_calls=self.max_calls,
                observed_uncached_estimate_usd=self.spent, observed_responses=self.calls,
                stop_reason=self.reason, price_tier='configured peak, no cache discount',
                note='Stop threshold, not invoice hard cap. One in-flight response can cross it; '
                     'unreported provider usage cannot be reconstructed.')
            for attempt in range(6):
                try:
                    atomic_json(self.path, status)
                    return
                except PermissionError as exc:
                    if getattr(exc, 'winerror', None) not in {5, 32, 33} or attempt == 5:
                        raise
                    sleep(0.02 * 2 ** attempt)
