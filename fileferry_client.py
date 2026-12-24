"""FileFerry's reservation, part upload, verification and publication protocol."""

import base64
import hashlib
import re
from urllib.parse import urlsplit

import httpx

GATEWAY = "https://gateway.ephemeral-files.appcache.net/v1/files/"
CHUNK_SIZE = 4 * 1024 * 1024
PART_URL = re.compile(
    r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.ephemeral-files\.appcache\.net/v1/files/part"
)
TOKEN = re.compile(r"[A-Za-z0-9_.-]+")


class FileFerryError(Exception):
    """Messages in this exception may be shown in workflow history."""


def _token(value):
    if not isinstance(value, str) or not TOKEN.fullmatch(value.strip()):
        raise FileFerryError("Check the FileFerry upload token.")
    return value.strip()


def _request(client, url, token, body=None):
    try:
        response = client.request(
            "GET" if body is None else "POST",
            url,
            headers={"X-Api-Key": token, "Accept": "application/json"},
            json=body,
        )
    except httpx.HTTPError:
        raise FileFerryError("Could not reach FileFerry. Check network access.") from None
    if not response.is_success:
        errors = {
            401: "Check the FileFerry upload token.",
            403: "FileFerry denied access. Check your credentials.",
            402: "Insufficient FileFerry credits.",
            413: "File exceeds the upload limit.",
            429: "FileFerry rate limit reached. Try again later.",
        }
        status = response.status_code
        raise FileFerryError(errors.get(status, f"FileFerry request failed (HTTP {status})."))
    try:
        result = response.json()
    except ValueError:
        raise FileFerryError("Invalid response from FileFerry.") from None
    if not isinstance(result, dict) or result.get("success") is not True:
        raise FileFerryError("FileFerry did not confirm the operation.")
    return result


def get_credits(token):
    with httpx.Client(timeout=20, follow_redirects=False) as client:
        result = _request(client, GATEWAY + "quota", _token(token))
    balances = {
        "remaining_storage_byte_days": result.get("remainingStorageByteDays"),
        "remaining_bandwidth_bytes": result.get("remainingBandwidthBytes"),
    }
    if any(type(v) is not int or v < 0 for v in balances.values()):
        raise FileFerryError("Invalid FileFerry credit balance.")
    return balances


def _destination(ticket, token):
    part = ticket.get("satelliteUriToUploadParts")
    object_id = ticket.get("objectId")
    if not isinstance(part, str) or not PART_URL.fullmatch(part):
        raise FileFerryError("Unexpected FileFerry upload destination.")
    if not isinstance(object_id, str) or not TOKEN.fullmatch(object_id):
        raise FileFerryError("Invalid FileFerry reservation.")
    base = part.removesuffix("part")
    key = _token(ticket.get("satelliteToken"))
    if (
        key == token
        or ticket.get("satelliteUriToCalculateHash") != base + "hash"
        or ticket.get("satelliteUriToFinishUpload") != base + "finish"
    ):
        raise FileFerryError("Inconsistent FileFerry upload ticket.")
    return base, key, object_id


def _valid_logo(url):
    try:
        parts = urlsplit(url)
        return (
            parts.scheme == "https" and parts.hostname and parts.username is None
            and not re.search(r"[\s\\\x00-\x1f]", url)
            and parts.port != 0
        )
    except ValueError:
        return False


def share_file(token, data, *, file_name, days=1, direct=False, password=None, logo=None):
    token = _token(token)
    name = (file_name or "").strip()
    if not isinstance(data, bytes) or not data:
        raise FileFerryError("Select a non-empty file.")
    if not name or name in {".", ".."} or re.search(r'[\x00-\x1f<>:"/\\|?*]', name):
        raise FileFerryError("Provide a valid file name without a directory.")
    if type(days) not in (int, float) or not 1 <= days <= 365 or days != int(days):
        raise FileFerryError("Keep for days must be a whole number from 1 to 365.")
    if not isinstance(direct, bool):
        raise FileFerryError("Direct download must be a boolean.")
    reserve = {"fileName": name, "length": len(data), "daysToExpire": int(days)}
    if not direct:
        reserve["whiteLabelId"] = "FileFerry"
    if password and password.strip():
        if password.strip() == token:
            raise FileFerryError("Choose a download password different from the upload token.")
        reserve["password"] = password
    if logo and logo.strip():
        if not _valid_logo(logo.strip()):
            raise FileFerryError("Use a public HTTPS logo URL without credentials.")
        reserve["logoUri"] = logo.strip()

    with httpx.Client(timeout=30, follow_redirects=False) as client:
        ticket = _request(client, GATEWAY + "reserve", token, reserve)
        base, key, object_id = _destination(ticket, token)
        ref = {"objectId": object_id}
        digest = hashlib.sha256()
        view = memoryview(data)
        for offset in range(0, len(view), CHUNK_SIZE):
            chunk = view[offset:offset + CHUNK_SIZE]
            digest.update(chunk)
            _request(client, base + "part", key, {
                **ref, "offset": offset, "data": base64.b64encode(chunk).decode("ascii"),
            })
        checksum = _request(client, base + "hash", key, ref).get("hash")
        if not isinstance(checksum, str) or checksum.lower() != digest.hexdigest():
            raise FileFerryError("SHA-256 mismatch. The file was not published.")
        url = _request(client, base + "finish", key, ref).get("downloadUri")
        if url != base + "download?id=" + object_id:
            raise FileFerryError("Unexpected FileFerry download link.")
    return {"download_url": url, "file_name": name, "file_size": len(data), "keep_for_days": int(days)}
