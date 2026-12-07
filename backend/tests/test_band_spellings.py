"""A Band put right from a misspelt listing before Last.fm's API needed Pro keeps that spelling (Band.spellings): a
listing that spells it so is the same Band, without asking the services again."""
from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, patch

import pytest

from app.ingestion.upsert import find_band
from app.models.band import Band
from app.scheduler import ingest_shows


def _listing(bands):
    return {"date": date(2026, 12, 26), "bands": bands, "act_notes": [None] * len(bands),
            "band_enrichment": [(b, {"genres": []}) for b in bands], "venue_name": "San Jose Civic",
            "city": "San Jose", "address": "135 San Carlos St, San Jose", "venue_website": None,
            "door_time": "5:30pm", "set_time": None,
            "price_raw": "$35/$40", "age_restriction": "a/a", "status": "upcoming", "source": "list",
            "is_recommended": False, "will_sell_out": False, "is_pit": False, "is_drink_tickets": False,
            "is_no_reentry": False, "is_sold_out": False, "is_matinee": False, "is_benefit": False, "notes": None,
            "raw_text": " ".join(bands)}


@pytest.fixture
def services():
    with patch("app.scheduler._enrich_venue", return_value={"google_place_id": "ChIJ-civic", "city": "San Jose"}), \
         patch("app.scheduler.split_joint_name", side_effect=lambda name: [name]), \
         patch("app.scheduler.save_band_photos", return_value=0), \
         patch("app.scheduler.commons_photo", return_value=None), \
         patch("app.scheduler.discogs_artist", return_value=None), \
         patch("app.scheduler.batch_embed_and_index", new_callable=AsyncMock), \
         patch("app.scheduler._enrich_band", return_value={"genres": ["punk"], "mb_genres": False, "mbid": "mb",
                                                           "links": [], "namesakes": False}) as lookup:
        yield lookup


def test_a_band_is_found_by_a_spelling_it_was_put_right_from(db):
    db.add(Band(name="Sunami", spellings=["Sunamo"]))
    db.flush()
    assert find_band(db, "Sunamo").name == "Sunami"
    assert find_band(db, "SUNAMO").name == "Sunami"
    assert find_band(db, "Sunamos") is None


async def test_a_listing_misspelt_so_is_the_same_band_without_asking_again(db, services):
    db.add(Band(name="Sunami", spellings=["Sunamo"]))
    db.commit()

    (show,) = await ingest_shows(db, [_listing(["Sunamo", "No Pressure"])])

    assert [a.band.name for a in sorted(show.acts, key=lambda a: a.position)] == ["Sunami", "No Pressure"]
    assert [c.args[0] for c in services.call_args_list] == ["No Pressure"]   # Sunami isn't looked up again
    assert db.query(Band).count() == 2
    assert db.query(Band).filter(Band.name == "Sunami").one().spellings == ["Sunamo"]
