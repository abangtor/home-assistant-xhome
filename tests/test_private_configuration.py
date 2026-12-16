"""Regression tests for built-in vendor signing and portable local paths."""
from __future__ import annotations

import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from xhome import XHomeClient
from xhome.constants import API_KEY, LONG_SALT
from xhome.signing import login_sign, sha1_hex


class BuiltInSigningTests(unittest.TestCase):
    def test_vendor_signing_works_without_environment_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                login_sign("USER", "PASS", 123),
                sha1_hex(f"USER{API_KEY}PASS{LONG_SALT}123".lower()),
            )

    def test_login_uses_built_in_signing_without_extra_configuration(self):
        session = Mock()
        session.request.return_value.json.return_value = {"token": "test-token", "id": 1}
        session.request.return_value.content = b"{}"
        session.request.return_value.status_code = 200
        with patch.dict(os.environ, {}, clear=True):
            XHomeClient(session=session).login("USER", "PASS", timestamp=123)
        body = session.request.call_args.kwargs["json"]
        self.assertEqual(body["apikey"], API_KEY)
        self.assertEqual(body["sign"], login_sign("USER", "PASS", 123))

    def test_secret_profile_default_is_portable(self):
        from xhome.secrets import DEFAULT_OPENCLAW_SECRETS_FILE
        self.assertEqual(DEFAULT_OPENCLAW_SECRETS_FILE, Path.home() / ".openclaw" / "secrets.json")
