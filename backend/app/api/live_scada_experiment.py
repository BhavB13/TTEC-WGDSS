from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile

from app.core.config import settings
from app.schemas.live_scada_experiment import (
    LiveScadaExperimentStatus,
    LiveScadaTestSession,
)
from app.services.live_scada_experiment_service import LiveScadaExperimentService


router = APIRouter(prefix="/experiments/live-scada-snapshot")


@router.get("/status", response_model=LiveScadaExperimentStatus)
def get_status() -> LiveScadaExperimentStatus:
    return LiveScadaExperimentService().status()


@router.get("/sessions/latest", response_model=LiveScadaTestSession)
def get_latest_session() -> LiveScadaTestSession:
    session = LiveScadaExperimentService().repository.latest()
    if session is None:
        raise HTTPException(status_code=404, detail="No experimental session exists")
    return session


@router.post("/sessions/run", response_model=LiveScadaTestSession)
async def run_session(
    use_weather: bool = Query(default=True),
    evaluation_mode: str = Query(default="LATEST_AS_LIVE"),
    holdout_hours: int = Query(default=6, ge=1, le=24),
) -> LiveScadaTestSession:
    service = LiveScadaExperimentService()
    if not service.status().configured_source:
        raise HTTPException(
            status_code=409,
            detail="LIVE_SCADA_SNAPSHOT_PATH is not configured",
        )
    try:
        return await service.run(
            use_weather=use_weather,
            evaluation_mode=evaluation_mode,
            holdout_hours=holdout_hours,
        )
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/sessions/upload", response_model=LiveScadaTestSession)
async def upload_session(
    file: UploadFile = File(...),
    use_weather: bool = Form(default=True),
    evaluation_mode: str = Form(default="LATEST_AS_LIVE"),
    holdout_hours: int = Form(default=6, ge=1, le=24),
) -> LiveScadaTestSession:
    filename = Path(file.filename or "snapshot").name
    suffix = Path(filename).suffix.lower()
    if suffix not in {".xlsx", ".csv", ".zip"}:
        raise HTTPException(
            status_code=415,
            detail="Upload an .xlsx, .csv, or .zip SCADA trend export",
        )
    root = Path(settings.LIVE_SCADA_UPLOAD_ROOT)
    root = root if root.is_absolute() else Path.cwd() / root
    root.mkdir(parents=True, exist_ok=True)
    staged = root / f"{uuid4().hex}{suffix}"
    total = 0
    try:
        with staged.open("xb") as target:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > settings.LIVE_SCADA_UPLOAD_MAX_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "SCADA upload exceeds the configured "
                            f"{settings.LIVE_SCADA_UPLOAD_MAX_BYTES} byte limit"
                        ),
                    )
                target.write(chunk)
        if total == 0:
            raise HTTPException(status_code=422, detail="Uploaded file is empty")
        return await LiveScadaExperimentService().run(
            source_path=staged,
            source_name=filename,
            use_weather=use_weather,
            evaluation_mode=evaluation_mode,
            holdout_hours=holdout_hours,
        )
    except HTTPException:
        raise
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await file.close()
        staged.unlink(missing_ok=True)
