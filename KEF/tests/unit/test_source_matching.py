from src.qa_evaluation_pipeline.source_matching import canonical_source_id, normalize_source_id


def test_redirect_aliases_canonicalize_to_db_urls() -> None:
    assert canonical_source_id("https://www.aircanada.com/healthandsafety") == normalize_source_id(
        "https://www.aircanada.com/ca/en/aco/home/plan/travel-requirements/travel-ready-hub.html"
    )
    assert canonical_source_id("https://www.aircanada.com/ca/en/aco/home/aeroplan/status/super-elite.html") == (
        normalize_source_id("https://www.aircanada.com/ca/en/aco/home/aeroplan/status/tiers.html")
    )
    assert canonical_source_id("https://www.aircanada.com/refundrequest/?lang=en-CA") == normalize_source_id(
        "https://www.aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html"
    )


def test_query_and_fragment_variants_normalize_without_aliases() -> None:
    assert normalize_source_id(
        "https://www.aircanada.com/ca/en/aco/home/aeroplan/credit-cards/td/personal.html?acid=abc#compare"
    ) == normalize_source_id("https://www.aircanada.com/ca/en/aco/home/aeroplan/credit-cards/td/personal.html")
