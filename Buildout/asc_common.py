#!/usr/bin/env python3
"""Shared helpers for App Store Connect localization scripts."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, Optional

import jwt
import requests

BASE_URL = "https://api.appstoreconnect.apple.com/v1"


class ASCRequestError(RuntimeError):
    """Structured ASC API error."""

    def __init__(self, method: str, path: str, status_code: int, body: str) -> None:
        self.method = method
        self.path = path
        self.status_code = status_code
        self.body = body
        super().__init__(f"{method} {path} failed ({status_code}): {body}")

    @property
    def parsed_body(self) -> Dict[str, Any]:
        try:
            return json.loads(self.body)
        except json.JSONDecodeError:
            return {}

    @property
    def errors(self) -> list[dict]:
        body = self.parsed_body
        errors = body.get("errors")
        return errors if isinstance(errors, list) else []


class ASCClient:
    def __init__(self, issuer_id: str, key_id: str, private_key_path: str) -> None:
        self.issuer_id = issuer_id
        self.key_id = key_id
        self.private_key_path = private_key_path
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self._token()}",
                "Content-Type": "application/json",
            }
        )

    def _token(self) -> str:
        with open(self.private_key_path, "r", encoding="utf-8") as handle:
            private_key = handle.read()
        now = int(time.time())
        payload = {
            "iss": self.issuer_id,
            "iat": now,
            "exp": now + 20 * 60,
            "aud": "appstoreconnect-v1",
        }
        return jwt.encode(payload, private_key, algorithm="ES256", headers={"kid": self.key_id})

    def _request(self, method: str, path: str, **kwargs) -> dict:
        response = self.session.request(method, f"{BASE_URL}{path}", timeout=60, **kwargs)
        if not response.ok:
            raise ASCRequestError(method, path, response.status_code, response.text)
        if not response.text:
            return {}
        return response.json()

    def get(self, path: str, params: Optional[dict] = None) -> dict:
        return self._request("GET", path, params=params)

    def post(self, path: str, payload: dict) -> dict:
        return self._request("POST", path, json=payload)

    def patch(self, path: str, payload: dict) -> dict:
        return self._request("PATCH", path, json=payload)


def load_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required env var: {name}")
    return value


def first_data(response: dict) -> Optional[dict]:
    data = response.get("data", [])
    return data[0] if data else None


def attrs_match(existing: dict, desired: dict) -> bool:
    return all(existing.get(key) == value for key, value in desired.items())


def is_locked_state_error(exc: Exception) -> bool:
    if not isinstance(exc, ASCRequestError):
        return False

    locked_markers = (
        "INVALID_STATE",
        "UNMODIFIABLE",
        "cannot be modified in the current state",
        "cannot be created in current state",
        "cannot edit",
    )

    for error in exc.errors:
        haystack = " ".join(
            str(error.get(field, ""))
            for field in ("code", "title", "detail")
        ).lower()
        if any(marker.lower() in haystack for marker in locked_markers):
            return True

    return False


def describe_errors(exc: Exception) -> str:
    if not isinstance(exc, ASCRequestError):
        return str(exc)
    messages = []
    for error in exc.errors:
        detail = error.get("detail") or error.get("title") or error.get("code")
        if detail:
            messages.append(str(detail))
    return "; ".join(messages) if messages else str(exc)
