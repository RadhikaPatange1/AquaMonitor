"""Idempotent Phase 01 database seed script."""
from datetime import datetime, timezone
from sqlalchemy.dialects.postgresql import insert

from app.database.session import SessionLocal
from app.models.system_metadata import PlantFacility, SystemMetadata


def seed_baseline_data() -> None:
    """Upsert baseline facility and system metadata safely on repeated runs."""
    now = datetime.now(timezone.utc)
    with SessionLocal() as session:
        facility_stmt = (
            insert(PlantFacility)
            .values(
                facility_id="WTP-01",
                facility_name="AquaMonitor Central Water Treatment Plant",
                location="Sector 4 Municipal Treatment Zone",
                design_capacity_mld="45.0 MLD",
                created_at=now,
            )
            .on_conflict_do_update(
                index_elements=["facility_id"],
                set_={
                    "facility_name": "AquaMonitor Central Water Treatment Plant",
                    "location": "Sector 4 Municipal Treatment Zone",
                    "design_capacity_mld": "45.0 MLD",
                },
            )
        )
        session.execute(facility_stmt)

        metadata_items = [
            ("phase", "01"),
            ("schema_version", "0001_initial_schema"),
            ("facility_id", "WTP-01"),
        ]
        for key, value in metadata_items:
            meta_stmt = (
                insert(SystemMetadata)
                .values(key=key, value=value, updated_at=now)
                .on_conflict_do_update(
                    index_elements=["key"],
                    set_={"value": value, "updated_at": now},
                )
            )
            session.execute(meta_stmt)

        session.commit()
    print("Seed completed successfully (idempotent upsert).")


if __name__ == "__main__":
    seed_baseline_data()
