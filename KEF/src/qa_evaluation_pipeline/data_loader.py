#!/usr/bin/env python3
"""
QA Data Loader

Utilities for loading and processing Q&A pairs from the generated_qa directory.
Handles JSON file parsing, data validation, and batch processing.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

# Add project root to path for imports
# File is at src/qa_evaluation_pipeline/data_loader.py
# Need to go up 3 levels to reach project root
sys.path.append(str(Path(__file__).parent.parent.parent))

from src.qa_evaluation_pipeline.datasets import DATASET_SCHEMA_VERSION, dataset_to_qa_items
from src.utils.document_utils import get_document_metadata
from src.utils.models import QAPairModel

if TYPE_CHECKING:
    from src.job_platform.storage import StorageBackend

logger = logging.getLogger(__name__)


class QADataLoader:
    """
    Loads and processes Q&A data from JSON files in the generated_qa directory.

    Handles various Q&A file formats and provides utilities for batch processing
    and data validation.

    Supports an optional StorageBackend for file I/O abstraction.
    """

    def __init__(self, storage: StorageBackend | None = None) -> None:
        """Initialize the QA data loader.

        Args:
            storage: Optional StorageBackend for file I/O. If None, uses direct filesystem.
        """
        self._storage = storage

    def load_qa_data(
        self,
        qa_data_dir: str,
        max_files: int | None = None,
        file_pattern: str = "*_qa_pairs_*.json",
        doc_type: str = "",
        max_questions: int | None = None,
    ) -> list[dict]:
        """
        Load Q&A data from all JSON files in the specified directory.

        Args:
            qa_data_dir: Directory containing Q&A JSON files
            max_files: Maximum number of files to process (for testing)
            file_pattern: Glob pattern for Q&A files
            doc_type: Source document type.
            max_questions: Maximum number of questions to process.

        Returns:
            List of Q&A item dictionaries
        """
        if self._storage is not None:
            return self._load_qa_data_via_backend(
                qa_data_dir, max_files, doc_type=doc_type, max_questions=max_questions
            )

        qa_data_path = Path(qa_data_dir)

        if not qa_data_path.exists():
            logger.error(f"QA data directory does not exist: {qa_data_dir}")
            return []

        if qa_data_path.suffix == ".json" and qa_data_path.is_file():
            all_qa_items = self._load_dataset_or_single_file(qa_data_path, doc_type=doc_type)
            if max_questions:
                all_qa_items = all_qa_items[:max_questions]
                logger.info(f"Limited to {max_questions} questions from dataset file")
            return all_qa_items

        # Prefer deduplicated question bank when present
        dedup_bank = qa_data_path / "deduplicated_qa_bank.json"
        if dedup_bank.is_file():
            logger.info(f"Loading deduplicated question bank from {dedup_bank}")
            all_qa_items = self._load_deduplicated_bank(dedup_bank, doc_type)
            if max_questions:
                all_qa_items = all_qa_items[:max_questions]
                logger.info(f"Limited to {max_questions} questions from deduplicated bank")
            return all_qa_items

        # Find all Q&A files
        qa_files = list(qa_data_path.glob(file_pattern))

        if not qa_files:
            logger.warning(f"No Q&A files found in {qa_data_dir} with pattern {file_pattern}")
            return []

        # Limit files if specified
        if max_files:
            qa_files = qa_files[:max_files]
            logger.info(f"Limited to {max_files} files for processing")

        logger.info(f"Found {len(qa_files)} Q&A files to process")

        # Load data from all files
        all_qa_items = []

        for qa_file in qa_files:
            try:
                file_qa_items = self.load_single_file(qa_file, doc_type=doc_type)
                all_qa_items.extend(file_qa_items)
                logger.debug(f"Loaded {len(file_qa_items)} Q&A pairs from {qa_file.name}")

            except Exception as e:
                logger.error(f"Failed to load Q&A file {qa_file}: {e}")
                continue

        logger.info(f"Total Q&A pairs loaded: {len(all_qa_items)}")

        if max_questions:
            all_qa_items = all_qa_items[:max_questions]
            logger.info(f"Limited to {max_questions} questions total")

        return all_qa_items

    def _load_qa_data_via_backend(
        self,
        qa_data_dir: str,
        max_files: int | None = None,
        doc_type: str = "",
        max_questions: int | None = None,
    ) -> list[dict]:
        """Load Q&A data using the storage backend.

        Args:
            qa_data_dir: Prefix/directory within the backend.
            max_files: Maximum number of files to process.
            doc_type: Source document type.
            max_questions: Maximum number of questions to process.

        Returns:
            List of Q&A item dictionaries.
        """
        assert self._storage is not None
        if qa_data_dir.endswith(".json") and self._storage.file_exists(qa_data_dir):
            data = self._storage.read_json(qa_data_dir)
            if isinstance(data, dict) and data.get("schema_version") == DATASET_SCHEMA_VERSION:
                all_items = dataset_to_qa_items(data, qa_data_dir, doc_type=doc_type)
            else:
                document_id = self._extract_document_id(Path(qa_data_dir).name)
                all_items = self._parse_qa_structure(data, document_id, qa_data_dir, doc_type=doc_type)
            validated_items = [item for item in all_items if self._validate_qa_item(item)]
            if max_questions:
                validated_items = validated_items[:max_questions]
                logger.info(f"Limited to {max_questions} questions from dataset file")
            return validated_items

        # List QA JSON files via backend
        qa_file_paths = self._storage.list_files(qa_data_dir, extensions=[".json"])

        # Prefer deduplicated question bank when present
        dedup_paths = [f for f in qa_file_paths if Path(f).name == "deduplicated_qa_bank.json"]
        if dedup_paths:
            logger.info(f"Loading deduplicated question bank from {dedup_paths[0]}")
            data = self._storage.read_json(dedup_paths[0])
            all_items = self._load_deduplicated_bank_from_data(data, dedup_paths[0], doc_type)
            if max_questions:
                all_items = all_items[:max_questions]
                logger.info(f"Limited to {max_questions} questions from deduplicated bank")
            return all_items

        # Filter to only qa_pairs files
        qa_file_paths = [f for f in qa_file_paths if "_qa_pairs_" in f]

        if not qa_file_paths:
            logger.warning(f"No Q&A files found in {qa_data_dir}")
            return []

        if max_files:
            qa_file_paths = qa_file_paths[:max_files]

        logger.info(f"Found {len(qa_file_paths)} Q&A files to process")

        all_qa_items = []
        for file_path in qa_file_paths:
            try:
                data = self._storage.read_json(file_path)
                # Extract filename for document ID
                filename = Path(file_path).name
                document_id = self._extract_document_id(filename)
                file_qa_items = self._parse_qa_structure(data, document_id, file_path, doc_type=doc_type)

                validated_items = [item for item in file_qa_items if self._validate_qa_item(item)]
                if doc_type:
                    for item in validated_items:
                        item["document_type"] = doc_type
                all_qa_items.extend(validated_items)
                logger.debug(f"Loaded {len(validated_items)} Q&A pairs from {filename}")
            except Exception as e:
                logger.error(f"Failed to load Q&A file {file_path}: {e}")
                continue

        logger.info(f"Total Q&A pairs loaded: {len(all_qa_items)}")

        if max_questions:
            all_qa_items = all_qa_items[:max_questions]
            logger.info(f"Limited to {max_questions} questions total")

        return all_qa_items

    def _load_deduplicated_bank(self, bank_path: Path | str, doc_type: str = "") -> list[dict]:
        """Load Q&A pairs from a deduplicated question bank file.

        Args:
            bank_path: Path to the deduplicated_qa_bank.json file.
            doc_type: Source document type.

        Returns:
            List of Q&A item dictionaries.
        """
        try:
            if isinstance(bank_path, str):
                with open(bank_path, encoding="utf-8") as f:
                    data = json.load(f)
            else:
                with open(bank_path, encoding="utf-8") as f:
                    data = json.load(f)

            qa_pairs = data.get("qa_pairs", [])
            if not qa_pairs:
                logger.warning(f"Deduplicated bank at {bank_path} has no qa_pairs")
                return []

            all_items = []
            for i, pair in enumerate(qa_pairs):
                if not isinstance(pair, dict) or "question" not in pair or "answer" not in pair:
                    continue

                source_id = (
                    pair.get("source_document_id")
                    or pair.get("document_id")
                    or data.get("source_document_name")
                    or f"dedup_{i}"
                )
                document_id = str(source_id).removesuffix(".json")

                qa_item = {
                    "question_id": f"{document_id}_q{i + 1}",
                    "document_id": document_id,
                    "question": pair["question"].strip(),
                    "answer": pair["answer"].strip(),
                    "source_file": str(bank_path),
                    "question_number": i + 1,
                    "metadata": {},
                    "document_type": doc_type or data.get("doc_type", "air_canada"),
                    "cluster_id": pair.get("cluster_id"),
                    "cluster_topic": pair.get("cluster_topic"),
                }

                all_items.append(qa_item)

            logger.info(f"Loaded {len(all_items)} deduplicated Q&A pairs from {bank_path}")
            return all_items

        except Exception as e:
            logger.error(f"Failed to load deduplicated bank {bank_path}: {e}")
            return []

    def _load_deduplicated_bank_from_data(self, data: dict, file_path: str, doc_type: str = "") -> list[dict]:
        """Load deduplicated bank from already-parsed JSON data (storage backend)."""
        qa_pairs = data.get("qa_pairs", [])
        if not qa_pairs:
            logger.warning(f"Deduplicated bank at {file_path} has no qa_pairs")
            return []

        all_items = []
        effective_doc_type = doc_type or data.get("doc_type", "air_canada")
        for i, pair in enumerate(qa_pairs):
            if not isinstance(pair, dict) or "question" not in pair or "answer" not in pair:
                continue

            source_id = (
                pair.get("source_document_id")
                or pair.get("document_id")
                or data.get("source_document_name")
                or f"dedup_{i}"
            )
            document_id = str(source_id).removesuffix(".json")

            qa_item = {
                "question_id": f"{document_id}_q{i + 1}",
                "document_id": document_id,
                "question": pair["question"].strip(),
                "answer": pair["answer"].strip(),
                "source_file": file_path,
                "question_number": i + 1,
                "metadata": {},
                "document_type": effective_doc_type,
                "cluster_id": pair.get("cluster_id"),
                "cluster_topic": pair.get("cluster_topic"),
            }

            all_items.append(qa_item)

        logger.info(f"Loaded {len(all_items)} deduplicated Q&A pairs from {file_path}")
        return all_items

    def load_single_file(self, file_path: Path, doc_type: str = "") -> list[dict]:
        """
        Load Q&A data from a single JSON file.

        Args:
            file_path: Path to the Q&A JSON file
            doc_type: Source document type.

        Returns:
            List of Q&A item dictionaries from the file
        """
        try:
            with open(file_path, encoding="utf-8") as f:
                data = json.load(f)

            qa_items = self._load_dataset_or_single_file(file_path, data=data, doc_type=doc_type)

            # Validate Q&A items
            validated_items = []
            for item in qa_items:
                if self._validate_qa_item(item):
                    if doc_type:
                        item["document_type"] = doc_type
                    validated_items.append(item)
                else:
                    logger.warning(f"Invalid Q&A item in {file_path.name}: {item}")

            return validated_items

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in file {file_path}: {e}")
            return []

        except Exception as e:
            logger.error(f"Error loading file {file_path}: {e}")
            return []

    def _load_dataset_or_single_file(
        self,
        file_path: Path,
        data: Any | None = None,
        doc_type: str = "",
    ) -> list[dict]:
        """Load either a normalized evaluation dataset or a legacy QA JSON file."""
        if data is None:
            with open(file_path, encoding="utf-8") as f:
                data = json.load(f)

        if isinstance(data, dict) and data.get("schema_version") == DATASET_SCHEMA_VERSION:
            qa_items = dataset_to_qa_items(data, str(file_path), doc_type=doc_type)
        else:
            document_id = self._extract_document_id(file_path.name)
            qa_items = self._parse_qa_structure(data, document_id, str(file_path), doc_type=doc_type)

        return [item for item in qa_items if self._validate_qa_item(item)]

    def _extract_document_id(self, filename: str) -> str:
        """
        Extract document ID from Q&A filename.

        Expected formats:
          - {document_id}_qa_pairs_{timestamp}.json
          - {document_id}_{doc_name}_qa_pairs_{timestamp}.json

        Args:
            filename: Name of the Q&A file

        Returns:
            Extracted document ID
        """
        try:
            # Remove .json extension
            base_name = filename.replace(".json", "")

            # Find "_qa_pairs_" marker and take everything before it as the
            # raw prefix. The document ID is the first underscore-delimited
            # token of that prefix for generated files with appended labels.
            marker = "_qa_pairs_"
            idx = base_name.find(marker)
            if idx != -1:
                prefix = base_name[:idx]
                # If the prefix contains underscores (document name appended),
                # the document ID is the first token.
                return prefix.split("_")[0]

            # Fallback: first underscore-delimited token
            return base_name.split("_")[0]

        except Exception as e:
            logger.warning(f"Could not extract document ID from {filename}: {e}")
            return filename.replace(".json", "")

    def _parse_qa_structure(self, data: dict, document_id: str, file_path: str, doc_type: str = "") -> list[dict]:
        """
        Parse Q&A pairs from various possible JSON structures.

        Args:
            data: Loaded JSON data
            document_id: Document ID for the Q&A pairs
            file_path: Path to the source file

        Returns:
            List of parsed Q&A items
        """
        qa_items = []

        try:
            # Handle different possible structures

            # Structure 1: Direct list of Q&A pairs
            if isinstance(data, dict) and data.get("schema_version") == DATASET_SCHEMA_VERSION:
                qa_items.extend(dataset_to_qa_items(data, file_path, doc_type=doc_type))

            # Structure 1: Direct list of Q&A pairs
            elif isinstance(data, list):
                for i, item in enumerate(data):
                    qa_item = self._create_qa_item(item, document_id, i + 1, file_path, doc_type=doc_type)
                    if qa_item:
                        qa_items.append(qa_item)

            # Structure 2: Dictionary with 'qa_pairs' or 'final_qa_pairs' key
            elif isinstance(data, dict) and ("qa_pairs" in data or "final_qa_pairs" in data):
                # Prefer an explicit document ID from file data over filename extraction.
                effective_doc_id = (
                    data.get("document_id") or data.get("source_document_id") or data.get("chronicle_id") or document_id
                )
                pairs = data.get("qa_pairs") or data.get("final_qa_pairs")
                if isinstance(pairs, list):
                    for i, item in enumerate(pairs):
                        qa_item = self._create_qa_item(item, effective_doc_id, i + 1, file_path, doc_type=doc_type)
                        if qa_item:
                            qa_items.append(qa_item)

            # Structure 3: Dictionary with 'questions' and 'answers' keys
            elif isinstance(data, dict) and "questions" in data and "answers" in data:
                questions = data["questions"]
                answers = data["answers"]

                if isinstance(questions, list) and isinstance(answers, list):
                    for i, (question, answer) in enumerate(zip(questions, answers, strict=False)):
                        qa_item = self._create_qa_item(
                            {"question": question, "answer": answer}, document_id, i + 1, file_path, doc_type=doc_type
                        )
                        if qa_item:
                            qa_items.append(qa_item)

            # Structure 4: Dictionary with numbered question/answer pairs
            elif isinstance(data, dict):
                # Look for patterns like 'question_1', 'answer_1', etc.
                question_keys = [k for k in data.keys() if k.startswith("question")]
                answer_keys = [k for k in data.keys() if k.startswith("answer")]

                if question_keys and answer_keys:
                    # Sort keys to match questions with answers
                    question_keys.sort()
                    answer_keys.sort()

                    for i, (q_key, a_key) in enumerate(zip(question_keys, answer_keys, strict=False)):
                        qa_item = self._create_qa_item(
                            {"question": data[q_key], "answer": data[a_key]},
                            document_id,
                            i + 1,
                            file_path,
                            doc_type=doc_type,
                        )
                        if qa_item:
                            qa_items.append(qa_item)

                # Fallback: treat entire dict as single Q&A if it has question/answer
                elif "question" in data and "answer" in data:
                    qa_item = self._create_qa_item(data, document_id, 1, file_path, doc_type=doc_type)
                    if qa_item:
                        qa_items.append(qa_item)

            logger.debug(f"Parsed {len(qa_items)} Q&A pairs from structure")

        except Exception as e:
            logger.error(f"Error parsing Q&A structure: {e}")

        return qa_items

    def _create_qa_item(
        self,
        raw_item: dict,
        document_id: str,
        question_number: int,
        file_path: str,
        doc_type: str = "",
    ) -> dict | None:
        """
        Create a standardized Q&A item from raw data.

        Args:
            raw_item: Raw Q&A data from JSON
            document_id: Document ID
            question_number: Question number within the document
            file_path: Source file path

        Returns:
            Standardized Q&A item dictionary or None if invalid
        """
        try:
            try:
                # Use QAPairModel for validation of the incoming Q&A data
                qa_model = QAPairModel(**raw_item)
                question = qa_model.question
                answer = qa_model.answer
            except Exception as e:
                logger.warning(f"Pydantic validation failed for QA Pair {e}, extracting question and answer manually")

                # Extract question and answer with various possible key names
                question = self._extract_text_field(raw_item, ["question", "q", "query"]) or ""
                answer = self._extract_text_field(raw_item, ["answer", "a", "response"]) or ""

            if not question or not answer:
                logger.warning(f"Missing question or answer in item: {raw_item}")
                return None

            doc_metadata = get_document_metadata(document_id)

            # Create standardized item
            qa_item = {
                "question_id": f"{document_id}_q{question_number}",
                "document_id": document_id,
                "question": question.strip(),
                "answer": answer.strip(),
                "source_file": file_path,
                "question_number": question_number,
                "metadata": raw_item.get("metadata", {}),
                "document_type": doc_type or doc_metadata.get("document_type", "air_canada"),
                "document_id_metadata": doc_metadata.get("document_id", None),
            }

            return qa_item

        except Exception as e:
            logger.error(f"Error creating Q&A item: {e}")
            return None

    def _extract_text_field(self, data: dict, possible_keys: list[str]) -> str | None:
        """
        Extract text field from data using multiple possible key names.

        Args:
            data: Dictionary to search
            possible_keys: List of possible key names to try

        Returns:
            Extracted text or None if not found
        """
        for key in possible_keys:
            if key in data:
                value = data[key]
                if isinstance(value, str) and value.strip():
                    return value.strip()

        return None

    def _validate_qa_item(self, qa_item: dict) -> bool:
        """
        Validate that a Q&A item has all required fields.

        Args:
            qa_item: Q&A item to validate

        Returns:
            True if valid, False otherwise
        """
        required_fields = ["question_id", "document_id", "question", "answer"]

        for field in required_fields:
            if field not in qa_item:
                logger.warning(f"Missing required field '{field}' in Q&A item")
                return False

            if not qa_item[field] or (isinstance(qa_item[field], str) and not qa_item[field].strip()):
                logger.warning(f"Empty required field '{field}' in Q&A item")
                return False

        return True

    def get_data_statistics(self, qa_items: list[dict]) -> dict:
        """
        Get statistics about the loaded Q&A data.

        Args:
            qa_items: List of Q&A items

        Returns:
            Dictionary with data statistics
        """
        if not qa_items:
            return {
                "total_questions": 0,
                "unique_documents": 0,
                "avg_question_length": 0,
                "avg_answer_length": 0,
                "documents": [],
            }

        # Calculate statistics
        total_questions = len(qa_items)
        unique_documents = len(set(item["document_id"] for item in qa_items))

        question_lengths = [len(item["question"]) for item in qa_items]
        answer_lengths = [len(item["answer"]) for item in qa_items]

        avg_question_length = sum(question_lengths) / len(question_lengths)
        avg_answer_length = sum(answer_lengths) / len(answer_lengths)

        # Document breakdown
        doc_counts: dict[str, int] = {}
        for item in qa_items:
            doc_id = item["document_id"]
            doc_counts[doc_id] = doc_counts.get(doc_id, 0) + 1

        documents: list[dict[str, Any]] = [
            {"document_id": doc_id, "question_count": count} for doc_id, count in doc_counts.items()
        ]
        documents.sort(key=lambda x: int(x["question_count"]), reverse=True)

        return {
            "total_questions": total_questions,
            "unique_documents": unique_documents,
            "avg_question_length": round(avg_question_length, 1),
            "avg_answer_length": round(avg_answer_length, 1),
            "min_question_length": min(question_lengths),
            "max_question_length": max(question_lengths),
            "min_answer_length": min(answer_lengths),
            "max_answer_length": max(answer_lengths),
            "documents": documents[:10],  # Top 10 documents by question count
        }


# Example usage and testing
def test_qa_data_loader():
    """Test the QA data loader with sample data."""
    loader = QADataLoader()

    # Test with actual data directory
    qa_data_dir = "data/generated_qa"

    print("Testing QA Data Loader:")
    print("=" * 50)

    # Load data
    qa_items = loader.load_qa_data(qa_data_dir, max_files=3)

    print(f"Loaded {len(qa_items)} Q&A pairs")

    if qa_items:
        # Show sample items
        print("\nSample Q&A Items:")
        for i, item in enumerate(qa_items[:3]):
            print(f"\nItem {i + 1}:")
            print(f"  Question ID: {item['question_id']}")
            print(f"  Document ID: {item['document_id']}")
            print(f"  Question: {item['question'][:100]}...")
            print(f"  Answer: {item['answer'][:100]}...")

        # Get statistics
        stats = loader.get_data_statistics(qa_items)
        print("\nData Statistics:")
        for key, value in stats.items():
            if key != "documents":
                print(f"  {key}: {value}")

        print("\nTop Documents by Question Count:")
        for doc in stats["documents"][:5]:
            print(f"  {doc['document_id']}: {doc['question_count']} questions")


if __name__ == "__main__":
    test_qa_data_loader()
