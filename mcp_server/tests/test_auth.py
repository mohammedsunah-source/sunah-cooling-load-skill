import asyncio
import unittest
from unittest.mock import patch

from mcp_server.auth import Auth0JWTMiddleware


class Auth0MiddlewareTests(unittest.TestCase):
    def setUp(self):
        self.called = []
        async def app(scope, receive, send):
            self.called.append(True)
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})
        self.middleware = Auth0JWTMiddleware(
            app,
            issuer="https://tenant.example.auth0.com/",
            audience="https://sunah.example.com/mcp",
            public_url="https://sunah.example.com",
            required_scope="sunah:calculate",
        )

    def request(self, headers=None, path="/mcp"):
        sent = []
        async def send(message):
            sent.append(message)
        scope = {"type": "http", "method": "POST", "path": path, "headers": headers or []}
        asyncio.run(self.middleware(scope, None, send))
        return sent

    def status(self, messages):
        return messages[0]["status"]

    def test_metadata_is_public_and_points_to_auth0(self):
        messages = self.request(path="/.well-known/oauth-protected-resource/mcp")
        self.assertEqual(self.status(messages), 200)
        body = messages[1]["body"].decode()
        self.assertIn('"authorization_servers": ["https://tenant.example.auth0.com/"]', body)
        self.assertIn('"resource": "https://sunah.example.com/mcp"', body)

    def test_missing_token_returns_401_with_metadata_challenge(self):
        messages = self.request()
        self.assertEqual(self.status(messages), 401)
        headers = dict(messages[0]["headers"])
        self.assertIn(b"resource_metadata=", headers[b"www-authenticate"])
        self.assertFalse(self.called)

    @patch("mcp_server.auth.jwt.decode")
    @patch("mcp_server.auth.jwt.PyJWKClient")
    def test_valid_token_reaches_mcp_app(self, jwks, decode):
        jwks.return_value.get_signing_key_from_jwt.return_value.key = "test-key"
        decode.return_value = {"scope": "sunah:calculate", "sub": "user-1"}
        messages = self.request(headers=[(b"authorization", b"Bearer signed-token")])
        self.assertEqual(self.status(messages), 200)
        self.assertTrue(self.called)
        decode.assert_called_once()

    @patch("mcp_server.auth.jwt.decode")
    @patch("mcp_server.auth.jwt.PyJWKClient")
    def test_missing_scope_returns_403(self, jwks, decode):
        jwks.return_value.get_signing_key_from_jwt.return_value.key = "test-key"
        decode.return_value = {"scope": "sunah:read"}
        messages = self.request(headers=[(b"authorization", b"Bearer signed-token")])
        self.assertEqual(self.status(messages), 403)
        self.assertFalse(self.called)


if __name__ == "__main__":
    unittest.main()
