import base64
import hashlib
import json
import unittest
from unittest.mock import patch

import httpx
from dify_plugin.errors.tool import ToolProviderCredentialValidationError
from dify_plugin.file.file import File

import fileferry_client as api
from provider.fileferry import FileFerryProvider
from tools.get_credits import GetCreditsTool
from tools.share_file import ShareFileTool

BASE = "https://eu.ephemeral-files.appcache.net/v1/files/"
CREDS = {"upload_token": "example-account"}
REPORT = b"region,orders,revenue_usd\r\nNorth,18,1260\r\nSouth,12,840\r\nWest,22,1540\r\n"


class PluginTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.uploaded = bytearray()
        self.responses = {
            "quota": {"remainingStorageByteDays": 1000, "remainingBandwidthBytes": 0},
            "reserve": {
                "objectId": "example-id",
                "satelliteToken": "example-part",
                "satelliteUriToUploadParts": BASE + "part",
                "satelliteUriToCalculateHash": BASE + "hash",
                "satelliteUriToFinishUpload": BASE + "finish",
            },
            "part": {},
            "finish": {"downloadUri": BASE + "download?id=example-id"},
        }
        self.status = 200
        self.client = httpx.Client
        self.enterContext(patch("fileferry_client.httpx.Client", side_effect=self.make_client))

    def make_client(self, **kwargs):
        return self.client(transport=httpx.MockTransport(self.handle), **kwargs)

    def handle(self, request):
        op = request.url.path.split("/")[-1]
        gateway = op in ("quota", "reserve")
        self.assertEqual(str(request.url), (api.GATEWAY if gateway else BASE) + op)
        self.assertEqual(request.method, "GET" if op == "quota" else "POST")
        self.assertEqual(request.headers["X-Api-Key"], "example-account" if gateway else "example-part")
        payload = json.loads(request.content) if request.content else {}
        self.calls.append((op, payload))
        if not gateway:
            self.assertEqual(payload["objectId"], "example-id")
        if op == "part":
            self.assertEqual(payload["offset"], len(self.uploaded))
            self.uploaded.extend(base64.b64decode(payload["data"], validate=True))
        if op == "hash":
            self.responses.setdefault("hash", {"hash": hashlib.sha256(self.uploaded).hexdigest()})
        return httpx.Response(self.status, json={"success": True, **self.responses[op]})

    def share(self, **kwargs):
        return api.share_file(CREDS["upload_token"], REPORT, file_name="report.csv", **kwargs)

    def test_dify_file_and_outputs(self):
        source = File(type="document", filename="report.csv", url="https://example.org/input", size=len(REPORT))
        source._blob = REPORT
        messages = list(ShareFileTool.from_credentials(CREDS).invoke({"file": source}))
        self.assertEqual(self.uploaded, REPORT)
        self.assertEqual(self.calls[0][1], {
            "fileName": "report.csv", "length": 70, "daysToExpire": 1, "whiteLabelId": "FileFerry",
        })
        values = {m.message.variable_name: m.message.variable_value for m in messages if m.type.value == "variable"}
        self.assertEqual(values, {
            "file_name": "report.csv", "file_size": 70, "keep_for_days": 1,
            "download_url": BASE + "download?id=example-id",
        })

    def test_binary_multiple_parts(self):
        data = bytes(range(256)) * 16385
        api.share_file("example-account", data, file_name="résumé.bin")
        self.assertEqual(self.uploaded, data)
        self.assertEqual([op for op, _ in self.calls], ["reserve", "part", "part", "hash", "finish"])

    def test_options_only_sent_in_reservation(self):
        result = self.share(days=365, password="download-only", direct=True, logo="https://example.org/logo.png")
        self.assertEqual(self.calls[0][1], {
            "fileName": "report.csv", "length": 70, "daysToExpire": 365,
            "password": "download-only", "logoUri": "https://example.org/logo.png",
        })
        self.assertNotIn("download-only", str(self.calls[1:]) + str(result))
        self.assertNotIn("example-part", str(result))

    def test_credits_and_credential_validation(self):
        FileFerryProvider().validate_credentials(CREDS)
        messages = list(GetCreditsTool.from_credentials(CREDS).invoke({}))
        self.assertEqual(messages[0].message.json_object, {
            "remaining_storage_byte_days": 1000, "remaining_bandwidth_bytes": 0,
        })
        self.assertEqual(self.calls, [("quota", {}), ("quota", {})])

    def test_no_leaks_on_auth_failure(self):
        self.status = 401
        self.responses["quota"] = {"error": "example-account"}
        with self.assertRaises(ToolProviderCredentialValidationError) as exc:
            FileFerryProvider().validate_credentials(CREDS)
        self.assertNotIn("example-account", str(exc.exception))

    def test_credit_failure(self):
        self.status = 402
        with self.assertRaisesRegex(api.FileFerryError, "Insufficient"):
            self.share()
        self.assertEqual(len(self.calls), 1)

    def test_reject_untrusted_ticket(self):
        self.responses["reserve"]["satelliteUriToUploadParts"] = "https://example.org/v1/files/part"
        with self.assertRaises(api.FileFerryError):
            self.share()
        self.assertEqual(len(self.calls), 1)

    def test_integrity_failure_stops_publication(self):
        self.responses["hash"] = {"hash": "wrong"}
        with self.assertRaisesRegex(api.FileFerryError, "SHA-256"):
            self.share()
        self.assertEqual(self.calls[-1][0], "hash")

    def test_invalid_inputs_before_reservation(self):
        for options in [dict(days=0), dict(days=1.2), dict(days=366), dict(direct="false"),
                        dict(logo="https://secret@example.org/"), dict(password="example-account")]:
            with self.subTest(options=options), self.assertRaises(api.FileFerryError):
                self.share(**options)
        with self.assertRaises(api.FileFerryError):
            list(ShareFileTool.from_credentials(CREDS).invoke({"file": "https://example.org/input"}))
        self.assertFalse(self.calls)
