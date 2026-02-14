from __future__ import annotations

from pathlib import Path
from typing import Any

from finagent.core.models import (
    Transaction,
    CategorizationStats,
    CategorizationMethod,
)
from finagent.core.rules import RulesEngine
from finagent.config import load_yaml


def _coerce_regex_rules(regex_rules: Any) -> dict[str, list[str]]:
    if regex_rules is None:
        return {}

    if isinstance(regex_rules, dict):
        out: dict[str, list[str]] = {}
        for cat, patterns in regex_rules.items():
            if patterns is None:
                continue
            if isinstance(patterns, list):
                out[str(cat)] = [str(p) for p in patterns]
            else:
                out[str(cat)] = [str(patterns)]
        return out

    if isinstance(regex_rules, list):
        out: dict[str, list[str]] = {}
        for item in regex_rules:
            if not isinstance(item, dict):
                continue
            cat = item.get("category")
            pat = item.get("pattern")
            if not cat or not pat:
                continue
            out.setdefault(str(cat), []).append(str(pat))
        return out

    return {}


def load_rules_engine(configs_dir: Path, mode: str) -> RulesEngine:
    rules_path = configs_dir / f"rules.{mode}.yaml"
    data = load_yaml(rules_path)

    merchant_map = data.get("merchant_map", {}) or {}
    keyword_rules = data.get("keyword_rules", {}) or {}
    regex_rules_raw = data.get("regex_rules", None)

    # Normalize merchant_map into dict-of-dicts
    mm_norm: dict[str, dict] = {}
    for k, v in (merchant_map or {}).items():
        kk = str(k)
        if isinstance(v, dict):
            mm_norm[kk] = {
                "category": str(v.get("category", "other")),
                "confidence": float(v.get("confidence", 0.95)),
                "tags": [str(x) for x in (v.get("tags") or [f"merchant_map:{kk}"])],
            }
        else:
            mm_norm[kk] = {
                "category": str(v),
                "confidence": 0.95,
                "tags": [f"merchant_map:{kk}"],
            }

    regex_rules = _coerce_regex_rules(regex_rules_raw)

    defaults = data.get("defaults", {}) or {}
    default_category = str(defaults.get("category", "other"))
    default_confidence = float(defaults.get("confidence", 0.4))

    return RulesEngine(
        merchant_map=mm_norm,
        keyword_rules=keyword_rules,
        regex_rules=regex_rules,
        default_category=default_category,
        default_confidence=default_confidence,
    )


def categorize_transactions(
    txs: list[Transaction],
    engine: RulesEngine,
) -> tuple[list[Transaction], CategorizationStats]:
    enriched: list[Transaction] = []
    rule_count = 0

    for t in txs:
        m = engine.classify(description=t.description or "", merchant=t.merchant)

        t2 = t.model_copy(deep=True)
        t2.category = m.category
        t2.confidence = float(m.confidence)

        # ✅ typed: use Enum
        t2.categorization_method = CategorizationMethod.rule

        t2.tags = list(dict.fromkeys((t2.tags or []) + (m.tags or [])))
        enriched.append(t2)

        if m.method != "default":
            rule_count += 1

    avg_conf = round(sum((t.confidence or 0.0) for t in enriched) / max(len(enriched), 1), 6)

    stats = CategorizationStats(
        rule_count=rule_count,
        llm_count=0,
        avg_confidence=avg_conf,
    )
    return enriched, stats
