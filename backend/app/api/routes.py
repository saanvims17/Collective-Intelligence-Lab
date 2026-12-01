
import logging

from fastapi import APIRouter, HTTPException, status

from app.schemas import ExperimentRequest, ExperimentResult
from app.services.experiment_runner import run_experiment

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post(
    "/experiments/run",
    response_model=ExperimentResult,
    status_code=status.HTTP_200_OK,
)
async def create_experiment(experiment: ExperimentRequest):
    """Run a multi-agent experiment and return aggregated results."""

    try:
        return await run_experiment(experiment)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except Exception:
        logger.exception("Experiment execution failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal error occurred while running the experiment.",
        )
