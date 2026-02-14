from datetime import date

from finagent.core.models import Transaction, Direction, CategorizationMethod
from finagent.core.rules import RulesEngine
from finagent.pipelines.categorize import categorize_transactions


def test_categorize_transactions_applies_category_and_tags():
    txs = [
        Transaction(
            id="1",
            posted_date=date(2026, 1, 1),
            description="NETFLIX",
            amount=39.90,
            direction=Direction.debit,
            currency="BRL",
            tags=[],
        )
    ]

    engine = RulesEngine(
        merchant_map={"NETFLIX": {"category": "entertainment", "confidence": 0.95, "tags": ["merchant_map:NETFLIX"]}},
        keyword_rules={},
        regex_rules={},
        default_category="other",
        default_confidence=0.40,
    )

    enriched, stats = categorize_transactions(txs, engine)

    assert len(enriched) == 1
    assert enriched[0].category == "entertainment"
    assert enriched[0].confidence == 0.95
    assert "merchant_map:NETFLIX" in (enriched[0].tags or [])
    assert enriched[0].categorization_method == CategorizationMethod.rule
    assert stats.rule_count == 1
