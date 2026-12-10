"""The order a Band's data is taken from its sources, shared by the ingest (new Bands) and the backfill (existing
Bands) so the two can't drift apart. The services come first; a Band's correction (or, in the backfill, what the
Band already has) is only ever the last fallback.

Genres: MusicBrainz's curated genres, else Discogs' genres and styles, else MusicBrainz's free-form tags, else its
correction's; only ever those that are genres (app/ingestion/genre_filter.py). Photos: Wikimedia Commons, else
Discogs, else the band photo on its Bandcamp page.

A Band whose name MusicBrainz knows several artists by, and can't tell which is the Band, has namesakes: it's
matched on the other services only through MusicBrainz's links (it has none then), never by name, since their
same-named artist is as likely to be a namesake. A correction (app/ingestion/band_corrections.py) says which it
is.
"""
from __future__ import annotations

from collections.abc import Callable

from app.ingestion.band_corrections import band_correction
from app.ingestion.bandcamp import BandcampPhoto
from app.ingestion.discogs import DiscogsArtist, discogs_credit
from app.ingestion.wikimedia import CommonsPhoto


def service_genres(found: dict, discogs: Callable[[int], list[str]],
                   keep: Callable[[list[str]], list[str]] = lambda tags: tags) -> list[str]:
    """A Band's genres from the services, in order; [] when none has any (the caller falls back to its correction).

    `found` is its MusicBrainz lookup (with its Discogs artist under "discogs"). Discogs is asked only when
    MusicBrainz has no curated genres; `discogs` is the lookup to use. `keep` picks the genres among them
    (GenreFilter.keep), so a source with only tags that aren't genres counts as having none. MusicBrainz's curated
    genres are its genre list, so they always are.
    """
    if found.get("mb_genres"):
        return found["genres"]
    artist = found.get("discogs")
    return (keep(discogs(artist.id)) if artist else []) or keep(found.get("genres") or [])


def discogs_match(name: str, found: dict,
                  discogs: Callable[[str, list[dict]], DiscogsArtist | None]) -> DiscogsArtist | None:
    """The Band's Discogs artist through `discogs` (discogs_artist): its correction's, else by its MusicBrainz link,
    else by its name; None for a Band with namesakes, which has no MusicBrainz links and isn't matched by name."""
    correction = band_correction(name)
    if correction and correction.discogs_id:
        return discogs(name, [{"type": "discogs", "url": f"https://www.discogs.com/artist/{correction.discogs_id}"}])
    return None if found.get("namesakes") else discogs(name, found.get("links") or [])


def bandcamp_page(found: dict, bandcamp_url: str | None, corrected_url: str | None) -> str | None:
    """The Bandcamp page to take a Band's photo from, asked only when Commons and Discogs have none: its own, but for a
    Band with namesakes only the one its correction gives (`corrected_url`), since a page found by its name may be
    a namesake's (sunblind.bandcamp.com is a Philadelphia band, not Oakland's Sunblind)."""
    return corrected_url if found.get("namesakes") else bandcamp_url


def photo_candidates(commons: CommonsPhoto | None, artist: DiscogsArtist | None,
                     bandcamp: BandcampPhoto | None) -> list[dict]:
    """A Band's photos in order, each {"url", "credit"}: Commons, Discogs, Bandcamp. Empty when no service has one."""
    candidates = []
    if commons:
        candidates.append({"url": commons.url, "credit": commons.credit})
    if artist and artist.image_url:
        candidates.append({"url": artist.image_url, "credit": discogs_credit(artist)})
    if bandcamp:
        candidates.append({"url": bandcamp.url, "credit": bandcamp.credit})
    return candidates
