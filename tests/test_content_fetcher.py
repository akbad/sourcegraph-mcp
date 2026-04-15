"""Unit tests for SourcegraphContentFetcher."""

from unittest.mock import MagicMock, patch

import pytest

from src.backends.content import SourcegraphContentFetcher


class TestContentFetcher:
    """Test suite for SourcegraphContentFetcher ref parameter support."""

    @pytest.fixture
    def fetcher(self):
        """Create a content fetcher instance."""
        return SourcegraphContentFetcher(endpoint="https://sourcegraph.com", token="test-token")

    def test_get_content_default_ref(self, fetcher):
        """Test fetching content with default HEAD ref."""
        with patch("requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "data": {"repository": {"commit": {"file": {"content": "Test content from HEAD"}}}}
            }
            mock_post.return_value = mock_response

            content = fetcher.get_content("github.com/test/repo", "README.md")

            assert content == "Test content from HEAD"
            # Verify the GraphQL variables include default ref
            call_args = mock_post.call_args
            variables = call_args[1]["json"]["variables"]
            assert variables["rev"] == "HEAD"

    def test_get_content_named_branch(self, fetcher):
        """Test fetching content from a named branch."""
        with patch("requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "data": {"repository": {"commit": {"file": {"content": "Content from develop branch"}}}}
            }
            mock_post.return_value = mock_response

            content = fetcher.get_content("github.com/test/repo", "README.md", ref="develop")

            assert content == "Content from develop branch"
            # Verify the GraphQL variables include develop ref
            call_args = mock_post.call_args
            variables = call_args[1]["json"]["variables"]
            assert variables["rev"] == "develop"

    def test_get_content_commit_sha(self, fetcher):
        """Test fetching content from a specific commit SHA."""
        with patch("requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "data": {"repository": {"commit": {"file": {"content": "Content from specific commit"}}}}
            }
            mock_post.return_value = mock_response

            content = fetcher.get_content("github.com/test/repo", "file.txt", ref="abc123def456")

            assert content == "Content from specific commit"
            # Verify the GraphQL variables include commit SHA
            call_args = mock_post.call_args
            variables = call_args[1]["json"]["variables"]
            assert variables["rev"] == "abc123def456"

    def test_get_content_tag(self, fetcher):
        """Test fetching content from a tag."""
        with patch("requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "data": {"repository": {"commit": {"file": {"content": "Content from v1.0.0 tag"}}}}
            }
            mock_post.return_value = mock_response

            content = fetcher.get_content("github.com/test/repo", "CHANGELOG", ref="v1.0.0")

            assert content == "Content from v1.0.0 tag"
            # Verify the GraphQL variables include tag
            call_args = mock_post.call_args
            variables = call_args[1]["json"]["variables"]
            assert variables["rev"] == "v1.0.0"

    def test_get_content_invalid_ref(self, fetcher):
        """Test that invalid ref raises ValueError."""
        with patch("requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"errors": [{"message": "Repository or commit not found"}]}
            mock_post.return_value = mock_response

            with pytest.raises(ValueError, match="invalid arguments"):
                fetcher.get_content("github.com/test/repo", "file.txt", ref="nonexistent-branch")

    def test_get_content_empty_ref(self, fetcher):
        """Test that empty ref raises ValueError."""
        with pytest.raises(ValueError, match="ref parameter cannot be empty"):
            fetcher.get_content("github.com/test/repo", "file.txt", ref="")

    def test_get_content_whitespace_ref(self, fetcher):
        """Test that whitespace-only ref raises ValueError."""
        with pytest.raises(ValueError, match="ref parameter cannot be empty"):
            fetcher.get_content("github.com/test/repo", "file.txt", ref="   ")

    def test_get_tree_from_branch(self, fetcher):
        """Test fetching directory tree from a specific branch."""
        with patch("requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "data": {
                    "repository": {
                        "name": "test-repo",
                        "commit": {
                            "message": "Test commit",
                            "tree": {
                                "entries": [
                                    {"name": "src", "isDirectory": True},
                                    {"name": "README.md", "isDirectory": False},
                                ]
                            },
                            "languages": ["Python"],
                        },
                    }
                }
            }
            mock_post.return_value = mock_response

            tree = fetcher.get_content("github.com/test/repo", "", ref="feature-branch")

            assert "src/" in tree
            assert "README.md" in tree
            # Verify the GraphQL variables include feature-branch ref
            call_args = mock_post.call_args
            variables = call_args[1]["json"]["variables"]
            assert variables["rev"] == "feature-branch"

    def test_ref_trimmed(self, fetcher):
        """Test that ref parameter is trimmed of whitespace."""
        with patch("requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "data": {"repository": {"commit": {"file": {"content": "Test content"}}}}
            }
            mock_post.return_value = mock_response

            fetcher.get_content("github.com/test/repo", "file.txt", ref="  main  ")

            # Verify the ref was trimmed
            call_args = mock_post.call_args
            variables = call_args[1]["json"]["variables"]
            assert variables["rev"] == "main"

    def test_graphql_query_structure(self, fetcher):
        """Test that GraphQL query includes $rev variable."""
        with patch("requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"data": {"repository": {"commit": {"file": {"content": "Test"}}}}}
            mock_post.return_value = mock_response

            fetcher.get_content("github.com/test/repo", "file.txt", ref="develop")

            # Verify query structure
            call_args = mock_post.call_args
            payload = call_args[1]["json"]
            assert "$rev: String!" in payload["query"]
            assert "commit(rev: $rev)" in payload["query"]
            assert payload["variables"]["rev"] == "develop"

    def test_directory_tree_ref_variable(self, fetcher):
        """Test that directory tree queries use ref variable."""
        with patch("requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "data": {
                    "repository": {
                        "name": "repo",
                        "commit": {
                            "message": "msg",
                            "tree": {"entries": [{"name": "file.txt", "isDirectory": False}]},
                            "languages": [],
                        },
                    }
                }
            }
            mock_post.return_value = mock_response

            fetcher.get_content("github.com/test/repo", "", ref="main")

            # Verify tree query includes ref
            call_args = mock_post.call_args
            payload = call_args[1]["json"]
            assert "$rev: String!" in payload["query"]
            assert "commit(rev: $rev)" in payload["query"]
            assert payload["variables"]["rev"] == "main"

    def test_file_fallback_to_tree(self, fetcher):
        """Test that ref is passed when falling back from file to tree."""
        with patch("requests.post") as mock_post:
            # First call returns error (not a file)
            mock_response_file = MagicMock()
            mock_response_file.status_code = 200
            mock_response_file.json.return_value = {"errors": [{"message": "Not a file"}]}

            # Second call returns tree
            mock_response_tree = MagicMock()
            mock_response_tree.status_code = 200
            mock_response_tree.json.return_value = {
                "data": {
                    "repository": {
                        "name": "repo",
                        "commit": {
                            "message": "msg",
                            "tree": {"entries": [{"name": "subdir", "isDirectory": True}]},
                            "languages": [],
                        },
                    }
                }
            }

            mock_post.side_effect = [mock_response_file, mock_response_tree]

            tree = fetcher.get_content("github.com/test/repo", "src", ref="develop")

            assert "subdir/" in tree
            # Verify both calls used the ref
            assert mock_post.call_count == 2
            for call in mock_post.call_args_list:
                variables = call[1]["json"]["variables"]
                assert variables["rev"] == "develop"
