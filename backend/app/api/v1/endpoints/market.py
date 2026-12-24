from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.db.session import get_db
from app.models.entities import CropListing, BuyerRequirement, Offer, User
from app.schemas.schemas import ListingIn, ListingOut, RequirementIn, RequirementOut, OfferIn, OfferOut
from app.services.matching_service import score_opportunity

router = APIRouter(tags=["market"])


def listing_out(l: CropListing, farmer_name: str = "") -> ListingOut:
    return ListingOut(
        id=l.id, farmer_id=l.farmer_id, farmer_name=farmer_name, crop_name=l.crop_name, variety=l.variety,
        quantity_kg=l.quantity_kg, quality_grade=l.quality_grade, expected_price_per_kg=l.expected_price_per_kg,
        location_name=l.location_name, district=l.district, lat=l.lat, lng=l.lng,
        available_from=l.available_from, notes=l.notes, status=l.status,
        image_label=l.image_label, image_confidence=l.image_confidence, is_demo=l.is_demo, created_at=l.created_at,
    )


def req_out(r: BuyerRequirement, buyer_name: str = "", buyer_business: str = "") -> RequirementOut:
    return RequirementOut(
        id=r.id, buyer_id=r.buyer_id, buyer_name=buyer_name, buyer_business=buyer_business,
        crop_name=r.crop_name, quantity_kg=r.quantity_kg, quality_grade_min=r.quality_grade_min,
        max_price_per_kg=r.max_price_per_kg, delivery_location=r.delivery_location, district=r.district,
        lat=r.lat, lng=r.lng, required_by=r.required_by, notes=r.notes, status=r.status, is_demo=r.is_demo, created_at=r.created_at,
    )


@router.post("/listings", response_model=ListingOut)
def create_listing(payload: ListingIn, db: Session = Depends(get_db), user: User = Depends(require_role("farmer"))):
    l = CropListing(farmer_id=user.id, **payload.model_dump(), district=payload.district or user.district)
    # simple "image intelligence" placeholder based on crop name: deterministic, labeled
    l.image_label = payload.crop_name.lower().strip()
    l.image_confidence = 0.99 if payload.crop_name else 0.0
    db.add(l)
    db.commit()
    db.refresh(l)
    return listing_out(l, user.name)


@router.get("/listings", response_model=list[ListingOut])
def list_listings(crop: str = "", district: str = "", db: Session = Depends(get_db)):
    q = db.query(CropListing).filter(CropListing.status == "active")
    if crop:
        q = q.filter(CropListing.crop_name.ilike(f"%{crop}%"))
    if district:
        q = q.filter(CropListing.district.ilike(f"%{district}%"))
    rows = q.order_by(CropListing.created_at.desc()).all()
    farmer_ids = {r.farmer_id for r in rows}
    farmers = {u.id: u.name for u in db.query(User).filter(User.id.in_(farmer_ids)).all()} if farmer_ids else {}
    return [listing_out(r, farmers.get(r.farmer_id, "")) for r in rows]


@router.get("/listings/mine", response_model=list[ListingOut])
def my_listings(db: Session = Depends(get_db), user: User = Depends(require_role("farmer"))):
    rows = db.query(CropListing).filter(CropListing.farmer_id == user.id).order_by(CropListing.created_at.desc()).all()
    return [listing_out(r, user.name) for r in rows]


@router.get("/listings/{listing_id}", response_model=ListingOut)
def get_listing(listing_id: str, db: Session = Depends(get_db)):
    l = db.get(CropListing, listing_id)
    if not l:
        raise HTTPException(status_code=404, detail="Listing not found")
    farmer = db.get(User, l.farmer_id)
    return listing_out(l, farmer.name if farmer else "")


@router.post("/requirements", response_model=RequirementOut)
def create_requirement(payload: RequirementIn, db: Session = Depends(get_db), user: User = Depends(require_role("buyer"))):
    r = BuyerRequirement(buyer_id=user.id, **payload.model_dump(), district=payload.district or user.district)
    db.add(r)
    db.commit()
    db.refresh(r)
    return req_out(r, user.name, "")


@router.get("/requirements", response_model=list[RequirementOut])
def list_requirements(crop: str = "", db: Session = Depends(get_db)):
    q = db.query(BuyerRequirement).filter(BuyerRequirement.status == "open")
    if crop:
        q = q.filter(BuyerRequirement.crop_name.ilike(f"%{crop}%"))
    rows = q.order_by(BuyerRequirement.created_at.desc()).all()
    buyer_ids = {r.buyer_id for r in rows}
    buyers = {u.id: u for u in db.query(User).filter(User.id.in_(buyer_ids)).all()} if buyer_ids else {}
    return [req_out(r, (buyers.get(r.buyer_id).name if buyers.get(r.buyer_id) else ""), "") for r in rows]


@router.get("/requirements/mine", response_model=list[RequirementOut])
def my_requirements(db: Session = Depends(get_db), user: User = Depends(require_role("buyer"))):
    rows = db.query(BuyerRequirement).filter(BuyerRequirement.buyer_id == user.id).order_by(BuyerRequirement.created_at.desc()).all()
    return [req_out(r, user.name, "") for r in rows]


@router.get("/opportunities/listings/{listing_id}")
def listing_opportunities(listing_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    l = db.get(CropListing, listing_id)
    if not l:
        raise HTTPException(status_code=404, detail="Listing not found")
    if user.role == "farmer" and l.farmer_id != user.id:
        raise HTTPException(status_code=403, detail="Not your listing")
    reqs = db.query(BuyerRequirement).filter(BuyerRequirement.status == "open").all()
    buyer_ids = {r.buyer_id for r in reqs}
    buyers = {u.id: u for u in db.query(User).filter(User.id.in_(buyer_ids)).all()} if buyer_ids else {}
    opps = []
    listing_d = {
        "id": l.id, "crop_name": l.crop_name, "quantity_kg": l.quantity_kg, "quality_grade": l.quality_grade,
        "expected_price_per_kg": l.expected_price_per_kg, "lat": l.lat, "lng": l.lng,
    }
    for r in reqs:
        b = buyers.get(r.buyer_id)
        req_d = {
            "id": r.id, "buyer_id": r.buyer_id, "buyer_name": b.name if b else "Buyer",
            "buyer_business": "", "crop_name": r.crop_name, "quantity_kg": r.quantity_kg,
            "quality_grade_min": r.quality_grade_min, "max_price_per_kg": r.max_price_per_kg,
            "lat": r.lat, "lng": r.lng,
        }
        scored = score_opportunity(listing_d, req_d, buyer_verified=bool(b.is_verified) if b else False)
        if scored:
            scored["is_demo"] = r.is_demo or l.is_demo
            opps.append(scored)
    opps.sort(key=lambda x: x["overall_score"], reverse=True)
    for i, o in enumerate(opps, start=1):
        o["rank"] = i
    return {
        "listing": listing_out(l, (db.get(User, l.farmer_id).name if db.get(User, l.farmer_id) else "")),
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "model_version": "match-rules-v1",
        "weights": {"crop": 0.25, "quantity": 0.20, "quality": 0.15, "price": 0.15, "distance": 0.15, "reliability": 0.10},
        "opportunities": opps,
        "note": "Recommendations are computed from listing/requirement data using documented weighted rules. Demo records are labeled.",
    }


@router.post("/offers", response_model=OfferOut)
def create_offer(payload: OfferIn, db: Session = Depends(get_db), user: User = Depends(require_role("buyer"))):
    l = db.get(CropListing, payload.listing_id)
    if not l:
        raise HTTPException(status_code=404, detail="Listing not found")
    o = Offer(
        listing_id=payload.listing_id, requirement_id=payload.requirement_id,
        buyer_id=user.id, farmer_id=l.farmer_id,
        offered_price_per_kg=payload.offered_price_per_kg, quantity_kg=payload.quantity_kg,
        message=payload.message, status="pending", is_demo=l.is_demo,
    )
    db.add(o)
    db.commit()
    db.refresh(o)
    return OfferOut(**payload.model_dump(), id=o.id, buyer_id=o.buyer_id, farmer_id=o.farmer_id, status=o.status, is_demo=o.is_demo, created_at=o.created_at)


@router.get("/offers/mine")
def my_offers(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Offer)
    if user.role == "buyer":
        q = q.filter(Offer.buyer_id == user.id)
    elif user.role == "farmer":
        q = q.filter(Offer.farmer_id == user.id)
    rows = q.order_by(Offer.created_at.desc()).all()
    out = []
    for o in rows:
        listing = db.get(CropListing, o.listing_id)
        buyer = db.get(User, o.buyer_id)
        out.append({
            "id": o.id, "listing_id": o.listing_id, "crop_name": listing.crop_name if listing else "",
            "buyer_name": buyer.name if buyer else "", "offered_price_per_kg": o.offered_price_per_kg,
            "quantity_kg": o.quantity_kg, "status": o.status, "message": o.message, "is_demo": o.is_demo,
            "created_at": o.created_at.isoformat(),
        })
    return out


@router.post("/offers/{offer_id}/status")
def update_offer_status(offer_id: str, status: str, db: Session = Depends(get_db), user: User = Depends(require_role("farmer", "admin"))):
    if status not in {"accepted", "rejected"}:
        raise HTTPException(status_code=400, detail="Invalid status")
    o = db.get(Offer, offer_id)
    if not o:
        raise HTTPException(status_code=404, detail="Offer not found")
    if user.role == "farmer" and o.farmer_id != user.id:
        raise HTTPException(status_code=403, detail="Not your offer")
    o.status = status
    if status == "accepted":
        l = db.get(CropListing, o.listing_id)
        if l:
            l.status = "matched"
    db.commit()
    return {"ok": True, "status": o.status}
