"""URL normalisation utilities — strip tracking params before deduplication."""
from urllib.parse import urlparse, urlencode, parse_qsl, urlunparse

_STRIP_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term",
    "ref", "refId", "trk", "src", "lcylid", "position",
}


def normalize_url(url: str) -> str:
    """Return URL with tracking/session query params removed and fragment stripped."""
    p = urlparse(url.strip())
    qs = [(k, v) for k, v in parse_qsl(p.query) if k not in _STRIP_PARAMS]
    return urlunparse(p._replace(query=urlencode(qs), fragment=""))
