from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from finagent.core.models import CategorizationMethod


@dataclass(frozen=True)
class RuleMatch:
    category: str
    confidence: float
    tags: list[str]
    method: CategorizationMethod


class RulesEngine:
    """
    Priority order:
      1) Merchant map (exact merchant if provided)
      2) Merchant map (inferred by substring match on description when merchant is None)
      3) Regex rules
      4) Keyword rules
      5) Defaults
    """

    def __init__(
        self,
        merchant_map: dict[str, Any],
        keyword_rules: dict[str, Any],
        regex_rules: list[dict[str, Any]] | None = None,
        default_category: str = "other",
        default_confidence: float = 0.40,
    ) -> None:
        self.default_category = str(default_category)
        self.default_confidence = float(default_confidence)

        # Normalize merchant_map to:
        #   { "NETFLIX": {"category": "...", "confidence": 0.95, "tags": [...] }, ... }
        norm_mmap: dict[str, dict[str, Any]] = {}
        for k, v in (merchant_map or {}).items():
            key = str(k).strip()
            if not key:
                continue
            if isinstance(v, dict):
                cat = str(v.get("category", self.default_category))
                conf = float(v.get("confidence", 0.95))
                tags = v.get("tags", [f"merchant_map:{key}"])
                if not isinstance(tags, list):
                    tags = [str(tags)]
                norm_mmap[key.upper()] = {
                    "category": cat,
                    "confidence": conf,
                    "tags": [str(t) for t in tags],
                }
            else:
                # allow YAML like: merchant_map: { NETFLIX: entertainment }
                norm_mmap[key.upper()] = {
                    "category": str(v),
                    "confidence": 0.95,
                    "tags": [f"merchant_map:{key.upper()}"],
                }
        self.merchant_map = norm_mmap

        # Normalize keyword rules to {cat: [kw1, kw2, ...]}
        norm_kw: dict[str, list[str]] = {}
        for cat, kws in (keyword_rules or {}).items():
            if kws is None:
                continue
            cat_s = str(cat)
            if isinstance(kws, (list, tuple)):
                norm_kw[cat_s] = [str(x).lower() for x in kws if str(x).strip()]
            else:
                norm_kw[cat_s] = [str(kws).lower()]
        self.keyword_rules = norm_kw

        # Compile regex rules.
        # Accept either:
        # - list of dicts: [{"pattern": "...", "category": "...", "confidence": 0.9, "tags": [...]}, ...]
        # - or None
        compiled: list[tuple[re.Pattern[str], str, float, list[str]]] = []
        for rr in (regex_rules or []):
            if not isinstance(rr, dict):
                continue
            pattern = rr.get("pattern")
            category = rr.get("category")
            if not pattern or not category:
                continue
            conf = float(rr.get("confidence", 0.90))
            tags = rr.get("tags", [f"regex:{category}"])
            if not isinstance(tags, list):
                tags = [str(tags)]
            compiled.append((re.compile(str(pattern)), str(category), conf, [str(t) for t in tags]))
        self.regex_rules = compiled

        # Precompute merchant keys for substring match (longest first)
        self._merchant_keys_desc = sorted(self.merchant_map.keys(), key=len, reverse=True)

    def _match_merchant_map(self, key_upper: str) -> RuleMatch | None:
        data = self.merchant_map.get(key_upper)
        if not data:
            return None
        return RuleMatch(
            category=str(data["category"]),
            confidence=float(data["confidence"]),
            tags=list(data["tags"]),
            method=CategorizationMethod.rule,
        )

    def _infer_merchant_from_description(self, description: str) -> str | None:
        desc = (description or "").upper()
        if not desc:
            return None
        for key in self._merchant_keys_desc:
            if key and key in desc:
                return key
        return None

    def classify(self, description: str, merchant: str | None) -> RuleMatch:
        desc = (description or "").strip()
        merchant_val = (merchant or "").strip()

        # 1) Merchant map (exact merchant if provided)
        if merchant_val:
            mm = self._match_merchant_map(merchant_val.upper())
            if mm:
                return mm

        # 2) Merchant map inferred from description when merchant is None/empty
        inferred = self._infer_merchant_from_description(desc)
        if inferred:
            mm = self._match_merchant_map(inferred)
            if mm:
                return mm

        # 3) Regex rules
        for rx, cat, conf, tags in self.regex_rules:
            if rx.search(desc):
                return RuleMatch(category=cat, confidence=conf, tags=tags, method=CategorizationMethod.rule)

        # 4) Keyword rules
        desc_l = desc.lower()
        for cat, kws in self.keyword_rules.items():
            for kw in kws:
                if kw and kw in desc_l:
                    return RuleMatch(
                        category=str(cat),
                        confidence=0.85,
                        tags=[f"keyword:{kw}"],
                        method=CategorizationMethod.rule,
                    )

        # 5) Default
        return RuleMatch(
            category=self.default_category,
            confidence=self.default_confidence,
            tags=["default"],
            method=CategorizationMethod.rule,
        )
