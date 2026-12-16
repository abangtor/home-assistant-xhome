"""Offline regression tests for private runtime configuration."""

from __future__ import annotations

import ast
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from xhome import XHomeAuthError, XHomeClient
from xhome.signing import login_sign, sha1_hex, signing_credentials, token_subject_sign, token_time_sign

ROOT = Path(__file__).resolve().parents[1]


class PrivateConfigurationTests(unittest.TestCase):
    def test_missing_signing_settings_fail_before_network_request(self):
        with patch.dict(os.environ, {}, clear=True):
            for kwargs in ({}, {"api_key": "test-only"}, {"signing_salt": "test-only"}):
                session = Mock()
                client = XHomeClient(session=session, **kwargs)
                with self.assertRaisesRegex(XHomeAuthError, "XHOME_API_KEY"):
                    client.login("user", "password")
                session.request.assert_not_called()

    def test_explicit_settings_take_precedence_over_environment(self):
        with patch.dict(os.environ, {"XHOME_API_KEY": "env-key", "XHOME_SIGNING_SALT": "env-salt"}):
            self.assertEqual(signing_credentials("explicit-key", "explicit-salt"), ("explicit-key", "explicit-salt"))

    def test_environment_is_read_at_request_time_not_import_time(self):
        with patch.dict(os.environ, {"XHOME_API_KEY": "first", "XHOME_SIGNING_SALT": "salt"}):
            self.assertEqual(signing_credentials(), ("first", "salt"))
            os.environ["XHOME_API_KEY"] = "second"
            self.assertEqual(signing_credentials(), ("second", "salt"))

    def test_all_signing_helpers_use_explicit_synthetic_values(self):
        kwargs = {"api_key": "test-key", "signing_salt": "test-salt"}
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(login_sign("USER", "PASS", 123, **kwargs), sha1_hex("usertest-keypasstest-salt123"))
            self.assertEqual(token_time_sign("tok", "device", 123, **kwargs), sha1_hex("toktest-keydevicetest-salt123"))
            self.assertEqual(token_subject_sign("tok", "device", **kwargs), sha1_hex("toktest-keydevicetest-salt"))

    def test_client_passes_private_key_and_salt_to_login(self):
        session = Mock()
        session.request.return_value.json.return_value = {"token": "test-token", "id": 1}
        session.request.return_value.content = b"{}"
        session.request.return_value.status_code = 200
        with patch.dict(os.environ, {}, clear=True):
            client = XHomeClient(session=session, api_key="test-key", signing_salt="test-salt")
            client.login("USER", "PASS", timestamp=123)
        body = session.request.call_args.kwargs["json"]
        self.assertEqual(body["apikey"], "test-key")
        self.assertEqual(body["sign"], sha1_hex("usertest-keypasstest-salt123"))

    def test_no_embedded_signing_defaults_in_either_package(self):
        for base in (ROOT / "src/xhome", ROOT / "custom_components/xhome/api"):
            tree = ast.parse((base / "constants.py").read_text())
            names = {
                node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
            }
            self.assertNotIn("API_KEY", names)
            self.assertNotIn("LONG_SALT", names)

    def test_secret_profile_default_is_portable(self):
        from xhome.secrets import DEFAULT_OPENCLAW_SECRETS_FILE

        self.assertEqual(DEFAULT_OPENCLAW_SECRETS_FILE, Path.home() / ".openclaw" / "secrets.json")

    def test_diagnostic_options_redact_signing_configuration(self):
        # Exercise the actual pure function without importing the HA runtime.
        source = ROOT / "custom_components/xhome/diagnostics.py"
        tree = ast.parse(source.read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_redact_options")
        scope = {"Any": object, "CONF_LOCK_USER_MAPPINGS": "lock_user_mappings"}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(source), "exec"), scope)
        options = {"api_key": "test-key", "signing_salt": "test-salt", "region": "europe"}
        safe = scope["_redact_options"](options)
        self.assertEqual(safe, {"api_key": "**REDACTED**", "signing_salt": "**REDACTED**", "region": "europe"})
        self.assertEqual(options["api_key"], "test-key")

    def test_setup_validation_forwards_private_configuration(self):
        source = ROOT / "custom_components/xhome/config_flow.py"
        tree = ast.parse(source.read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_validate_login")
        factory = Mock()
        factory.return_value.flatten_devices.return_value = []
        scope = {
            "Any": object,
            "XHomeClient": factory,
            "CONF_REGION": "region",
            "CONF_TIMEOUT": "timeout",
            "DEFAULT_TIMEOUT": 30,
            "CONF_USERNAME": "username",
            "CONF_PASSWORD": "password",
        }
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(source), "exec"), scope)
        scope["_validate_login"](
            {
                "region": "europe",
                "username": "user",
                "password": "password",
                "api_key": "test-key",
                "signing_salt": "test-salt",
            }
        )
        factory.assert_called_once_with(region="europe", timeout=30, api_key="test-key", signing_salt="test-salt")
