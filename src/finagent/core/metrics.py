from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Any, List, Tuple
from collections import defaultdict

from finagent.core.models import Transaction, Direction


@dataclass(frozen=True)
class MetricsResult:
    metrics: Dict[str, Any]


def compute_metrics(txs: list[Transaction]) -> MetricsResult:
    # totals
    total_in = 0.0
    total_out = 0.0

    by_category_out: Dict[str, float] = defaultdict(float)
    by_merchant_out: Dict[str, float] = defaultdict(float)

    for t in txs:
        if t.direction == Direction.credit:
            total_in += t.amount
        else:
            total_out += t.amount
            cat = (t.category or "other")
            by_category_out[cat] += t.amount

            # merchant: por enquanto usa description simplificada
            merch = (t.merchant or t.description or "unknown").strip()
            by_merchant_out[merch] += t.amount

    net = total_in - total_out

    top_categories = sorted(by_category_out.items(), key=lambda x: x[1], reverse=True)[:10]
    top_merchants = sorted(by_merchant_out.items(), key=lambda x: x[1], reverse=True)[:10]

    metrics = {
        "totals": {
            "income": round(total_in, 2),
            "expenses": round(total_out, 2),
            "net": round(net, 2),
        },
        "expenses_by_category": {k: round(v, 2) for k, v in sorted(by_category_out.items())},
        "top_categories": [{"category": k, "amount": round(v, 2)} for k, v in top_categories],
        "top_merchants": [{"merchant": k, "amount": round(v, 2)} for k, v in top_merchants],
    }
    return MetricsResult(metrics=metrics)
