import csv

from src.qa_evaluation_pipeline.datasets import (
    DATASET_SCHEMA_VERSION,
    dataset_storage_path,
    extract_question,
    extract_source_url,
    import_product_team_csv,
)


def test_extract_question_from_product_prompt():
    text = "Ask this exact question:\n<question>\nWhere does my refund go?\n</question>"
    assert extract_question(text) == "Where does my refund go?"


def test_extract_source_url_from_scenario_name():
    scenario = "AC-RAG-0004_booking_factual_https://www.aircanada.com/ca/en/aco/home/refunds.html"
    assert extract_source_url(scenario) == "https://www.aircanada.com/ca/en/aco/home/refunds.html"


def test_dataset_storage_path_normalizes_inputs():
    assert dataset_storage_path("manual_curated", "FAQ Silver Set.json") == (
        "evaluation_sets/manual_curated/faq_silver_set.json"
    )
    assert dataset_storage_path("mixed", "Combined Baseline") == "evaluation_sets/mixed/combined_baseline.json"


def test_import_product_team_csv_maps_rows_and_skips_invalid(tmp_path):
    source = tmp_path / "questions.csv"
    columns = [
        "scenario_name",
        "user_intention",
        "expected_outcome",
        "persona",
        "simulation_model",
        "verbosity",
        "session_id",
        "diversity_seed_phrase",
        "is_chat_seed_diverged",
        "FAQ Judge: Answer - v1",
        "FAQ Judge: Answer - v1 - rationale",
    ]
    with source.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerow(
            {
                "scenario_name": "AC-RAG-1_https://www.aircanada.com/ca/en/aco/home/plan/baggage/checked.html",
                "user_intention": "<question>What is checked baggage?</question>",
                "expected_outcome": "Checked baggage information depends on itinerary.",
                "persona": "traveller",
                "simulation_model": "test-model",
                "verbosity": "short",
                "session_id": "session-1",
                "diversity_seed_phrase": "bags",
                "is_chat_seed_diverged": "false",
                "FAQ Judge: Answer - v1": "3.0",
                "FAQ Judge: Answer - v1 - rationale": "good",
            }
        )
        writer.writerow(
            {
                "scenario_name": "AC-RAG-2",
                "user_intention": "missing tags",
                "expected_outcome": "This row should be skipped.",
            }
        )

    artifact = import_product_team_csv(
        source,
        dataset_source="manual_curated",
        dataset_id="FAQ Silver Set",
        doc_type="air_canada",
    )

    assert artifact["schema_version"] == DATASET_SCHEMA_VERSION
    assert artifact["dataset_id"] == "faq_silver_set"
    assert artifact["question_count"] == 1
    assert artifact["skipped_count"] == 1
    row = artifact["items"][0]
    assert row["question"] == "What is checked baggage?"
    assert row["answer"] == "Checked baggage information depends on itinerary."
    assert row["document_id"] == "checked"
    assert row["expected_sources"] == ["https://www.aircanada.com/ca/en/aco/home/plan/baggage/checked.html"]
    assert row["provenance"] == {
        "dataset_source": "manual_curated",
        "dataset_id": "faq_silver_set",
        "source_row_number": 2,
        "source_file": str(source),
    }
    assert row["metadata"]["source_row_number"] == 2
    assert row["metadata"]["judge_scores"]["FAQ Judge: Answer - v1"] == "3.0"
    assert row["metadata"]["judge_rationales"]["FAQ Judge: Answer - v1"] == "good"
