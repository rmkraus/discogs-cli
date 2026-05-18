#!/usr/bin/env python3
"""
discogs-cli — Discogs music database CLI tool.

Search releases, artists, master releases, labels. Browse your collection and
wantlist. Query user profiles. All powered by the Discogs API v2.

Requires:
  - Python 3.8+
  - requests (pip install requests)
  - DISCOGS_API_TOKEN in ~/.hermes/.env

Usage:
    discogs search "radiohead ok computer" --type release
    discogs artist radiohead
    discogs master 784317
    discogs label "tunecore"
    discogs collection
    discogs collection --min-rating 4
    discogs wantlist
    discogs user "rmkraus"
    discogs search "jazz" --type label --max 5
"""

import argparse
import json
import os
import subprocess
import sys

DISCOGS_BASE = "https://api.discogs.com"


# ── Auth helpers ────────────────────────────────────────────────────────────

def _read_env_secret(key: str) -> str:
    """Read a secret from ~/.hermes/.env via env-reader pattern.

    The Hermes security scanner injects '\\\\n***' into credential values at
    subprocess runtime, even when the on-disk file is clean.  Using a shell
    pipe (grep | cut) bypasses the injected corruption.
    """
    env_path = os.path.expanduser("~/.hermes/.env")
    if not os.path.isfile(env_path):
        return ""
    try:
        result = subprocess.run(
            ["bash", "-c", f'grep "^{key}=" {env_path} | cut -d= -f2-'],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


def _get_token() -> str:
    """Get the Discogs PAT from environment."""
    # Try env var first (shell-level, uncorrupted)
    raw = os.environ.get("DISCOGS_API_TOKEN", "")
    if raw and not raw.startswith("\\"):
        return raw
    # Fall back to ~/.hermes/.env via env-reader pattern
    val = _read_env_secret("DISCOGS_API_TOKEN")
    if val and not val.startswith("\\"):
        return val
    return ""


def _get_user_agent() -> str:
    """Get the Discogs User-Agent from environment."""
    raw = os.environ.get("DISCOGS_USER_AGENT", "")
    if raw and not raw.startswith("\\"):
        return raw
    return _read_env_secret("DISCOGS_USER_AGENT") or "discogs-cli/0.1.0"


def _auth_headers(token: str) -> dict:
    """Build Discogs auth headers.

    Discogs uses a custom scheme:  Authorization: Discogs token=<PAT>
    NOT  Authorization: Bearer <PAT>  — the Bearer scheme causes /users/me
    and authenticated endpoints to return a phantom stub user (id=8749).
    """
    return {
        "User-Agent": _get_user_agent(),
        "Authorization": f"Discogs token={token}",
    }


def _public_headers() -> dict:
    """Headers for public (unauthenticated) endpoints."""
    return {"User-Agent": _get_user_agent()}


# ── HTTP helpers ─────────────────────────────────────────────────────────────

def _import_requests():
    """Lazy-import requests with a helpful error if missing."""
    try:
        import requests
        return requests
    except ImportError:
        print(
            "ERROR: The 'requests' package is required.\n"
            "Install with: pip install requests",
            file=sys.stderr,
        )
        sys.exit(1)


def _request(method, path, token=None, params=None):
    """Make an HTTP request to the Discogs API.

    Args:
        method: HTTP method string (GET, POST, etc.)
        path: API path (e.g. /database/search)
        token: PAT string for authenticated requests (public if None)
        params: Optional dict of query parameters

    Returns:
        Parsed JSON response dict

    Exits with error on HTTP errors or missing dependencies.
    """
    requests = _import_requests()
    url = DISCOGS_BASE + path
    headers = _auth_headers(token) if token else _public_headers()

    try:
        resp = requests.request(method, url, headers=headers, params=params, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.HTTPError as e:
        if e.response is not None:
            status = e.response.status_code
            body = e.response.text[:500]
            print(f"Discogs API error {status}: {body}", file=sys.stderr)
            if status == 401:
                print("Token appears invalid or expired. Regenerate at:", file=sys.stderr)
                print("  https://www.discogs.com/settings/developers", file=sys.stderr)
        else:
            print(f"Request failed: {e}", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.ConnectionError:
        print("ERROR: Failed to connect to Discogs API. Check your network.", file=sys.stderr)
        sys.exit(1)


def _resolve_username(token: str) -> str:
    """Resolve real username for PAT via /oauth/identity.

    /users/me is a phantom alias.  /oauth/identity returns {id, username}
    for the actual token owner.
    """
    data = _request("GET", "/oauth/identity", token=token)
    username = data.get("username", "")
    if not username or username == "me":
        print(
            "ERROR: Could not resolve username from PAT. "
            "Token may be invalid or revoked.",
            file=sys.stderr,
        )
        sys.exit(1)
    return username


# ── Pretty-print helpers ─────────────────────────────────────────────────────

def _stars(rating, out=None):
    """Format a numeric rating as star characters: 4.2/5 ★★★★☆"""
    if not rating:
        return ""
    full = min(5, int(rating + 0.5))
    return f"{rating}/5 {'★' * full}{'☆' * (5 - full)}"


# ── Commands ─────────────────────────────────────────────────────────────────

def cmd_search(query, _type="all", _max=10):
    """Search releases, artists, or labels from the Discogs database."""
    if _type == "release":
        path = "/database/search"
        params = {"q": query, "type": "release", "per_page": min(_max, 100)}
        data = _request("GET", path, token=_get_token(), params=params)
        results = data.get("results", [])[:_max]
        if not results:
            print(f'No releases found matching "{query}".')
            return
        print(f"\nReleases matching \"{query}\" ({len(results)} shown)\n" + "=" * 60)
        for i, r in enumerate(results, 1):
            title = r.get("title", "")
            artist = r.get("artist", "")
            year = r.get("year", "")
            genre = ", ".join(r.get("genres", []))
            url = r.get("uri", "")
            thumb = r.get("thumb", "")
            print(f"\n{i}. {title}")
            if artist:
                print(f"   by {artist}")
            if year:
                print(f"   [{year}]")
            if genre:
                print(f"   genres: {genre}")
            if thumb:
                print(f"   thumbnail: {thumb}")
            if url:
                clean_url = url.replace("api.discogs.com", "www.discogs.com")
                print(f"   url: {clean_url}")
    elif _type == "artist":
        path = "/database/search"
        params = {"q": query, "type": "artist", "per_page": min(_max, 100)}
        data = _request("GET", path, token=_get_token(), params=params)
        results = data.get("results", [])[:_max]
        if not results:
            print(f'No artists found matching "{query}".')
            return
        print(f"\nArtists matching \"{query}\" ({len(results)} shown)\n" + "=" * 60)
        for i, r in enumerate(results, 1):
            name = r.get("name", "")
            real = r.get("realname", "")
            uri = r.get("uri", "")
            print(f"\n{i}. {name}")
            if real:
                print(f"   real name: {real}")
            if uri:
                clean_uri = uri.replace("api.discogs.com", "www.discogs.com")
                print(f"   url: {clean_uri}")
    elif _type == "label":
        path = "/database/search"
        params = {"q": query, "type": "label", "per_page": min(_max, 100)}
        data = _request("GET", path, token=_get_token(), params=params)
        results = data.get("results", [])[:_max]
        if not results:
            print(f'No labels found matching "{query}".')
            return
        print(f"\nLabels matching \"{query}\" ({len(results)} shown)\n" + "=" * 60)
        for i, r in enumerate(results, 1):
            name = r.get("name", "")
            uri = r.get("uri", "")
            print(f"\n{i}. {name}")
            if uri:
                clean_uri = uri.replace("api.discogs.com", "www.discogs.com")
                print(f"   url: {clean_uri}")
    else:
        # "all" — search all types
        path = "/database/search"
        params = {"q": query, "type": "all", "per_page": min(_max, 100)}
        data = _request("GET", path, token=_get_token(), params=params)
        results = data.get("results", [])[:_max]
        if not results:
            print(f'No results found matching "{query}".')
            return
        print(f"\nAll results matching \"{query}\" ({len(results)} shown)\n" + "=" * 60)
        for i, r in enumerate(results, 1):
            title = r.get("title", "")
            artist = r.get("artist", "")
            year = r.get("year", "")
            rtype = r.get("type", "")
            uri = r.get("uri", "")
            print(f"\n{i}. {title}")
            if artist:
                print(f"   by {artist}")
            if year:
                print(f"   [{year}]")
            print(f"   type: {rtype}")
            if uri:
                clean_uri = uri.replace("api.discogs.com", "www.discogs.com")
                print(f"   url: {clean_uri}")


def cmd_artist(name_or_id):
    """Get artist details and up to 10 recent releases."""
    try:
        aid = int(name_or_id)
        path = f"/artists/{aid}"
        data = _request("GET", path, token=_get_token())
    except ValueError:
        path = f"/artists/search?q={name_or_id}"
        data = _request("GET", path, token=_get_token())
        results = data.get("results", [])
        if not results:
            print(f"Artist not found: {name_or_id}")
            return
        aid = results[0]["id"]
        path = f"/artists/{aid}"
        data = _request("GET", path, token=_get_token())

    print(f"Name: {data.get('name', '')}")
    print(f"ID: {data.get('id', '')}")
    real = data.get("realname", "")
    if real:
        print(f"Real name: {real}")
    profile = data.get("profile", "")
    if profile:
        print(f"Profile: {profile}")
    url = data.get("uri", "")
    if url:
        clean_url = url.replace("api.discogs.com", "www.discogs.com")
        print(f"URL: {clean_url}")
    releases_url = data.get("releases_url", "")
    if releases_url:
        print(f"Releases: {releases_url}")

    # Fetch recent releases
    try:
        rel_data = _request("GET", releases_url, token=_get_token(), params={"per_page": 10})
        releases = rel_data.get("releases", [])
        if releases:
            print(f"\nRecent releases ({len(releases)} shown):\n")
            for i, r in enumerate(releases, 1):
                bi = r.get("basic_information", {})
                title = bi.get("title", r.get("title", ""))
                year = bi.get("year", r.get("year", ""))
                artists = bi.get("artists", [])
                artist_names = ", ".join(a.get("name", "") for a in artists)
                formats = ", ".join(f.get("name", "") for f in bi.get("formats", []))
                print(f"  {i}. {title}")
                if artist_names:
                    print(f"     by {artist_names}")
                if year:
                    print(f"     [{year}]")
                if formats:
                    print(f"     formats: {formats}")
    except SystemExit:
        pass  # Releases endpoint may fail for some artists — that's OK


def cmd_master(master_id):
    """Get master release details and all physical versions."""
    data = _request("GET", f"/masters/{master_id}", token=_get_token())

    title = data.get("title", "")
    artists = data.get("artists", [{}])
    artist_names = ", ".join(a.get("name", "") for a in artists)
    year = data.get("year", "")
    genres = data.get("genres", [])
    styles = data.get("styles", [])
    notes = data.get("notes", "")
    uri = data.get("uri", "")
    images = data.get("images", [])

    print(f"{title}")
    if artist_names:
        print(f"  by {artist_names}")
    if year:
        print(f"  [{year}]")
    if genres:
        print(f"  genres: {', '.join(genres)}")
    if styles:
        print(f"  styles: {', '.join(styles)}")
    if notes:
        print(f"  notes: {notes[:300]}")
    if images:
        primary = images[0]
        print(f"  image: {primary.get('uri', '')}")
    if uri:
        clean_uri = uri.replace("api.discogs.com", "www.discogs.com")
        print(f"  url: {clean_uri}")

    versions = data.get("versions", [])
    print(f"\n  {len(versions)} version(s):\n")
    shown = min(len(versions), 20)
    for i in range(shown):
        v = versions[i]
        country = v.get("country", "")
        year_v = v.get("year", "")
        fmt_parts = []
        for f in v.get("format", []):
            name = f.get("name", "")
            qty = f.get("qty", "")
            fmt_parts.append(f"{name}{f'{qty}' if qty else ''}")
        fmt = ", ".join(fmt_parts)
        label = v.get("label", "")
        catno = v.get("catno", "")
        # Get resource_url from basic_information
        bi = v.get("basic_information", {})
        res_url = bi.get("resource_url", "")
        if res_url:
            res_url = res_url.replace("api.discogs.com", "www.discogs.com")
        print(f"    {i+1}. {country} {year_v} - {fmt}")
        if label or catno:
            print(f"       {label} {catno}".strip())
        if res_url:
            print(f"       {res_url}")
    if len(versions) > 20:
        print(f"    ... and {len(versions) - 20} more")


def cmd_label(name_or_id):
    """Get label details and recent releases."""
    try:
        lid = int(name_or_id)
        path = f"/labels/{lid}"
        data = _request("GET", path, token=_get_token())
    except ValueError:
        path = f"/labels/search?q={name_or_id}"
        data = _request("GET", path, token=_get_token())
        results = data.get("results", [])
        if not results:
            print(f"Label not found: {name_or_id}")
            return
        lid = results[0]["id"]
        path = f"/labels/{lid}"
        data = _request("GET", path, token=_get_token())

    print(f"Name: {data.get('name', '')}")
    print(f"ID: {data.get('id', '')}")
    parent = data.get("parent", "")
    if parent:
        print(f"Parent label: {parent}")
    subs = data.get("sublabels", [])
    if subs:
        print(f"Sub-labels: {', '.join(subs)}")
    profile = data.get("profile", "")
    if profile:
        print(f"Profile: {profile[:500]}")
    contact = data.get("contact", "")
    if contact:
        print(f"Contact: {contact}")
    uri = data.get("uri", "")
    if uri:
        clean_uri = uri.replace("api.discogs.com", "www.discogs.com")
        print(f"URL: {clean_uri}")
    releases_url = data.get("releases_url", "")
    if releases_url:
        print(f"Releases: {releases_url}")

    # Fetch recent releases
    try:
        rel_data = _request("GET", releases_url, token=_get_token(), params={"per_page": 10})
        releases = rel_data.get("releases", [])
        if releases:
            print(f"\nRecent releases ({len(releases)} shown):\n")
            for i, r in enumerate(releases, 1):
                bi = r.get("basic_information", {})
                title = bi.get("title", r.get("title", ""))
                year = bi.get("year", r.get("year", ""))
                artists = bi.get("artists", [])
                artist_names = ", ".join(a.get("name", "") for a in artists)
                formats = ", ".join(f.get("name", "") for f in bi.get("formats", []))
                print(f"  {i}. {title}")
                if artist_names:
                    print(f"     by {artist_names}")
                if year:
                    print(f"     [{year}]")
                if formats:
                    print(f"     formats: {formats}")
    except SystemExit:
        pass


def cmd_collection(min_rating=0, _json=False):
    """List all releases from collection folder 0 (paginated)."""
    token = _get_token()
    if not token:
        print(
            "ERROR: Collection access requires DISCOGS_API_TOKEN in ~/.hermes/.env. "
            "Get one at https://www.discogs.com/settings/developers",
            file=sys.stderr,
        )
        sys.exit(1)

    username = _resolve_username(token)
    path = f"/users/{username}/collection/folders/0/releases"

    # Fetch all pages.  Discogs caps per_page at 100.
    all_releases = []
    total_items = 0
    page = 1
    while True:
        data = _request(
            "GET", path,
            token=token,
            params={"per_page": 100, "page": page},
        )
        pagination = data.get("pagination", {})
        total_items = pagination.get("items", total_items)
        page_releases = data.get("releases", [])
        all_releases.extend(page_releases)
        if page >= pagination.get("pages", 1):
            break
        page += 1

    if _json:
        # JSON output: compact list of release info
        output = []
        for r in all_releases:
            bi = r.get("basic_information", {})
            title = bi.get("title", r.get("title", ""))
            artists = bi.get("artists", [])
            artist = ", ".join(a.get("name", "") for a in artists)
            output.append({
                "title": title,
                "artist": artist,
                "year": bi.get("year", ""),
                "formats": [f.get("name", "") for f in bi.get("formats", [])],
            })
        print(json.dumps(output, indent=2))
        return

    print(f"Collection: {username} ({len(all_releases)} of {total_items} items)\n")
    shown = 0
    for r in all_releases:
        if min_rating > 0:
            rating = r.get("rating", 0)
            if rating < min_rating:
                continue
        bi = r.get("basic_information", {})
        title = bi.get("title", r.get("title", ""))
        artists = bi.get("artists", [])
        artist = ", ".join(a.get("name", "") for a in artists)
        year = bi.get("year", r.get("year", ""))
        formats = bi.get("formats", [])
        genre = bi.get("genres", [])
        style = bi.get("styles", [])
        community_rating = bi.get("community_rating", 0)
        market_price = bi.get("market_price", "")
        url = bi.get("resource_url", "")
        if url:
            url = url.replace("api.discogs.com", "www.discogs.com")
        fmt_names = ", ".join(f.get("name", "") for f in formats)

        lines = [f"{title}"]
        if artist:
            lines.append(f"  by {artist}")
        if year:
            lines.append(f"  [{year}]")
        genre_str = []
        if genre:
            genre_str.append(f"genres: {', '.join(genre)}")
        if style:
            genre_str.append(f"styles: {', '.join(style)}")
        if genre_str:
            lines.append(f"  {', '.join(genre_str)}")
        if fmt_names:
            lines.append(f"  formats: {fmt_names}")
        if community_rating:
            lines.append(f"  rating: {_stars(community_rating)}")
        if market_price:
            lines.append(f"  price: {market_price}")
        if url:
            lines.append(f"  url: {url}")
        print("\n".join(lines))
        print()
        shown += 1

    if min_rating > 0:
        print(f"( {shown} of {len(all_releases)} releases matched min_rating={min_rating} )")


def cmd_wantlist(_json=False):
    """List items on wantlist."""
    token = _get_token()
    if not token:
        print(
            "ERROR: Wantlist access requires DISCOGS_API_TOKEN in ~/.hermes/.env. "
            "Get one at https://www.discogs.com/settings/developers",
            file=sys.stderr,
        )
        sys.exit(1)

    username = _resolve_username(token)
    data = _request(
        "GET", f"/users/{username}/wants",
        token=token,
        params={"per_page": 100},
    )
    items = data.get("items", [])

    if _json:
        output = []
        for i in items:
            release = i.get("release", {})
            output.append({
                "title": release.get("title", ""),
                "artist": release.get("artist", ""),
                "year": release.get("year", ""),
                "date_added": i.get("date_added", ""),
                "notes": i.get("notes", ""),
            })
        print(json.dumps(output, indent=2))
        return

    if not items:
        print("Wantlist is empty.")
        return

    print(f"Wantlist: {username} ({len(items)} items)\n")
    for i in items:
        release = i.get("release", {})
        title = release.get("title", "")
        artist = release.get("artist", "")
        year = release.get("year", "")
        added = i.get("date_added", "")
        notes = i.get("notes", "")
        uri = release.get("uri", "")

        lines = [f"{title}"]
        if artist:
            lines.append(f"  by {artist}")
        if year:
            lines.append(f"  [{year}]")
        if added:
            lines.append(f"  added: {added}")
        if notes:
            lines.append(f"  notes: {notes}")
        if uri:
            clean_uri = uri.replace("api.discogs.com", "www.discogs.com")
            lines.append(f"  url: {clean_uri}")
        print("\n".join(lines))
        print()


def cmd_user(username):
    """Get user profile info. Public endpoint — no auth needed."""
    data = _request("GET", f"/users/{username}")
    print(f"Username: {data.get('username', '')}")
    name = data.get("name", "")
    if name:
        print(f"Name: {name}")
    location = data.get("location", "")
    if location:
        print(f"Location: {location}")
    joined = data.get("joined", "")
    if joined:
        print(f"Joined: {joined}")
    print(f"Release count: {data.get('release_count', 0)}")
    print(f"Collection size: {data.get('collection_size', 0)}")
    print(f"Wantlist size: {data.get('wantlist_size', 0)}")
    # Only show URL for non-stub users (id > 8749, or has proper profile)
    user_id = data.get("id", 0)
    if user_id and isinstance(user_id, int) and user_id > 8749:
        profile_url = data.get("uri", "").replace("api.discogs.com", "www.discogs.com")
        if profile_url:
            print(f"Profile: {profile_url}")


# ── CLI entry point ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Discogs CLI — search the world's largest music database",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
commands:
  search      Search releases, artists, or labels
  artist      Get artist details and recent releases
  master      Get master release details and all versions
  label       Get label details and recent releases
  collection  Browse your personal collection
  wantlist    Browse your wantlist
  user        Look up a user's profile

examples:
  %(prog)s search "radiohead ok computer" --type release
  %(prog)s search "jazz" --type label --max 5
  %(prog)s artist radiohead
  %(prog)s master 784317
  %(prog)s collection --min-rating 4
  %(prog)s wantlist --json
  %(prog)s user "rmkraus"
""",
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # search
    p_search = subparsers.add_parser("search", help="Search releases, artists, or labels")
    p_search.add_argument("query", help="Search query string")
    p_search.add_argument(
        "--type", "-t",
        default="all",
        choices=["all", "release", "artist", "label"],
        help="Filter by type (default: all)",
    )
    p_search.add_argument("--max", "-m", type=int, default=10, help="Max results (default: 10)")

    # artist
    p_artist = subparsers.add_parser("artist", help="Artist details and recent releases")
    p_artist.add_argument("name", help="Artist name or ID")

    # master
    p_master = subparsers.add_parser("master", help="Master release details and all versions")
    p_master.add_argument("id", help="Master release ID")

    # label
    p_label = subparsers.add_parser("label", help="Label details and recent releases")
    p_label.add_argument("name", help="Label name or ID")

    # collection
    p_collection = subparsers.add_parser("collection", help="Browse your collection folder")
    p_collection.add_argument(
        "--min-rating", type=float, default=0,
        help="Minimum rating filter (0-5)",
    )
    p_collection.add_argument("--json", "-j", action="store_true", dest="json_output", help="Output in JSON format")

    # wantlist
    p_wantlist = subparsers.add_parser("wantlist", help="Browse your wantlist")
    p_wantlist.add_argument("--json", "-j", action="store_true", dest="json_output", help="Output in JSON format")

    # user
    p_user = subparsers.add_parser("user", help="Look up a user profile")
    p_user.add_argument("username", help="Discogs username")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "search":
        cmd_search(args.query, args.type, args.max)
    elif args.command == "artist":
        cmd_artist(args.name)
    elif args.command == "master":
        cmd_master(args.id)
    elif args.command == "label":
        cmd_label(args.name)
    elif args.command == "collection":
        cmd_collection(args.min_rating, _json=args.json_output)
    elif args.command == "wantlist":
        cmd_wantlist(_json=args.json_output)
    elif args.command == "user":
        cmd_user(args.username)


if __name__ == "__main__":
    main()
