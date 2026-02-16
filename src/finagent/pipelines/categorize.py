from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Tuple, cast

import yaml

from finagent.core.models import Transaction
from finagent.core.rules import RulesEngine


@dataclass(frozen=True)
class CategorizationStats:
    rule_count: int
    llm_count: int
    avg_confidence: float | None


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def load_rules_engine(configs_dir: Path, mode: str) -> RulesEngine:
    rules_path = configs_dir / f"rules.{mode}.yaml"
    data = _load_yaml(rules_path)

    merchant_map = data.get("merchant_map") or {}
    keyword_rules = data.get("keyword_rules") or {}

    # IMPORTANT: regex_rules no seu RulesEngine está tipado como list[dict] | None
    # e seus YAMLs atuais (pelo traceback que você mandou) usam lista de dicts.
    raw_regex = data.get("regex_rules") or []

    regex_rules: list[dict[str, Any]]
    if isinstance(raw_regex, list):
        regex_rules = [r for r in raw_regex if isinstance(r, dict)]
    elif isinstance(raw_regex, dict):
        # Se alguém colocar formato antigo (dict), tenta converter para lista.
        # Ex: {"transport": [{"pattern": "...", "confidence": 0.9}], ...}
        converted: list[dict[str, Any]] = []
        for cat, patterns in raw_regex.items():
            if isinstance(patterns, list):
                for p in patterns:
                    if isinstance(p, dict):
                        item = dict(p)
                        item.setdefault("category", str(cat))
                        converted.append(item)
        regex_rules = converted
    else:
        regex_rules = []

    defaults = data.get("defaults") or {}
    default_category = str(defaults.get("category", "other"))
    default_confidence = float(defaults.get("confidence", 0.4))

    return RulesEngine(
        merchant_map=cast(dict[str, Any], merchant_map),
        keyword_rules=cast(dict[str, Any], keyword_rules),
        regex_rules=regex_rules,
        default_category=default_category,
        default_confidence=default_confidence,
    )


def categorize_transactions(
    txs: list[Transaction],
    engine: RulesEngine,
) -> Tuple[list[Transaction], CategorizationStats]:
    enriched: list[Transaction] = []
    confidences: list[float] = []
    rule_count = 0

    for t in txs:
        match = engine.classify(description=t.description, merchant=t.merchant)

        t2 = t.model_copy(deep=True)
        t2.category = match.category
        t2.confidence = match.confidence
        t2.categorization_method = match.method
        t2.tags = list(set((t2.tags or []) + (match.tags or [])))

        enriched.append(t2)
        rule_count += 1
        if match.confidence is not None:
            confidences.append(float(match.confidence))

    avg_conf = (sum(confidences) / len(confidences)) if confidences else None
    stats = CategorizationStats(rule_count=rule_count, llm_count=0, avg_confidence=avg_conf)
    return enriched, stats
