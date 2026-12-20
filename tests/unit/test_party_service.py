import pytest
from app.application.services.party_service import PartyError, create_party, update_party
from app.infrastructure.database.connection import connect
from app.infrastructure.database.migrations.runner import apply_migrations


def test_party_create_update_and_audit(tmp_path):
    db = connect(tmp_path / "party.sqlite3")
    try:
        apply_migrations(db)
        party_id = create_party(db, party_type="supplier", display_name="Supplier A",
                                phone="123", notes="Initial")
        update_party(db, party_id, party_type="both", display_name="Supplier B",
                     is_active=False)
        row = db.execute("SELECT * FROM parties WHERE id=?", (party_id,)).fetchone()
        assert row["display_name"] == "Supplier B"
        assert row["party_type"] == "both"
        assert row["is_active"] == 0
        assert db.execute("SELECT COUNT(*) FROM audit_log WHERE entity_id=?",
                          (str(party_id),)).fetchone()[0] == 2
    finally:
        db.close()


def test_invalid_party_data_and_missing_party(tmp_path):
    db = connect(tmp_path / "party.sqlite3")
    try:
        apply_migrations(db)
        with pytest.raises(PartyError):
            create_party(db, party_type="unknown", display_name="Bad")
        with pytest.raises(PartyError):
            create_party(db, party_type="customer", display_name=" ")
        with pytest.raises(PartyError, match="not found"):
            update_party(db, 404, party_type="customer", display_name="Missing")
    finally:
        db.close()
