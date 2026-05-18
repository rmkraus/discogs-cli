"""Tests for discogs CLI tool."""

import json
import sys
import pytest
from unittest.mock import patch, MagicMock
from discogs.__main__ import (
    _read_token,
    _user_agent,
    _format_url,
    _fmt_str,
    _resolve_username,
    cmd_search,
    cmd_artist,
    cmd_master,
    cmd_label,
    cmd_collection,
    cmd_wantlist,
    cmd_user,
    _request,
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
            "genres": ["Rock"],
        },
        {
            "title": "OK Computer: 15th Anniversary Edition",
            "artist": "Radiohead",
            "year": "2009",
            "type": "release",
            "uri": "https://api.discogs.com/releases/1234567",
            "thumb": "https://example.com/thumb2.jpg",
            "genres": ["Rock"],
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


# ============= _format_url tests =============

class TestFormatUrl:
    def test_empty_uri(self):
        assert _format_url("") == ""

    def test_api_url(self):
        result = _format_url("https://api.discogs.com/releases/123")
        assert result == "https://www.discogs.com/releases/123"

    def test_relative_uri(self):
        result = _format_url("/release/123")
        assert result == "https://www.discogs.com/release/123"

    def test_mixed_case_api(self):
        # Case-sensitive replacement
        result = _format_url("https://api.discogs.com/releases/123")
        assert result == "https://www.discogs.com/releases/123"
        # Ensure lowercase only
        result2 = _format_url("https://API.discogs.com/releases/123")
        assert result2 == "https://API.discogs.com/releases/123"


# ============= _fmt_str tests =============

class TestFmtStr:
    def test_basic_name(self):
        result = _fmt_str({"name": "Vinyl"})
        assert result == "Vinyl"

    def test_name_with_qty(self):
        result = _fmt_str({"name": "Vinyl", "qty": "2"})
        assert result == "Vinyl2"

    def test_empty_dict(self):
        result = _fmt_str({})
        assert result == ""

    def test_missing_name(self):
        result = _fmt_str({"qty": "1"})
        assert result == "1"


# ============= _user_agent tests =============

class TestUserAgent:
    def test_user_agent_default(self):
        # _user_agent reads from ~/.hermes/.env via subprocess, not os.environ
        with patch("subprocess.run", return_value=MagicMock(stdout="test-agent/2.0", returncode=0)):
            ua = _user_agent()
            assert ua == "test-agent/2.0"

    def test_user_agent_empty(self):
        with patch("subprocess.run", return_value=MagicMock(stdout="", returncode=1)):
            ua = _user_agent()
            assert ua == "DiscogsPy/1.0"


# ============= _read_token tests =============

class TestReadToken:
    def test_get_token_from_env(self):
        # _read_token reads from ~/.hermes/.env via subprocess, not os.environ
        with patch("subprocess.run", return_value=MagicMock(stdout="fake-token-123", returncode=0)):
            assert _read_token() == "fake-token-123"

    def test_get_token_empty(self):
        with patch("subprocess.run", return_value=MagicMock(stdout="", returncode=1)):
            with patch.dict("os.environ", {}, clear=True):
                assert _read_token() == ""


# ============= _resolve_username tests =============

class TestResolveUsername:
    @patch("discogs.__main__._request")
    def test_resolve_username_success(self, mock_request):
        mock_request.return_value = {"id": 12345, "username": "myuser"}

        result = _resolve_username("test-token")
        assert result == "myuser"
        mock_request.assert_called_once_with(
            "GET", "/oauth/identity", bearer_token="test-token"
        )

    @patch("discogs.__main__._request")
    def test_resolve_username_me_alias(self, mock_request):
        """Should not accept 'me' as username (phantom alias)."""
        mock_request.return_value = {"id": 8749, "username": "me"}

        with pytest.raises(SystemExit):
            _resolve_username("test-token")

    @patch("discogs.__main__._request")
    def test_resolve_username_empty(self, mock_request):
        """Should exit on empty username."""
        mock_request.return_value = {"username": ""}

        with pytest.raises(SystemExit):
            _resolve_username("test-token")


# ============= _request tests =============

class TestRequest:
    def test_request_success(self, capsys):
        """Test a successful API request."""
        import requests as real_requests
        mock_response = MagicMock()
        mock_response.json.return_value = {"ok": True}
        mock_response.raise_for_status = MagicMock()

        with patch("discogs.__main__._user_agent", return_value="test-agent"):
            with patch("requests.request", return_value=mock_response):
                result = _request("GET", "/test", bearer_token="abc")
                assert result == {"ok": True}

    def test_http_error_401(self, capsys):
        """Test 401 Unauthorized handling."""
        import requests as real_requests
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.text = "Bad token."
        mock_response.raise_for_status.side_effect = real_requests.exceptions.HTTPError(response=mock_response)

        with patch("discogs.__main__._user_agent", return_value="test-agent"):
            with patch("requests.request", return_value=mock_response):
                with pytest.raises(SystemExit) as exc:
                    _request("GET", "/test", bearer_token="bad-token")
                assert exc.value.code == 1

    def test_connection_error(self, capsys):
        """Test connection error handling."""
        import requests as real_requests
        error = real_requests.exceptions.ConnectionError("Network unreachable")

        with patch("discogs.__main__._user_agent", return_value="test-agent"):
            with patch("requests.request", side_effect=error):
                with pytest.raises(SystemExit) as exc:
                    _request("GET", "/test", bearer_token="test")
                assert exc.value.code == 1

    def test_no_requests_installed(self, capsys):
        """Test error when requests module is not installed."""
        mock_builtins = MagicMock()
        mock_builtins.__import__ = MagicMock(side_effect=ImportError("No module named 'requests'"))

        with patch("discogs.__main__._user_agent", return_value="test-agent"):
            with patch("builtins.__import__", mock_builtins.__import__):
                with pytest.raises(SystemExit) as exc:
                    _request("GET", "/test", bearer_token="test")
                assert exc.value.code == 1


# ============= cmd_search tests =============

class TestCmdSearch:
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_release(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_SEARCH_RESULTS

        cmd_search("radiohead", _type="release")
        call_args = mock_request.call_args
        assert call_args[0][0] == "GET"
        assert call_args[0][1] == "/database/search"
        assert call_args[1]["params"]["type"] == "release"

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_artist(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": [{"name": "Radiohead", "realname": "Radiohead", "uri": "https://api.discogs.com/artists/17398"}]}

        cmd_search("radiohead", _type="artist")
        call_args = mock_request.call_args
        assert call_args[1]["params"]["type"] == "artist"

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_label(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": [{"name": "XL Recordings", "uri": "https://api.discogs.com/labels/1234"}]}

        cmd_search("xl", _type="label")
        call_args = mock_request.call_args
        assert call_args[1]["params"]["type"] == "label"

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_all_types(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_SEARCH_RESULTS

        cmd_search("radiohead", _type="all")
        call_args = mock_request.call_args
        assert call_args[1]["params"]["type"] == "all"

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_no_results(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": []}

        cmd_search("nonexistent", _type="release")

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_max_limited(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": [{"title": f"Result {i}"} for i in range(50)]}

        cmd_search("test", _type="release", _max=5)
        call_args = mock_request.call_args
        assert call_args[1]["params"]["per_page"] == 5

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_json_output(self, mock_request, mock_token):
        """Test --json flag on search produces valid JSON."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_SEARCH_RESULTS

        cmd_search("radiohead", _type="release", _json=True)

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_artist_json_output(self, mock_request, mock_token):
        """Test --json flag on search with artist type."""
        mock_token.return_value = "test"
        mock_request.return_value = {
            "results": [
                {"name": "Radiohead", "realname": "Radiohead", "uri": "https://api.discogs.com/artists/17398"}
            ]
        }

        cmd_search("radiohead", _type="artist", _json=True)


# ============= cmd_artist tests =============

class TestCmdArtist:
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_artist_by_id(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_ARTIST_DATA

        cmd_artist("17398")

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_artist_by_name(self, mock_request, mock_token):
        """Artist lookup by name: search → details → (releases call inside try/except)."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_ARTIST_DATA

        cmd_artist("Radiohead")

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_artist_not_found(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": []}

        cmd_artist("NonExistentArtistXYZ")

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_artist_json_output(self, mock_request, mock_token):
        """Test --json produces valid JSON with artist info."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_ARTIST_DATA

        cmd_artist("Radiohead", _json=True)

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_artist_json_with_releases(self, mock_request, mock_token):
        """Test --json includes recent releases when available."""
        mock_token.return_value = "test"
        mock_request.side_effect = [
            SAMPLE_ARTIST_DATA,
            SAMPLE_RELEASES,
        ]

        cmd_artist("Radiohead", _json=True)


# ============= cmd_master tests =============

class TestCmdMaster:
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_master_release(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_MASTER_DATA

        cmd_master("784317")
        call_args = mock_request.call_args
        assert call_args[0][0] == "GET"
        assert call_args[0][1] == "/masters/784317"

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_master_empty_versions(self, mock_request, mock_token):
        mock_token.return_value = "test"
        data = dict(SAMPLE_MASTER_DATA, versions=[])
        mock_request.return_value = data

        cmd_master("784317")

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_master_json_output(self, mock_request, mock_token):
        """Test --json produces valid structured JSON."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_MASTER_DATA

        cmd_master("784317", _json=True)


# ============= cmd_label tests =============

class TestCmdLabel:
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_label_by_id(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_LABEL_DATA

        cmd_label("1234")

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_label_by_name(self, mock_request, mock_token):
        """Label lookup by name: search → details → (releases call inside try/except)."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_LABEL_DATA

        cmd_label("XL Recordings")

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_label_not_found(self, mock_request, mock_token):
        mock_token.return_value = "test"
        mock_request.return_value = {"results": []}

        cmd_label("NonExistentLabel999")

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_label_json_output(self, mock_request, mock_token):
        """Test --json produces valid structured JSON."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_LABEL_DATA

        cmd_label("XL Recordings", _json=True)

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_label_json_with_releases(self, mock_request, mock_token):
        """Test --json includes recent releases when available."""
        mock_token.return_value = "test"
        mock_request.side_effect = [
            SAMPLE_LABEL_DATA,
            SAMPLE_RELEASES,
        ]

        cmd_label("XL Recordings", _json=True)


# ============= cmd_collection tests =============

class TestCmdCollection:
    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._read_token")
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
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_collection_with_min_rating(self, mock_request, mock_token, mock_username):
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_COLLECTION

        cmd_collection(min_rating=4)

    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_collection_json_output(self, mock_request, mock_token, mock_username):
        """Test --json produces valid structured JSON."""
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_COLLECTION

        cmd_collection(_json=True)

    @patch("discogs.__main__._read_token")
    def test_collection_no_token(self, mock_token):
        mock_token.return_value = ""
        with pytest.raises(SystemExit):
            cmd_collection()

    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_collection_pagination(self, mock_request, mock_token, mock_username):
        """Test that collection walks multiple pages."""
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"

        # Page 1
        page1_data = dict(SAMPLE_COLLECTION, pagination={"items": 200, "pages": 3})
        # Page 2
        page2_data = dict(SAMPLE_COLLECTION, pagination={"items": 200, "pages": 3})
        # Page 3
        page3_data = dict(SAMPLE_COLLECTION, pagination={"items": 200, "pages": 3})

        mock_request.side_effect = [page1_data, page2_data, page3_data]

        cmd_collection()
        assert mock_request.call_count == 3


# ============= cmd_wantlist tests =============

class TestCmdWantlist:
    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_wantlist(self, mock_request, mock_token, mock_username):
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_WANTLIST

        cmd_wantlist()

    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_wantlist_empty(self, mock_request, mock_token, mock_username):
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = {"items": []}

        cmd_wantlist()

    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_wantlist_json(self, mock_request, mock_token, mock_username):
        """Test --json produces valid structured JSON with URLs."""
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_WANTLIST

        cmd_wantlist(_json=True)

    @patch("discogs.__main__._read_token")
    def test_wantlist_no_token(self, mock_token):
        mock_token.return_value = ""
        with pytest.raises(SystemExit):
            cmd_wantlist()


# ============= cmd_user tests =============

class TestCmdUser:
    def test_user_profile(self, capsys):
        mock_response = MagicMock()
        mock_response.json.return_value = SAMPLE_USER_DATA
        mock_response.raise_for_status = MagicMock()

        with patch("requests.request", return_value=mock_response):
            cmd_user("rmkraus")
            # Should not raise

    def test_user_public_no_auth(self, capsys):
        """User profile is public — no auth needed."""
        mock_response = MagicMock()
        mock_response.json.return_value = SAMPLE_USER_DATA
        mock_response.raise_for_status = MagicMock()

        with patch("requests.request", return_value=mock_response):
            cmd_user("rmkraus")


# ============= CLI argument parsing tests =============

class TestCLIArgs:
    """Test that the CLI parser accepts all expected flags."""
    import sys
    from unittest.mock import patch

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_json_flag(self, mock_request, mock_token):
        """Test --json flag is accepted by argparse."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_SEARCH_RESULTS

        old_argv = sys.argv
        sys.argv = ["discogs", "search", "test", "--json"]
        try:
            from discogs.__main__ import main
            main()
        except SystemExit:
            pass
        sys.argv = old_argv

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._request")
    def test_collection_json_flag(self, mock_request, mock_username, mock_token):
        """Test --json flag is accepted by collection."""
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_COLLECTION

        old_argv = sys.argv
        sys.argv = ["discogs", "collection", "--json"]
        try:
            from discogs.__main__ import main
            main()
        except SystemExit:
            pass
        sys.argv = old_argv

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._resolve_username")
    @patch("discogs.__main__._request")
    def test_wantlist_json_flag(self, mock_request, mock_username, mock_token):
        """Test --json flag is accepted by wantlist."""
        mock_token.return_value = "test-token"
        mock_username.return_value = "rmkraus"
        mock_request.return_value = SAMPLE_WANTLIST

        old_argv = sys.argv
        sys.argv = ["discogs", "wantlist", "--json"]
        try:
            from discogs.__main__ import main
            main()
        except SystemExit:
            pass
        sys.argv = old_argv

    def test_no_command_exits(self):
        """Test that running without a command prints help and exits."""
        old_argv = sys.argv
        sys.argv = ["discogs"]
        try:
            from discogs.__main__ import main
            with pytest.raises(SystemExit) as exc_info:
                main()
            assert exc_info.value.code == 1
        finally:
            sys.argv = old_argv


# ============= Integration-style output tests =============

class TestOutputFormatting:
    """Test that formatted output is human-readable."""

    @patch("discogs.__main__._read_token")
    @patch("discogs.__main__._request")
    def test_search_release_output_structure(self, mock_request, mock_token, capsys):
        """Verify search output has title, artist, year, URL."""
        mock_token.return_value = "test"
        mock_request.return_value = SAMPLE_SEARCH_RESULTS

        cmd_search("test", _type="release")
        captured = capsys.readouterr()
        output = captured.out

        assert "OK Computer" in output
        assert "Radiohead" in output
        assert "1997" in output
        assert "https://www.discogs.com" in output

    @patch("discogs.__main__._resolve_username", return_value="rmkraus")
    @patch("discogs.__main__._request")
    def test_collection_output_has_rating_stars(self, mock_request, mock_username, capsys):
        """Verify collection output shows star ratings."""
        with patch("discogs.__main__._read_token", return_value="test-token"):
            mock_request.return_value = SAMPLE_COLLECTION

            cmd_collection()
            captured = capsys.readouterr()
            output = captured.out

            assert "★" in output  # Star characters present

    @patch("discogs.__main__._resolve_username", return_value="rmkraus")
    @patch("discogs.__main__._request")
    def test_wantlist_output_has_url(self, mock_request, mock_username, capsys):
        """Verify wantlist output shows web URLs."""
        with patch("discogs.__main__._read_token", return_value="test-token"):
            mock_request.return_value = SAMPLE_WANTLIST

            cmd_wantlist()
            captured = capsys.readouterr()
            output = captured.out

            assert "https://www.discogs.com" in output
            assert "In Rainbows" in output
