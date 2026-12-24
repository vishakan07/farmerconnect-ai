from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import require_role
from app.db.session import get_db
from app.models.entities import User, CropListing, BuyerRequirement, ModelEvaluationRecord

router = APIRouter(prefix="/admin", tags=["admin"])

@router.get("/overview")
def overview(db: Session = Depends(get_db), user=Depends(require_role("admin"))):
    return {
        "users": db.query(User).count(),
        "farmers": db.query(User).filter(User.role=="farmer").count(),
        "buyers": db.query(User).filter(User.role=="buyer").count(),
        "listings": db.query(CropListing).count(),
        "active_listings": db.query(CropListing).filter(CropListing.status=="active").count(),
        "requirements": db.query(BuyerRequirement).count(),
        "open_requirements": db.query(BuyerRequirement).filter(BuyerRequirement.status=="open").count(),
    }

@router.get("/users")
def users(db: Session = Depends(get_db), user=Depends(require_role("admin"))):
    rows = db.query(User).order_by(User.created_at.desc()).all()
    return [{"id":u.id,"name":u.name,"email":u.email,"role":u.role,"district":u.district,"is_verified":u.is_verified,"is_demo":u.is_demo} for u in rows]

@router.get("/models")
def models(db: Session = Depends(get_db), user=Depends(require_role("admin"))):
    rows = db.query(ModelEvaluationRecord).order_by(ModelEvaluationRecord.evaluated_at.desc()).all()
    return [{"id":r.id,"model_name":r.model_name,"model_version":r.model_version,"task":r.task,"dataset_name":r.dataset_name,"metrics_json":r.metrics_json,"notes":r.notes,"evaluated_at":r.evaluated_at.isoformat()} for r in rows]
