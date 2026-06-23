import importlib
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from tests.test_utils.auth import _get_project_root, setup_ssl_certificates


@pytest.fixture
def clean_ssl_env():
    """Fixture to clean SSL-related environment variables before and after tests."""
    original_environ = os.environ.copy()

    for var in ("SSL_CERT_PATH", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        os.environ.pop(var, None)

    yield

    # Restore original environment
    os.environ.clear()
    os.environ.update(original_environ)


# ============================================================================
# Config Module Tests
# ============================================================================


def test_ssl_custom_path(clean_ssl_env):
    """Test SSL_CERT_PATH environment variable is used when set."""
    env_vars = {"SSL_CERT_PATH": "/custom/path/cert.crt"}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)
        assert config.SSL_CERT_PATH == "/custom/path/cert.crt"


def test_ssl_empty_string_env_var(clean_ssl_env):
    """Test empty string env var leaves SSL unset when no bundle exists."""
    env_vars = {"SSL_CERT_PATH": ""}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)
        config.settings.initialize()

        assert config.SSL_CERT_PATH is None


def test_ssl_whitespace_only_env_var(clean_ssl_env):
    """Test whitespace-only env var is used as-is (validation at usage time)."""
    env_vars = {"SSL_CERT_PATH": "   "}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)

        # Whitespace string is truthy, should be used
        assert config.SSL_CERT_PATH == "   "


def test_ssl_nonexistent_path(clean_ssl_env):
    """Test config accepts non-existent path (validation is at usage time)."""
    env_vars = {"SSL_CERT_PATH": "/nonexistent/path/cert.crt"}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)
        assert config.SSL_CERT_PATH == "/nonexistent/path/cert.crt"


def test_ssl_special_characters_in_path(clean_ssl_env):
    """Test path with special characters is preserved."""
    special_path = "/path/with spaces/cert-file_v2.0.crt"
    env_vars = {"SSL_CERT_PATH": special_path}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)
        assert config.SSL_CERT_PATH == special_path


def test_ssl_windows_path_format(clean_ssl_env):
    """Test Windows-style path is preserved."""
    windows_path = "C:\\Users\\test\\certs\\cert.crt"
    env_vars = {"SSL_CERT_PATH": windows_path}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)
        assert config.SSL_CERT_PATH == windows_path


def test_ssl_relative_path(clean_ssl_env):
    """Test relative path is preserved."""
    relative_path = "./certs/test.crt"
    env_vars = {"SSL_CERT_PATH": relative_path}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)
        assert config.SSL_CERT_PATH == relative_path


# ============================================================================
# Auth Module Tests
# ============================================================================


def test_get_project_root():
    """Test _get_project_root helper function returns correct path."""
    project_root = _get_project_root()

    assert isinstance(project_root, Path)
    assert project_root.exists()
    assert (project_root / "src" / "utils").exists()
    assert (project_root / "tests").exists()


def test_setup_ssl_certificates_success(clean_ssl_env, tmp_path):
    """Test setup_ssl_certificates with valid cert file."""
    # Create a temporary cert file
    cert_file = tmp_path / "test.crt"
    cert_file.write_text("dummy cert content")

    env_vars = {"SSL_CERT_PATH": str(cert_file)}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)

        result = setup_ssl_certificates()

        assert result == str(cert_file)
        assert os.environ.get("SSL_CERT_PATH") == str(cert_file)
        assert os.environ.get("OTEL_EXPORTER_OTLP_CERTIFICATE") == str(cert_file)
        assert os.environ.get("REQUESTS_CA_BUNDLE") == str(cert_file)
        assert os.environ.get("CURL_CA_BUNDLE") == str(cert_file)


def test_setup_ssl_certificates_missing_file(clean_ssl_env):
    """Test setup_ssl_certificates with non-existent cert file."""
    env_vars = {"SSL_CERT_PATH": "/nonexistent/cert.crt"}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)

        result = setup_ssl_certificates()

        assert result is None


def test_setup_ssl_certificates_none_path(clean_ssl_env):
    """Test setup_ssl_certificates when SSL_CERT_PATH is None."""
    with patch("tests.test_utils.auth.config.SSL_CERT_PATH", None):
        result = setup_ssl_certificates()
        assert result is None


def test_setup_ssl_certificates_empty_string(clean_ssl_env):
    """Test setup_ssl_certificates with empty string path."""
    with patch("tests.test_utils.auth.config.SSL_CERT_PATH", ""):
        result = setup_ssl_certificates()
        assert result is None


# ============================================================================
# Integration Tests
# ============================================================================


def test_ssl_config_integration_with_orchestrator(clean_ssl_env, tmp_path):
    """Test SSL config works with orchestrator pattern."""
    cert_file = tmp_path / "test.crt"
    cert_file.write_text("dummy cert")

    env_vars = {"SSL_CERT_PATH": str(cert_file)}
    with patch.dict(os.environ, env_vars):
        from utils import config

        importlib.reload(config)

        # Simulate orchestrator usage pattern
        cert_path = config.SSL_CERT_PATH
        assert cert_path is not None
        assert os.path.exists(cert_path)


def test_ssl_config_reload_behavior(clean_ssl_env):
    """Test config behavior across multiple reloads."""
    from utils import config

    # First load - no env var
    importlib.reload(config)
    default_path = config.SSL_CERT_PATH

    # Set env var and reload
    env_vars = {"SSL_CERT_PATH": "/custom/cert.crt"}
    with patch.dict(os.environ, env_vars):
        importlib.reload(config)
        assert config.SSL_CERT_PATH == "/custom/cert.crt"
        assert config.SSL_CERT_PATH != default_path

    # Reload again without env var
    importlib.reload(config)
    assert config.SSL_CERT_PATH == default_path
