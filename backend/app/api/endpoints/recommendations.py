from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.db.database import get_db
from app.api.deps import get_current_user
from app.db.models.job import JobModel
from app.db.models.recommendation_history import RecommendationHistoryModel
from app.db.models.user import User
from app.schemas.match import PaginatedRecommendedJobResponse, RecommendedJobResponse, MatchResult, MatchReason

router = APIRouter()

@router.get("", response_model=PaginatedRecommendedJobResponse)
def list_recommendations(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _history(db, current_user.id, page, size, include_delivery=True)


@router.get(
    "/public",
    response_model=PaginatedRecommendedJobResponse,
    response_model_exclude={"items": {"__all__": {"delivery_status"}}},
)
def public_recommendations(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Show the single operator's matches without accepting a visitor-supplied user ID."""
    owners = db.scalars(select(User.id).where(User.is_active.is_(True)).limit(2)).all()
    if len(owners) != 1:
        return PaginatedRecommendedJobResponse(items=[], total=0, page=page, size=size)
    return _history(db, owners[0], page, size, include_delivery=False)


def _history(db: Session, owner_id: int, page: int, size: int, *, include_delivery: bool):
    offset = (page - 1) * size

    base_query = (
        select(RecommendationHistoryModel, JobModel)
        .join(JobModel, RecommendationHistoryModel.job_id == JobModel.id)
        .join(User, RecommendationHistoryModel.user_id == User.id)
        .where(
            User.is_active.is_(True),
            RecommendationHistoryModel.user_id == owner_id,
        )
    )

    total = db.scalar(select(func.count()).select_from(base_query.subquery())) or 0

    results = db.execute(
        base_query.order_by(RecommendationHistoryModel.recommended_at.desc(), JobModel.id.desc())
        .offset(offset).limit(size)
    ).all()

    items = []
    for rec, job in results:
        # Legacy rows with NULL score/reasons must map to None.
        match_res = None
        if rec.score is not None or rec.reasons is not None:
            reasons = [MatchReason(**r) for r in rec.reasons] if rec.reasons else None
            match_res = MatchResult(job_id=job.id, score=rec.score, reasons=reasons)

        delivery_status = "DELIVERED" if rec.delivery_id else "PENDING"

        items.append(RecommendedJobResponse(
            job=job,
            match=match_res,
            recommended_at=rec.recommended_at,
            delivery_status=delivery_status if include_delivery else None
        ))

    return PaginatedRecommendedJobResponse(
        items=items,
        total=total,
        page=page,
        size=size
    )
