# discogs-cli

Discogs music database CLI tool.

Search releases, artists, master releases, and labels. Browse your personal collection and wantlist. Query user profiles — all powered by the [Discogs API v2](https://www.discogs.com/developers).

## Install

Install with pipx (recommended) or pip:

```bash
# With pipx
pipx install discogs-cli

# With pip
pip install discogs-cli
```

## Setup

Get a **Discogs API token** (Personal Access Token) from your [Developer Settings](https://www.discogs.com/settings/developers).

Store it in `~/.hermes/.env`:

```
DISCOGS_API_TOKEN=your_token_here
DISCOGS_USER_AGENT=discogs-cli/0.1.0 +https://github.com/rmkraus/discogs-cli
```

> **Note:** Use `Discogs token=<PAT>` as the auth header, **NOT** `Bearer <PAT>`. The CLI handles this automatically, but if you ever curl directly, use the `Discogs token=...` scheme.

## Usage

### Search

```bash
# Search all (releases, artists, labels)
discogs search "radiohead"

# Filter by type
discogs search "ok computer" --type release
discogs search "jazz" --type label --max 5
discogs search "rock" --type artist --max 10
```

### Artist

```bash
discogs artist radiohead
discogs artist 17398    # by ID
```

Returns name, real name, profile, and recent releases.

### Master Release

```bash
discogs master 784317    # OK Computer
```

Returns title, artists, genres, styles, notes, cover image, and all physical versions (country, year, format, label, catalog number).

### Label

```bash
discogs label "tunecore"
discogs label 123        # by ID
```

Returns label name, parent, sub-labels, profile, contacts, and recent releases.

### Collection

```bash
discogs collection                  # all releases (paginated)
discogs collection --min-rating 4   # only 4+ rated
discogs collection --json           # raw JSON output
```

Returns **all** releases from your collection folder, fetched across all pages. Shows title, year, formats, genres, styles, community rating, marketplace price, and Discogs URL.

### Wantlist

```bash
discogs wantlist
discogs wantlist --json
```

Returns items you want to buy, with date added and notes.

### User Profile

```bash
discogs user "rmkraus"
```

Returns username, name, location, join date, release count, collection size, and wantlist size.

## All flags

| Flag | Description | Example |
|------|-------------|---------|
| `search` | Search releases, artists, labels | `discogs search "query"` |
| `--type`, `-t` | Search type filter | `--type release` |
| `--max`, `-m` | Max results (default: 10) | `--max 20` |
| `--min-rating` | Minimum rating filter for collection | `--min-rating 4` |
| `--json`, `-j` | Raw JSON output (collection, wantlist) | `discogs collection --json` |

## Output format

Results are presented with:

- **Release title** first, always visible
- **Artist** in "by Artist Name" format
- **Year** in brackets: `[1997]`
- **Genres/styles** as comma-separated lists
- **Community rating** as stars: `4.2/5 ★★★★☆`
- **Marketplace price** when available: `$12.99`
- **Clickable Discogs URL** for the Discogs page

## Error handling

- **Invalid/expired token:** Clear error message with link to regenerate at `https://www.discogs.com/settings/developers`
- **Network errors:** Script exits with error message to stderr
- **Empty results:** Prints "No X found matching..."
- **Missing requests:** Helpful message to install with `pip install requests`
- **Progress output** goes to stderr, clean results go to stdout (good for piping)

## Repository

- **GitHub**: `https://github.com/rmkraus/discogs-cli`
- **License**: MIT
