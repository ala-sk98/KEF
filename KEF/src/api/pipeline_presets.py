"""Pipeline preset definitions and parameter validation."""

from src.api.exceptions import APIError
from src.job_platform.models import JobType, PipelinePreset

PRESETS: dict[PipelinePreset, list[JobType]] = {
    PipelinePreset.GENERATE_AND_EVALUATE: [JobType.QA_GENERATION, JobType.EVALUATION],
}

REQUIRED_PARAMS: dict[PipelinePreset, list[str]] = {
    PipelinePreset.GENERATE_AND_EVALUATE: ["doc_type"],
}


def validate_params(preset: PipelinePreset, params: dict) -> None:
    """Validate that required params are present for the given preset.

    Raises:
        APIError: If required params are missing (422).
    """
    required = REQUIRED_PARAMS.get(preset, [])
    missing = [p for p in required if p not in params]
    if missing:
        raise APIError(
            status_code=422,
            error="missing_params",
            message=f"Missing required parameters for {preset}: {', '.join(missing)}",
            details={"missing": missing},
        )
