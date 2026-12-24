from datetime import date, timedelta
from sqlalchemy.orm import Session
from app.core.security import hash_password
from app.models.entities import User, CropListing, BuyerRequirement, ModelEvaluationRecord
import json

# Tamil Nadu-ish demo coordinates
LOC = {
    "Karur": (10.9601, 78.0766),
    "Coimbatore": (11.0168, 76.9558),
    "Erode": (11.3410, 77.7172),
    "Salem": (11.6643, 78.1460),
    "Madurai": (9.9252, 78.1198),
    "Trichy": (10.7905, 78.7047),
}


def seed_demo(db: Session) -> None:
    if db.query(User).first():
        return

    pw = hash_password("Demo@123")
    users = [
        User(name="Ravi Kumar", email="farmer@demo.com", phone="9000000001", password_hash=pw, role="farmer",
             district="Karur", state="Tamil Nadu", contact_consent=True, is_verified=True, is_demo=True),
        User(name="Lakshmi Traders", email="buyer@demo.com", phone="9000000002", password_hash=pw, role="buyer",
             district="Coimbatore", state="Tamil Nadu", contact_consent=True, is_verified=True, is_demo=True),
        User(name="Admin", email="admin@demo.com", phone="9000000000", password_hash=pw, role="admin",
             district="Chennai", state="Tamil Nadu", contact_consent=False, is_verified=True, is_demo=True),
        User(name="Murugan Farms", email="farmer2@demo.com", phone="9000000003", password_hash=pw, role="farmer",
             district="Erode", state="Tamil Nadu", contact_consent=True, is_verified=False, is_demo=True),
        User(name="GreenLeaf Retail", email="buyer2@demo.com", phone="9000000004", password_hash=pw, role="buyer",
             district="Salem", state="Tamil Nadu", contact_consent=True, is_verified=False, is_demo=True),
    ]
    db.add_all(users)
    db.flush()

    farmer1 = users[0].id
    farmer2 = users[3].id
    buyer1 = users[1].id
    buyer2 = users[4].id

    listings = [
        CropListing(farmer_id=farmer1, crop_name="Tomato", variety="Roma", quantity_kg=2000, quality_grade="A",
                    expected_price_per_kg=20, location_name="Karur", district="Karur", lat=LOC["Karur"][0], lng=LOC["Karur"][1],
                    available_from=date.today(), status="active", notes="Fresh harvest, sorted.", image_label="tomato", image_confidence=0.98, is_demo=True),
        CropListing(farmer_id=farmer1, crop_name="Onion", variety="Nasik Red", quantity_kg=5000, quality_grade="A",
                    expected_price_per_kg=18, location_name="Karur", district="Karur", lat=LOC["Karur"][0], lng=LOC["Karur"][1],
                    available_from=date.today(), status="active", notes="Dry cured.", image_label="onion", image_confidence=0.97, is_demo=True),
        CropListing(farmer_id=farmer2, crop_name="Banana", variety="Robusta", quantity_kg=1500, quality_grade="B",
                    expected_price_per_kg=30, location_name="Erode", district="Erode", lat=LOC["Erode"][0], lng=LOC["Erode"][1],
                    available_from=date.today(), status="active", notes="Farm fresh.", image_label="banana", image_confidence=0.95, is_demo=True),
    ]
    reqs = [
        BuyerRequirement(buyer_id=buyer1, crop_name="Tomato", quantity_kg=1500, quality_grade_min="A", max_price_per_kg=22,
                         delivery_location="Coimbatore", district="Coimbatore", lat=LOC["Coimbatore"][0], lng=LOC["Coimbatore"][1],
                         required_by=date.today() + timedelta(days=7), status="open", notes="Need for retail supply.", is_demo=True),
        BuyerRequirement(buyer_id=buyer1, crop_name="Onion", quantity_kg=3000, quality_grade_min="B", max_price_per_kg=20,
                         delivery_location="Coimbatore", district="Coimbatore", lat=LOC["Coimbatore"][0], lng=LOC["Coimbatore"][1],
                         required_by=date.today() + timedelta(days=10), status="open", notes="Bulk purchase.", is_demo=True),
        BuyerRequirement(buyer_id=buyer2, crop_name="Tomato", quantity_kg=800, quality_grade_min="B", max_price_per_kg=21,
                         delivery_location="Salem", district="Salem", lat=LOC["Salem"][0], lng=LOC["Salem"][1],
                         required_by=date.today() + timedelta(days=5), status="open", notes="Local market.", is_demo=True),
        BuyerRequirement(buyer_id=buyer2, crop_name="Banana", quantity_kg=1000, quality_grade_min="B", max_price_per_kg=32,
                         delivery_location="Salem", district="Salem", lat=LOC["Salem"][0], lng=LOC["Salem"][1],
                         required_by=date.today() + timedelta(days=6), status="open", notes="Weekly requirement.", is_demo=True),
    ]
    db.add_all(listings + reqs)

    # Market prices are NOT seeded here. Real historical prices are ingested from
    # CEDA/AGMARKNET (DMI) by app.services.real_data_ingest.

    db.add(ModelEvaluationRecord(
        model_name="match-rules", model_version="v1", task="matching",
        dataset_name="demo_fixture", metrics_json=json.dumps({"note": "Rule-based scorer; evaluate on labeled relevance set in M6.", "precision_at_3": None}),
        notes="Deterministic weighted scoring. No ML training used."
    ))
    db.commit()
