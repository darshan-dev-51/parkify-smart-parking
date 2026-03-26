"""
fix_slots.py — Run once to clean up the Parkify DB slots.
Removes Zone C slots, sets all Zone A & B slots to type 'car'.
Usage: python fix_slots.py
"""
from app import create_app
from models import db, ParkingSlot, ParkingRecord

app = create_app()

with app.app_context():

    # 1. Delete zone C slots (and their parking records first)
    c_slots = ParkingSlot.query.filter_by(zone='C').all()
    for s in c_slots:
        ParkingRecord.query.filter_by(slot_id=s.id).delete()
    deleted = len(c_slots)
    ParkingSlot.query.filter_by(zone='C').delete()
    print(f"[✓] Deleted {deleted} Zone C slots")

    # 2. Set all Zone A & B slots to type 'car' and correct lane
    ab_slots = ParkingSlot.query.filter(ParkingSlot.zone.in_(['A', 'B'])).all()
    for s in ab_slots:
        s.slot_type = 'car'
        s.lane = 1 if s.zone == 'A' else 2   # A = lane 1 (nearest), B = lane 2
    print(f"[✓] Updated {len(ab_slots)} Zone A & B slots → type=car")

    db.session.commit()

    # 3. Print final state
    all_slots = ParkingSlot.query.order_by(ParkingSlot.zone, ParkingSlot.slot_code).all()
    print(f"\n[DB] Final slot list ({len(all_slots)} slots):")
    for s in all_slots:
        print(f"  {s.slot_code}  zone={s.zone}  lane={s.lane}  type={s.slot_type}  status={s.status}")

    print("\nDone! DB now matches physical camera layout.")
