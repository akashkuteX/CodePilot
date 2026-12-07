from pydantic import BaseModel, ConfigDict, Field, model_validator


class RelevantChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_path: str = Field(min_length=1)
    symbol_name: str = Field(min_length=1)


class EvaluationCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    query: str = Field(min_length=1)
    relevant_chunks: list[RelevantChunk]
    expected_facts: list[str]
    answerable: bool = True

    @model_validator(mode="after")
    def validate_ground_truth(self):
        # Answerable queries require reference evidence
        if self.answerable:
            if not self.relevant_chunks:
                raise ValueError("Relevant chunks are required.")

            if not self.expected_facts:
                raise ValueError("Expected facts are required.")

        # Prevent duplicate ground truth chunks
        identities = {
            (chunk.file_path, chunk.symbol_name)
            for chunk in self.relevant_chunks
        }

        if len(identities) != len(self.relevant_chunks):
            raise ValueError("Duplicate relevant chunks.")

        return self

class RetrievalMetrics(BaseModel):
    case_id: str
    k: int
    retrieved_count: int
    relevant_count: int
    matched_count: int
    precision: float
    recall: float
    reciprocal_rank: float
    hit: int


class RetrievalSummary(BaseModel):
    k: int
    total_cases: int
    mean_precision: float
    mean_recall: float
    mrr: float
    hit_rate: float