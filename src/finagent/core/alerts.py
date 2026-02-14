from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Any, List, Tuple
from collections import defaultdict
from statistics import median

from finagent.core.models import Transaction, Alert, AlertSeverity, AlertType, Direction


@dataclass(frozen=True)
class AlertsResult:
    alerts: list[Alert]


def detect_spike_alerts(txs: list[Transaction]) -> list[Alert]:
    """
    Heurística simples:
    - agrupa gastos por categoria
    - considera spike se o maior gasto individual for > 3x a mediana dos gastos daquela categoria
    - mínimo: pelo menos 4 gastos na categoria para evitar falso positivo
    """
    by_cat_amounts: Dict[str, list[float]] = defaultdict(list)
    by_cat_txs: Dict[str, list[Transaction]] = defaultdict(list)

    for t in txs:
        if t.direction != Direction.debit:
            continue
        cat = t.category or "other"
        by_cat_amounts[cat].append(float(t.amount))
        by_cat_txs[cat].append(t)

    alerts: list[Alert] = []
    for cat, amounts in by_cat_amounts.items():
        if len(amounts) < 4:
            continue
        m = median(amounts)
        if m <= 0:
            continue
        max_amt = max(amounts)
        if max_amt > 3.0 * m:
            # pega transação correspondente
            spike_tx = max(by_cat_txs[cat], key=lambda x: x.amount)
            alerts.append(
                Alert(
                    type=AlertType.spike,
                    severity=AlertSeverity.medium,
                    message=f"Possible spending spike in '{cat}': {spike_tx.amount:.2f}",
                    evidence={
                        "category": cat,
                        "median": round(m, 2),
                        "spike_amount": round(spike_tx.amount, 2),
                        "tx_id": spike_tx.id,
                        "description": spike_tx.description,
                    },
                )
            )

    return alerts


def detect_budget_alerts(txs: list[Transaction], monthly_budgets: Dict[str, float]) -> list[Alert]:
    """
    MVP: compara o total gasto por categoria (no dataset inteiro) com o budget mensal.
    (Depois a gente segmenta por mês/competência.)
    """
    spent: Dict[str, float] = defaultdict(float)
    for t in txs:
        if t.direction == Direction.debit:
            spent[t.category or "other"] += float(t.amount)

    alerts: list[Alert] = []
    for cat, budget in monthly_budgets.items():
        s = spent.get(cat, 0.0)
        if budget > 0 and s > budget:
            over = s - budget
            sev = AlertSeverity.high if s > 1.3 * budget else AlertSeverity.medium
            alerts.append(
                Alert(
                    type=AlertType.budget_exceeded,
                    severity=sev,
                    message=f"Budget exceeded for '{cat}': spent {s:.2f} vs budget {budget:.2f}",
                    evidence={"category": cat, "spent": round(s, 2), "budget": float(budget), "over_by": round(over, 2)},
                )
            )
    return alerts


def detect_duplicate_subscription_alerts(txs: list[Transaction]) -> list[Alert]:
    """
    Heurística simples:
    - procura gastos com descrição contendo palavras de assinatura
    - agrupa por "merchant keyword" e alerta se houver >1
    """
    subs_keywords = ["netflix", "spotify", "prime", "hbo", "disney", "subscription", "assinatura"]
    hits: Dict[str, list[Transaction]] = defaultdict(list)

    for t in txs:
        if t.direction != Direction.debit:
            continue
        d = (t.description or "").lower()
        if any(k in d for k in subs_keywords):
            # chave simplificada: primeira keyword encontrada
            key = next((k for k in subs_keywords if k in d), "subscription")
            hits[key].append(t)

    alerts: list[Alert] = []
    for key, items in hits.items():
        if len(items) >= 2:
            alerts.append(
                Alert(
                    type=AlertType.duplicate_subscription,
                    severity=AlertSeverity.low,
                    message=f"Possible duplicate subscriptions detected for '{key}' ({len(items)} charges).",
                    evidence={"key": key, "count": len(items), "tx_ids": [t.id for t in items]},
                )
            )
    return alerts


def build_alerts(txs: list[Transaction], monthly_budgets: Dict[str, float]) -> AlertsResult:
    alerts: list[Alert] = []
    alerts.extend(detect_spike_alerts(txs))
    alerts.extend(detect_budget_alerts(txs, monthly_budgets))
    alerts.extend(detect_duplicate_subscription_alerts(txs))
    return AlertsResult(alerts=alerts)
