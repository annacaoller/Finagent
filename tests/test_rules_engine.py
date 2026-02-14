from pathlib import Path

from finagent.core.rules import RulesEngine


def test_rules_engine_keyword_and_merchant_map():
    engine = RulesEngine(
        merchant_map={
            "NETFLIX": {"category": "entertainment", "confidence": 0.95, "tags": ["merchant_map:NETFLIX"]},
            "UBER": {"category": "transport", "confidence": 0.95, "tags": ["merchant_map:UBER"]},
        },
        keyword_rules={
            "transport": ["uber", "99"],  # "99" pode vir do YAML como str
            "groceries": ["mercado", "supermercado"],
        },
        default_category="other",
        default_confidence=0.40,
    )

    r1 = engine.classify(description="NETFLIX", merchant=None)
    assert r1.category == "entertainment"
    assert r1.confidence == 0.95
    assert "merchant_map:NETFLIX" in r1.tags

    r2 = engine.classify(description="UBER TRIP", merchant=None)
    assert r2.category == "transport"
    assert r2.confidence == 0.95

    r3 = engine.classify(description="CORRIDA 99", merchant=None)
    assert r3.category == "transport"

    r4 = engine.classify(description="PADARIA", merchant=None)
    assert r4.category == "other"
    assert r4.confidence == 0.40
