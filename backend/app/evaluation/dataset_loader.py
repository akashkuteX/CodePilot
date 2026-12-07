import json
from pathlib import Path

from backend.app.evaluation.models import EvaluationCase
from backend.app.storage.database import get_connection


DEFAULT_DATASET = Path(__file__).with_name("dataset.json")


def load_dataset(
    path: Path = DEFAULT_DATASET
) -> list[EvaluationCase]:
    # Load and validate evaluation cases
    with open(path, encoding="utf-8-sig") as file:
        data = json.load(file)

    cases = [
        EvaluationCase.model_validate(item)
        for item in data
    ]

    # Reject empty datasets
    if not cases:
        raise ValueError("Evaluation dataset is empty.")

    # Reject duplicate evaluation IDs
    ids = [case.id for case in cases]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate evaluation IDs.")

    return cases


def validate_index(
    cases: list[EvaluationCase]
) -> list[dict]:
    # Load indexed chunk identities
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT file_path, symbol_name FROM code_chunks"
            )
            indexed_chunks = set(cursor.fetchall())

    missing = []

    # Identify missing ground truth references
    for case in cases:
        for chunk in case.relevant_chunks:
            identity = (
                chunk.file_path,
                chunk.symbol_name
            )

            if identity not in indexed_chunks:
                missing.append({
                    "case_id": case.id,
                    "file_path": chunk.file_path,
                    "symbol_name": chunk.symbol_name
                })

    return missing