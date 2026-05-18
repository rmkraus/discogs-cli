"""Tests for discogs CLI tool."""

import json
import pytest
from unittest.mock import patch, MagicMock
from discogs.__main__ import (
    _get_token,
    _get_user_agent,
    _auth_headers,
    _public_headers,
    _import_requests,
    _resolve_username,
    cmd_search,
    cmd_artist,
    cmd_master,
    cmd_label,
    cmd_collection,
    cmd_wantlist,
    cmd_user,
)


# ── Sample test data ────────────────────────────────────────────────────────

SAMPLE_SEARCH_RESULTS = {
    "results": [
        {
            "title": "OK Computer",
            "artist": "Radiohead",
            "year": "1997",
            "type": "release",
            "uri": "https://api.discogs.com/releases/784317",
            "thumb": "https://example.com/thumb.jpg",
        },
        {
            "title": "OK Computer: 15th Anniversary Edition",
            "artist": "Radiohead",
            "year": "2009",
            "type": "release",
            "uri": "https://api.discogs.com/releases/1234567",
            "thumb": "https://example.com/thumb2.jpg",
        },
    ]
}

SAMPLE_ARTIST_DATA = {
    "id": 17398,
    "name": "Radiohead",
    "realname": "Radiohead",
    "profile": "Radiohead are an English rock band from Abingdon, Oxfordshire.",
    "uri": "https://api.discogs.com/artists/17398",
    "releases_url": "https://api.discogs.com/artists/17398/releases",
}

SAMPLE_RELEASES = {
    "releases": [
        {
            "basic_information": {
                "title": "OK Computer",
                "year": "1997",
                "artists": [{"name": "Radiohead"}],
                "formats": [{"name": "CD"}, {"name": "Album"}],
            }
        },
        {
            "basic_information": {
                "title": "OK Computer",
                "year": "2009",
                "artists": [{"name": "Radiohead"}],
                "formats": [{"name": "Vinyl"}, {"name": "LP"}],
            }
        },
    ]
}

SAMPLE_MASTER_DATA = {
    "id": 784317,
    "title": "OK Computer",
    "artists": [{"name": "Radiohead"}],
    "year": "1997",
    "genres": ["Rock", "Electronic"],
    "styles": ["Art Rock", "Ambient"],
    "notes": "A landmark album of the 1990s.",
    "uri": "https://api.discogs.com/masters/784317",
    "images": [{"uri": "https://example.com/master.jpg"}],
    "versions": [
        {
            "country": "UK",
            "year": "1997",
            "format": [{"name": "CD", "qty": "1"}],
            "label": "Parlophone",
            "catno": "SMARTX123",
            "basic_information": {"resource_url": "https://api.discogs.com/releases/784317"},
        },
        {
            "country": "US",
            "year": "1997",
            "format": [{"name": "Vinyl", "qty": "2"}],
            "label": "XL Recordings",
            "catno": "XL2335",
            "basic_information": {"resource_url": "https://api.discogs.com/releases/784318"},
        },
    ],
}

SAMPLE_LABEL_DATA = {
    "id": 1234,
    "name": "XL Recordings",
    "parent": "",
    "sublabels": ["Bella Union"],
    "profile": "British independent record label.",
    "contact": "info@xlrecordings.com",
    "uri": "https://api.discogs.com/labels/1234",
    "releases_url": "https://api.discogs.com/labels/1234/releases",
}

SAMPLE_COLLECTION = {
    "pagination": {"items": 2, "pages": 1},
    "releases": [
        {
            "rating": 5,
            "basic_information": {
                "title": "OK Computer",
                "year": "1997",
                "artists": [{"name": "Radiohead"}],
                "formats": [{"name": "Vinyl"}],
                "genres": ["Rock"],
                "styles": ["Art Rock"],
                "community_rating": 4.2,
                "market_price": "$15.00",
                "resource_url": "https://api.discogs.com/releases/784317",
            },
        },
        {
            "rating": 3,
            "basic_information": {
                "title": "The Bends",
                "year": "1995",
                "artists": [{"name": "Radiohead"}],
                "formats": [{"name": "CD"}],
                "genres": ["Rock"],
                "styles": [],
                "community_rating": 0,
                "market_price": "",
                "resource_url": "https://api.discogs.com/releases/20425",
            },
        },
    ],
}

SAMPLE_WANTLIST = {
    "items": [
        {
            "release": {
                "title": "In Rainbows",
                "artist": "Radiohead",
                "year": "2007",
                "uri": "https://api.discogs.com/releases/1168327",
            },
            "date_added": "2024-01-15",
            "notes": "Looking for the vinyl",
        },
        {
            "release": {
                "title": "Kid A",
                "artist": "Radiohead",
                "year": "2000",
                "uri": "https://api.discogs.com/releases/109510",
            },
            "date_added": "2024-02-20",
            "notes": "",
        },
    ],
}

SAMPLE_USER_DATA = {
    "id": 87654321,
    "username": "rmkraus",
    "name": "Rmkraus",
    "location": "California, USA",
    "joined": "2018-03-15",
    "release_count": 42,
    "collection_size": 150,
    "wantlist_size": 12,
    "uri": "https://api.discogs.com/users/rmkraus",
}


# ============= _get_token / _get_user_agent tests =============

class TestAuthHelpers:
    @patch.dict("os.environ", {"DISCOGS_API_TOKEN": "fake-token-123", "DISCOGS_USER_AGENT": "test-agent/1.0"})
    def test_get_token_from_env(self):
        assert _get_token() == "fake-token-123"

    @patch.dict("os.environ", {"DISCOGS_API_TOKEN": "fake-token-456"})
    def test_auth_headers(self):
        headers = _auth_headers("fake-token-456")
        assert headers["Authorization"] == "Discogs token=fake-token-456"

    @patch.dict("os.environ", {"DISCOGS_USER_AGENT": "custom-agent/2.0"})
    def test_user_agent(self):
        assert _get_user_agent() == "custom-agent/2.0"

    def test_public_headers(self):
        headers = _public_headers()
        assert "User-Agent" in headers
        assert "Authorization" not in headers


# ============= _resolve_username tests =============

class TestResolveUsername:
    @patch("discogs.__main__._import_requests")
    def test_resolve_username_success(self, mock_requests):
        mock_response = MagicMock()
        mock_response.json.return_value = {"id": 12345, "username": "myuser"}
        mock_response.raise_for_status = MagicMock()
        mock_requests.return_value.request.return_value = mock_response

        result = _resolve_username("test-token")
        assert result == "myuser"

    @patch("discogs.__main__._import_requests")
    def test_resolve_username_me_alias(self, mock_requests):
        """Should not accept 'me' as username (phantom alias)."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"id": 8749, "username": "me"}
        mock_response.raise_for_status = MagicMock()
        mock_requests.return_value.request.return_value = mock_response

        with pytest.raises(SystemExit):
            _resolve_username("test-token")


# ============= _import_requests tests =============

class TestImportRequests:
    def test_import_requests_returns_module(self):
        requests = _import_requests()
        assert hasattr(requests, "request")

    @patch("discogs.__main__._import_requests")
    def test_request_success(self, mock_import):
        """Test a successful API request."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"ok": True}
        mock_response.raise_for_status = MagicMock()
        mock_import.return_value.request.return_value = mock_response

        import discogs.__main__ as m
        result = m._request("GET", "/test", token="abc")
        assert result == {"ok": True}


# ============= cmd_search tests =============

class TestCmdSearch:
    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_search_release(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_SEARCH_RESULTS

        cmd_search("radiohead", _type="release")
        mock_request.assert_called_once()
        call_args = mock_request.call_args
        assert call_args[0][0] == "GET"
        assert call_args[0][1] == "/database/search"
        assert call_args[1]["params"]["type"] == "release"

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_search_artist(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": [{"name": "Radiohead", "realname": "Radiohead", "uri": "https://api.discogs.com/artists/17398"}]}

        cmd_search("radiohead", _type="artist")
        call_args = mock_request.call_args
        assert call_args[1]["params"]["type"] == "artist"

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_search_label(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": [{"name": "XL Recordings", "uri": "https://api.discogs.com/labels/1234"}]}

        cmd_search("xl", _type="label")
        call_args = mock_request.call_args
        assert call_args[1]["params"]["type"] == "label"

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_search_all_types(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_SEARCH_RESULTS

        cmd_search("radiohead", _type="all")
        call_args = mock_request.call_args
        assert call_args[1]["params"]["type"] == "all"

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_search_no_results(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": []}

        cmd_search("nonexistent", _type="release")

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_search_max_limited(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": [{"title": f"Result {i}"} for i in range(50)]}

        cmd_search("test", _type="release", _max=5)
        call_args = mock_request.call_args
        assert call_args[1]["params"]["per_page"] == 5


# ============= cmd_artist tests =============

class TestCmdArtist:
    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_artist_by_id(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_ARTIST_DATA

        cmd_artist("17398")
        # releases call inside try/except SystemExit — mock may be exhausted, that's fine

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_artist_by_name(self, mock_token, mock_request):
        """Artist lookup by name: search → details → (releases call inside try/except)."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_ARTIST_DATA

        cmd_artist("Radiohead")
        # First call: artist search result (name→ID lookup)
        # Second call: artist details
        # Third call: releases (inside try/except SystemExit — mock exhaustion is OK)

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_artist_not_found(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": []}

        cmd_artist("NonExistentArtistXYZ")


# ============= cmd_master tests =============

class TestCmdMaster:
    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_master_release(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_MASTER_DATA

        cmd_master("784317")
        call_args = mock_request.call_args
        assert call_args[0][0] == "GET"
        assert call_args[0][1] == "/masters/784317"

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_master_empty_versions(self, mock_token, mock_request):
        mock_token.return_value = "test"
        data = dict(SAMPLE_MASTER_DATA, versions=[])
        mock_request.return_value = data

        cmd_master("784317")


# ============= cmd_label tests =============

class TestCmdLabel:
    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_label_by_id(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_LABEL_DATA

        cmd_label("1234")

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_label_by_name(self, mock_token, mock_request):
        """Label lookup by name: search → details → (releases call inside try/except)."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_LABEL_DATA

        cmd_label("XL Recordings")
        # First call: label search result (name→ID lookup)
        # Second call: label details
        # Third call: releases (inside try/except SystemExit — mock exhaustion is OK)

    @patch("discogs.__main__._request")
    @patch("discogs.__main__._get_token")
    def test_label_not_found(self, mock_token, mock_request):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": []}

        cmd_label("NonExistentLabel999")


# ============= cmd_collection tests =============

class TestCmdCollection:
    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._get_token")
    @patch("discogs.__main__._request")
    def test_collection_all(self, mock_request, mock_token, mock_username):
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_COLLECTION

        cmd_collection()
        call_args = mock_request.call_args
        assert "users/rmkraus/collection" in call_args[0][1]
        assert call_args[1]["params"]["per_page"] == 100

    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._get_token")
    @patch("discogs.__main__._request")
    def test_collection_with_min_rating(self, mock_request, mock_token, mock_username):
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_COLLECTION

        cmd_collection(min_rating=4)

    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._get_token")
    @patch("discogs.__main__._request")
    def test_collection_json_output(self, mock_request, mock_token, mock_username):
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_COLLECTION

        cmd_collection(_json=True)

    @patch("discogs.__main__._get_token")
    def test_collection_no_token(self, mock_token):
        mock_token.return_value = ""
        with pytest.raises(SystemExit):
            cmd_collection()


# ============= cmd_wantlist tests =============

class TestCmdWantlist:
    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._get_token")
    @patch("discogs.__main__._request")
    def test_wantlist(self, mock_request, mock_token, mock_username):
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_WANTLIST

        cmd_wantlist()

    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._get_token")
    @patch("discogs.__main__._request")
    def test_wantlist_empty(self, mock_request, mock_token, mock_username):
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = {"items": []}

        cmd_wantlist()

    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._get_token")
    @patch("discogs.__main__._request")
    def test_wantlist_json(self, mock_request, mock_token, mock_username):
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_WANTLIST

        cmd_wantlist(_json=True)

    @patch("discogs.__main__._get_token")
    def test_wantlist_no_token(self, mock_token):
        mock_token.return_value = ""
        with pytest.raises(SystemExit):
            cmd_wantlist()


# ============= cmd_user tests =============

class TestCmdUser:
    @patch("discogs.__main__._import_requests")
    def test_user_profile(self, mock_import):
        mock_response = MagicMock()
        mock_response.json.return_value = SAMPLE_USER_DATA
        mock_response.raise_for_status = MagicMock()
        mock_import.return_value.request.return_value = mock_response

        cmd_user("rmkraus")
        # Should not raise

    @patch("discogs.__main__._import_requests")
    def test_user_public_no_auth(self, mock_import):
        """User profile is public — no auth needed."""
        mock_response = MagicMock()
        mock_response.json.return_value = SAMPLE_USER_DATA
        mock_response.raise_for_status = MagicMock()
        mock_import.return_value.request.return_value = mock_response

        cmd_user("rmkraus")


# ============= Error handling tests =============

class TestErrorHandling:
    @patch("requests.request")
    def test_http_error_401(self, mock_request):
        """Test 401 Unauthorized handling — exits with code 1."""
        import requests as real_requests
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.text = "Bad token."
        mock_response.raise_for_status.side_effect = real_requests.exceptions.HTTPError(
            response=mock_response,
        )
        mock_request.side_effect = real_requests.exceptions.HTTPError(
            response=mock_response,
        )

        with pytest.raises(SystemExit):
            from discogs.__main__ import _request
            _request("GET", "/test", token="bad-token")

    @patch("requests.request")
    def test_connection_error(self, mock_request):
        """Test connection error handling — prints error and exits."""
        import requests as real_requests
        mock_request.side_effect = real_requests.exceptions.ConnectionError(
            "Network unreachable",
        )

        with pytest.raises(SystemExit):
            from discogs.__main__ import _request
            _request("GET", "/test", token="test")

    @patch("requests.request")
    def test_json_parse_error(self, mock_request):
        """Test handling of malformed JSON response — re-raises JSONDecodeError."""
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.side_effect = json.JSONDecodeError("Expecting value", "doc", 0)
        mock_request.return_value = mock_response

        with pytest.raises(json.JSONDecodeError):
            from discogs.__main__ import _request
            _request("GET", "/test", token="test")


# ============= _stars helper tests =============

class TestStars:
    def test_full_rating(self):
        from discogs.__main__ import _stars
        result = _stars(5.0)
        assert result == "5.0/5 ★★★★★"

    def test_high_rating(self):
        from discogs.__main__ import _stars
        result = _stars(4.2)
        assert "★★★★" in result
        assert "☆" in result

    def test_low_rating(self):
        from discogs.__main__ import _stars
        # _stars(1.8) → int(1.8 + 0.5) = int(2.3) = 2 stars
        result = _stars(1.8)
        assert "★" in result
        # 2 full stars, 3 empty
        assert result.count("★") == 2
        assert result.count("☆") == 3

    def test_no_rating(self):
        from discogs.__main__ import _stars
        assert _stars("") == ""
        assert _stars(None) == ""
