"""Bands the services get wrong, put right by hand.

A Band is found on the services by its name, and its name can belong to other artists too: Sunblind, the Oakland
hardcore band, shares its name with a German trance act on MusicBrainz, Last.fm and Discogs and with a Philadelphia
band on Bandcamp. Most namesakes are caught by the rules (app/pipeline/enrichment.py _mb_search); a correction is
for one that isn't.

A correction can name the Band's MusicBrainz artist (looked up by its id rather than its name) or its Discogs
artist, or say that no service is to match it by name (its name there is a namesake's). Its genres and links are used when the services
have none, so the order is: the services, then the correction. (The List itself only names a Band.)

Corrections are keyed by the Band's Slug (app/slugs.py), so the same Band spelled another way finds its own.
After adding one for a Band already stored, look it up again: `python -m app.cli backfill --redo "<name>"`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.slugs import slugify


@dataclass(frozen=True)
class BandCorrection:
    mbid: str | None = None          # its MusicBrainz artist, when a search by name can't find it
    discogs_id: int | None = None    # its Discogs artist, when MusicBrainz has no link to it
    by_name: bool = True             # False: its name is a namesake's on the services; never match it by name
    genres: tuple[str, ...] = ()     # its genres, when no service has any
    links: dict[str, str] = field(default_factory=dict)   # e.g. {"bandcamp_url": ...}, when MusicBrainz has no such link
    profiles: tuple[str, ...] = ()   # its own pages (Instagram, …), the Band's links when MusicBrainz isn't asked


CORRECTIONS: dict[str, BandCorrection] = {
    # Oakland hardcore (https://noecho.net/features/sunblind-hardcore-band-interview). Not on MusicBrainz, Last.fm or
    # Discogs as of October 2026; "Sunblind" there is a German trance act (MusicBrainz c75c82be-3a0e-4327-be53-
    # f14bfeac5fd0, Discogs 70254) and an Indonesian artist; sunblind.bandcamp.com is a Philadelphia band.
    "sunblind": BandCorrection(by_name=False, genres=("hardcore punk",),
                               links={"bandcamp_url": "https://sunblindhc.bandcamp.com/"}),
    # Steve lists them as "Drive By Truckers", and a search by that name doesn't find "Drive-By Truckers" (_mb_search
    # wants the exact name), so a Band made from the listing gets no genres.
    "drive-by-truckers": BandCorrection(mbid="8eae1e0a-1696-4532-9e3c-0a072217ef4c"),
    # "Zorn, Medeski, Lombardo" at the GAMH (March 2027) is John Zorn, John Medeski and Dave Lombardo; by surname
    # alone they matched a Japanese rapper, a stranger's Bandcamp and a Venezuelan synthwave artist.
    "zorn": BandCorrection(mbid="7ec4a553-73e5-4c0d-a071-a82b83a309e6"),
    "medeski": BandCorrection(mbid="b57bec34-8aec-44fe-b920-203e09a88dc1"),
    "lombardo": BandCorrection(mbid="092476a6-948e-4122-97d0-5883d45d3847"),
    # Punk and hardcore Bands on punk bills, whose names the services give to someone else (December 2026): house
    # producer Lenny Fontana (Powerhouse), a German schlager band (Fux), Lapfox's chiptune (Detergent), a Russian
    # downtempo artist (Hyperwind), the Houston rapper (Riff Raff), Josh Wink (Wink), a noise artist (Fatale).
    "powerhouse": BandCorrection(by_name=False, genres=("hardcore punk",)),
    "fux": BandCorrection(by_name=False),
    "detergent": BandCorrection(by_name=False),
    "hyperwind": BandCorrection(by_name=False),
    "riff-raff": BandCorrection(by_name=False, discogs_id=2099703),
    "wink": BandCorrection(by_name=False),
    "fatale": BandCorrection(by_name=False),
    # Northern California beatdown hardcore from the 707 / Humboldt County scene (Instagram @eye4eye.hc); Steve lists
    # them as "Eye4eye". "Eye4Eye" on MusicBrainz (d0d14ad5-bb3f-4f51-b210-adb0857a960e) is a German rap crew.
    "eye4eye": BandCorrection(by_name=False, genres=("beatdown hardcore", "hardcore"),
                              profiles=("https://www.instagram.com/eye4eye.hc/",)),
}


def band_correction(name: str) -> BandCorrection | None:
    """The correction for the Band with this name, or None."""
    return CORRECTIONS.get(slugify(name))


def corrected(name: str, enrichment: dict) -> dict:
    """A listed Band's data before the services are asked (app/ingestion/steve_list.py: no genres, no links), with
    its correction's genres and links; `enrichment` itself when it has no correction."""
    correction = band_correction(name)
    if correction is None:
        return enrichment
    corrected = {**enrichment, **correction.links}
    if correction.genres:
        corrected["genres"] = list(correction.genres)
    return corrected
