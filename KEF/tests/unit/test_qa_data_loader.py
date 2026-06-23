import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch

import pytest

# Mock problematic modules to avoid ImportError during package initialization.
# The __init__.py imports heavy modules (numpy, scipy, etc.) that we don't need.
# We must save and restore ALL mocked entries so later tests get real modules.
_mock_names = [
    "numpy",
    "pandas",
    "scipy",
    "scipy.stats",
    "src.qa_evaluation_pipeline.semantic_evaluator",
    "src.qa_evaluation_pipeline.llm_judge",
    "src.qa_evaluation_pipeline.evaluation_orchestrator",
    "src.qa_evaluation_pipeline.composite_scorer",
    "src.qa_evaluation_pipeline.retrieval_metrics",
    "src.qa_evaluation_pipeline.results_storage",
]
_saved = {m: sys.modules.get(m) for m in _mock_names}
for _m in _mock_names:
    sys.modules[_m] = MagicMock()

from src.qa_evaluation_pipeline.data_loader import QADataLoader, test_qa_data_loader

# Restore all mocked modules so subsequent test files get the real implementations
for _m, _orig in _saved.items():
    if _orig is None:
        sys.modules.pop(_m, None)
    else:
        sys.modules[_m] = _orig


@pytest.fixture
def loader():
    return QADataLoader()


def test_qa_data_loader_all_methods(loader):
    # 1. Test _extract_text_field
    assert loader._extract_text_field({"q": "test"}, ["q"]) == "test"
    assert loader._extract_text_field({"q": 123}, ["q"]) is None
    assert loader._extract_text_field({}, ["q"]) is None

    # 2. Test _validate_qa_item
    valid_item = {"question_id": "i", "document_id": "d", "question": "q", "answer": "a"}
    assert loader._validate_qa_item(valid_item) is True
    assert loader._validate_qa_item({"question_id": ""}) is False
    assert loader._validate_qa_item({}) is False

    # 3. Test _create_qa_item
    assert loader._create_qa_item({"q": "q", "a": "a"}, "doc", 1, "path")["question"] == "q"
    assert loader._create_qa_item({}, "doc", 1, "path") is None
    with patch.object(loader, "_extract_text_field", side_effect=Exception):
        assert loader._create_qa_item({"q": "q", "a": "a"}, "doc", 1, "path") is None

    # 4. Test _extract_document_id
    assert loader._extract_document_id("doc_qa_pairs_time.json") == "doc"
    assert loader._extract_document_id("other.json") == "other"

    # To trigger the exception block (lines 144-146)
    # We need something that has .replace but fails later in the try block
    class BadStr(str):
        def split(self, *args, **kwargs):
            raise Exception("Triggered")

    assert loader._extract_document_id(BadStr("test.json")) == "test"

    # 5. Test _parse_qa_structure
    # Structure 1: List
    assert len(loader._parse_qa_structure([{"q": "q", "a": "a"}], "d", "p")) == 1
    # Structure 2: qa_pairs
    assert len(loader._parse_qa_structure({"qa_pairs": [{"q": "q", "a": "a"}]}, "d", "p")) == 1
    assert len(loader._parse_qa_structure({"qa_pairs": "not a list"}, "d", "p")) == 0
    # Structure 3: questions/answers
    assert len(loader._parse_qa_structure({"questions": ["q"], "answers": ["a"]}, "d", "p")) == 1
    assert len(loader._parse_qa_structure({"questions": "not a list", "answers": []}, "d", "p")) == 0
    # Structure 4: numbered
    assert len(loader._parse_qa_structure({"question_1": "q", "answer_1": "a"}, "d", "p")) == 1
    # Fallback (within Structure 4 block)
    assert len(loader._parse_qa_structure({"question": "q", "answer": "a"}, "d", "p")) == 1
    # Exception
    with patch.object(loader, "_create_qa_item", side_effect=Exception):
        assert loader._parse_qa_structure([{"q": "q"}], "d", "p") == []


def test_load_single_file(loader):
    # Success with 1 valid and 1 invalid item to cover line 108
    data = [
        {"question": "q1", "answer": "a1"},
        {"question": "q2"},  # invalid
    ]
    with patch("builtins.open", mock_open(read_data=json.dumps(data))):
        assert len(loader.load_single_file(Path("test_qa_pairs_1.json"))) == 1

    # JSON Error
    with patch("builtins.open", mock_open(read_data="!")):
        assert loader.load_single_file(Path("test.json")) == []

    # Other Error
    with patch("builtins.open", side_effect=Exception):
        assert loader.load_single_file(Path("test.json")) == []


def test_load_qa_data(loader):
    with patch("src.qa_evaluation_pipeline.data_loader.Path") as mock_path:
        mock_path.return_value.exists.return_value = True
        mock_path.return_value.glob.return_value = [Path("f1_qa_pairs_1.json")]
        # Ensure dedup bank check returns False so normal path is used
        mock_path.return_value.__truediv__ = MagicMock(return_value=MagicMock(is_file=MagicMock(return_value=False)))

        with patch.object(loader, "load_single_file") as mock_load:
            # Success path
            mock_load.return_value = [{"question_id": "1", "question": "q", "answer": "a", "document_id": "d"}]
            assert len(loader.load_qa_data("dir", max_files=1)) == 1

            # Load error path
            mock_load.side_effect = Exception
            assert loader.load_qa_data("dir") == []

    # Path not exists
    with patch("src.qa_evaluation_pipeline.data_loader.Path") as mock_path:
        mock_path.return_value.exists.return_value = False
        assert loader.load_qa_data("dir") == []

    # No files found
    with patch("src.qa_evaluation_pipeline.data_loader.Path") as mock_path:
        mock_path.return_value.exists.return_value = True
        mock_path.return_value.__truediv__ = MagicMock(return_value=MagicMock(is_file=MagicMock(return_value=False)))
        mock_path.return_value.glob.return_value = []
        assert loader.load_qa_data("dir") == []


def test_get_data_statistics(loader):
    assert loader.get_data_statistics([])["total_questions"] == 0
    items = [{"document_id": "d", "question": "q", "answer": "a"}]
    stats = loader.get_data_statistics(items)
    assert stats["total_questions"] == 1
    assert stats["unique_documents"] == 1


import runpy


def test_internal_test_function():
    # To cover the test_qa_data_loader function in the module
    with patch("src.qa_evaluation_pipeline.data_loader.QADataLoader.load_qa_data") as mock_load:
        mock_load.return_value = [{"question_id": "1", "document_id": "d", "question": "q", "answer": "a"}]
        test_qa_data_loader()


def test_main_block():
    # To cover the 'if __name__ == "__main__":' block
    with patch("src.qa_evaluation_pipeline.data_loader.test_qa_data_loader"):
        runpy.run_path("src/qa_evaluation_pipeline/data_loader.py", run_name="__main__")
