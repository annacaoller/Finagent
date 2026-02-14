from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
import re


@dataclass(frozen=True)
class RuleMatch:
    category: str
    confidence: float
    tags: list[str]
    method: str  # "merchant_map" | "regex" | "keyword" | "default"


class RulesEngine:
    """
    Deterministic rules-based categorizer.

    Precedence:
    1) merchant_map (exact / prefix match on normalized description/merchant)
    2) regex_rules (first match by order)
    3) keyword_rules (keyword in description)
    4) default
    """

    def __init__(
        self,
        merchant_map: dict,
        keyword_rules: dict,
        regex_rules: dict | None = None,
        default_category: str = "other",
        default_confidence: float = 0.4,
    ):
        if regex_rules is None:
            regex_rules = {}

        self.merchant_map: dict = merchant_map or {}
        self.default_category = default_category
        self.default_confidence = float(default_confidence)

        self.keyword_rules = {
            str(cat): [str(kw).lower() for kw in (kws or [])]
            for cat, kws in (keyword_rules or {}).items()
        }

        compiled: list[tuple[str, re.Pattern]] = []
        for cat, patterns in (regex_rules or {}).items():
            if not patterns:
                continue
            for p in patterns:
                compiled.append((str(cat), re.compile(str(p), flags=re.IGNORECASE)))
        self.regex_compiled = compiled

    @staticmethod
    def _norm(s: Optional[str]) -> str:
        return (s or "").strip().upper()

    def _merchant_map_lookup(self, key_norm: str) -> Optional[dict]:
        """
        Strategy:
        - exact match
        - prefix match: if key_norm startswith some merchant_map key (e.g. 'UBER TRIP' startswith 'UBER')
          Choose the LONGEST matching key to avoid collisions.
        """
        if not key_norm:
            return None

        # exact
        if key_norm in self.merchant_map:
            return self.merchant_map[key_norm]

        # prefix (longest key wins)
        best_key = None
        for k in self.merchant_map.keys():
            k_norm = self._norm(k)
            if k_norm and key_norm.startswith(k_norm):
                if best_key is None or len(k_norm) > len(best_key):
                    best_key = k_norm

        if best_key is None:
            return None

        # merchant_map keys might not be normalized; find the original key that matches best_key
        for orig_k, val in self.merchant_map.items():
            if self._norm(orig_k) == best_key:
                return val

        return None

    def classify(self, description: str, merchant: Optional[str] = None) -> RuleMatch:
        desc_raw = description or ""
        desc_lower = desc_raw.lower()

        merch_norm = self._norm(merchant)
        desc_norm = self._norm(description)

        # 1) merchant_map by merchant then description (exact/prefix)
        hit = self._merchant_map_lookup(merch_norm) or self._merchant_map_lookup(desc_norm)
        if hit is not None:
            return RuleMatch(
                category=str(hit.get("category", self.default_category)),
                confidence=float(hit.get("confidence", 0.95)),
                tags=[str(x) for x in (hit.get("tags") or [])],
                method="merchant_map",
            )

        # 2) regex
        for cat, pat in self.regex_compiled:
            if pat.search(desc_raw):
                return RuleMatch(
                    category=cat,
                    confidence=0.9,
                    tags=[f"regex:{pat.pattern}"],
                    method="regex",
                )

        # 3) keywords
        for cat, kws in self.keyword_rules.items():
            for kw in kws:
                if kw and kw in desc_lower:
                    return RuleMatch(
                        category=cat,
                        confidence=0.85,
                        tags=[f"keyword:{kw}"],
                        method="keyword",
                    )

        # 4) default
        return RuleMatch(
            category=self.default_category,
            confidence=self.default_confidence,
            tags=["default"],
            method="default",
        )
