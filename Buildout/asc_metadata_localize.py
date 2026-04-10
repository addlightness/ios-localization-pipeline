#!/usr/bin/env python3
"""Audit or apply App Store Connect app metadata localizations.

The input JSON should follow this shape:

{
  "app": {
    "name": "My App",
    "primary_locale": "en-US",
    "sku": "MYAPP-IOS-001"
  },
  "app_info_localizations": {
    "en-US": {
      "name": "My App",
      "subtitle": "Short subtitle",
      "privacyPolicyUrl": "https://example.com/privacy"
    }
  },
  "version_localizations": {
    "en-US": {
      "description": "Long description",
      "keywords": "app,ios",
      "promotionalText": "Promo text",
      "supportUrl": "https://example.com/support"
    }
  }
}
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Dict, List, Optional

from asc_common import (
    ASCClient,
    ASCRequestError,
    attrs_match,
    describe_errors,
    first_data,
    is_locked_state_error,
    load_env,
)

EDITABLE_VERSION_STATES = {
    "PREPARE_FOR_SUBMISSION",
    "DEVELOPER_REJECTED",
    "REJECTED",
    "METADATA_REJECTED",
    "INVALID_BINARY",
    "WAITING_FOR_REVIEW",
}


def find_app_by_bundle_id(client: ASCClient, bundle_id: str) -> Optional[dict]:
    response = client.get("/apps", params={"filter[bundleId]": bundle_id, "limit": 1})
    return first_data(response)


def find_bundle_id_resource(client: ASCClient, bundle_id: str) -> Optional[dict]:
    response = client.get("/bundleIds", params={"filter[identifier]": bundle_id, "limit": 1})
    return first_data(response)


def create_app(client: ASCClient, bundle_id: str, app_overrides: dict) -> dict:
    bundle_resource = find_bundle_id_resource(client, bundle_id)
    if not bundle_resource:
        raise RuntimeError(
            f"Bundle ID '{bundle_id}' does not exist in Certificates, IDs & Profiles. "
            "Create it in Apple Developer first."
        )

    sku = app_overrides.get("sku")
    if not sku:
        raise RuntimeError("Missing app.sku in overrides JSON for app creation")

    payload = {
        "data": {
            "type": "apps",
            "attributes": {
                "bundleId": bundle_id,
                "name": app_overrides.get("name", bundle_id),
                "primaryLocale": app_overrides.get("primary_locale", "en-US"),
                "sku": sku,
            },
            "relationships": {
                "bundleId": {
                    "data": {
                        "type": "bundleIds",
                        "id": bundle_resource["id"],
                    }
                }
            },
        }
    }
    return client.post("/apps", payload)["data"]


def find_app_info(client: ASCClient, app_id: str) -> dict:
    response = client.get(f"/apps/{app_id}/appInfos", params={"limit": 1})
    app_info = first_data(response)
    if not app_info:
        raise RuntimeError("No appInfo found for app")
    return app_info


def map_existing_localizations(client: ASCClient, app_info_id: str) -> Dict[str, dict]:
    response = client.get(f"/appInfos/{app_info_id}/appInfoLocalizations", params={"limit": 200})
    existing: Dict[str, dict] = {}
    for item in response.get("data", []):
        locale = item.get("attributes", {}).get("locale")
        if locale:
            existing[locale] = item
    return existing


def list_versions(client: ASCClient, app_id: str, platform: str) -> List[dict]:
    response = client.get(
        f"/apps/{app_id}/appStoreVersions",
        params={"filter[platform]": platform, "limit": 200},
    )
    return response.get("data", [])


def get_or_create_editable_version(
    client: ASCClient,
    app_id: str,
    platform: str,
    version_string: Optional[str],
    apply: bool,
) -> Optional[dict]:
    versions = list_versions(client, app_id, platform)
    for version in versions:
        if version.get("attributes", {}).get("appStoreState") in EDITABLE_VERSION_STATES:
            return version

    if not version_string:
        return None

    if not apply:
        print(
            f"[audit] Would create {platform} appStoreVersion '{version_string}' "
            f"for app {app_id}"
        )
        return {"id": "audit-placeholder", "attributes": {"versionString": version_string}}

    payload = {
        "data": {
            "type": "appStoreVersions",
            "attributes": {
                "versionString": version_string,
                "platform": platform,
            },
            "relationships": {"app": {"data": {"type": "apps", "id": app_id}}},
        }
    }
    return client.post("/appStoreVersions", payload)["data"]


def map_existing_version_localizations(client: ASCClient, version_id: str) -> Dict[str, dict]:
    response = client.get(
        f"/appStoreVersions/{version_id}/appStoreVersionLocalizations",
        params={"limit": 200},
    )
    existing: Dict[str, dict] = {}
    for item in response.get("data", []):
        locale = item.get("attributes", {}).get("locale")
        if locale:
            existing[locale] = item
    return existing


def sync_localizations(
    *,
    client: ASCClient,
    resource_type: str,
    collection_path: str,
    item_path_prefix: str,
    parent_type: str,
    parent_id: str,
    locale_payloads: dict,
    locales: List[str],
    apply: bool,
    create_missing_only: bool,
    fail_on_locked: bool,
) -> tuple[int, int]:
    response = client.get(collection_path, params={"limit": 200})
    existing: Dict[str, dict] = {}
    for item in response.get("data", []):
        locale = item.get("attributes", {}).get("locale")
        if locale:
            existing[locale] = item

    warnings = 0
    failures = 0

    for locale in locales:
        attrs = locale_payloads.get(locale)
        if not attrs:
            print(f"[skip] {resource_type} locale '{locale}' not found in overrides")
            continue

        if locale in existing:
            item = existing[locale]
            item_id = item["id"]
            current_attrs = item.get("attributes", {})

            if attrs_match(current_attrs, attrs):
                print(f"[skip] {resource_type} locale={locale} already matches desired values")
                continue

            if create_missing_only:
                print(f"[skip] {resource_type} locale={locale} exists and --create-missing-only was set")
                continue

            print(f"[plan] PATCH {resource_type} locale={locale} id={item_id}")
            if not apply:
                continue

            try:
                client.patch(
                    f"{item_path_prefix}/{item_id}",
                    {
                        "data": {
                            "type": resource_type,
                            "id": item_id,
                            "attributes": attrs,
                        }
                    },
                )
            except ASCRequestError as exc:
                if is_locked_state_error(exc) and not fail_on_locked:
                    warnings += 1
                    print(f"[warn] Skipped locked {resource_type} locale={locale}: {describe_errors(exc)}")
                else:
                    failures += 1
                    print(f"[error] Failed to patch {resource_type} locale={locale}: {describe_errors(exc)}")
            continue

        print(f"[plan] POST {resource_type} locale={locale}")
        if not apply:
            continue

        try:
            client.post(
                item_path_prefix,
                {
                    "data": {
                        "type": resource_type,
                        "attributes": {"locale": locale, **attrs},
                        "relationships": {
                            parent_type: {"data": {"type": parent_type + "s", "id": parent_id}}
                        },
                    }
                },
            )
        except ASCRequestError as exc:
            if is_locked_state_error(exc) and not fail_on_locked:
                warnings += 1
                print(f"[warn] Skipped locked {resource_type} locale={locale}: {describe_errors(exc)}")
            else:
                failures += 1
                print(f"[error] Failed to create {resource_type} locale={locale}: {describe_errors(exc)}")

    return warnings, failures


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--locales", required=True, help="Comma-separated ASC locales")
    parser.add_argument("--overrides", required=True, help="Path to metadata overrides JSON")
    parser.add_argument("--platform", default="IOS")
    parser.add_argument("--version-string", default=None)
    parser.add_argument("--create-if-missing", action="store_true")
    parser.add_argument("--create-missing-only", action="store_true")
    parser.add_argument("--fail-on-locked", action="store_true")
    parser.add_argument("--apply", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    with open(args.overrides, "r", encoding="utf-8") as handle:
        overrides = json.load(handle)

    client = ASCClient(
        load_env("ASC_ISSUER_ID"),
        load_env("ASC_KEY_ID"),
        load_env("ASC_PRIVATE_KEY_PATH"),
    )
    locales = [item.strip() for item in args.locales.split(",") if item.strip()]

    app = find_app_by_bundle_id(client, args.bundle_id)
    if not app:
        if not args.create_if_missing:
            raise RuntimeError(
                f"No app found for bundle id '{args.bundle_id}'. "
                "Use --create-if-missing to create a new ASC app record."
            )
        print(f"[plan] Create new ASC app for bundle id '{args.bundle_id}'")
        if args.apply:
            app = create_app(client, args.bundle_id, overrides.get("app", {}))
            print(f"[ok] Created app id={app['id']}")
        else:
            print("[audit] Would create app (dry run)")
            return 0

    app_id = app["id"]
    app_name = app.get("attributes", {}).get("name", "")
    print(f"[info] Target app id={app_id} name='{app_name}' bundleId='{args.bundle_id}'")

    app_info = find_app_info(client, app_id)
    warning_count = 0
    failure_count = 0

    warnings, failures = sync_localizations(
        client=client,
        resource_type="appInfoLocalizations",
        collection_path=f"/appInfos/{app_info['id']}/appInfoLocalizations",
        item_path_prefix="/appInfoLocalizations",
        parent_type="appInfo",
        parent_id=app_info["id"],
        locale_payloads=overrides.get("app_info_localizations", {}),
        locales=locales,
        apply=args.apply,
        create_missing_only=args.create_missing_only,
        fail_on_locked=args.fail_on_locked,
    )
    warning_count += warnings
    failure_count += failures

    version = get_or_create_editable_version(
        client,
        app_id,
        args.platform,
        args.version_string,
        args.apply,
    )
    if version and version["id"] != "audit-placeholder":
        warnings, failures = sync_localizations(
            client=client,
            resource_type="appStoreVersionLocalizations",
            collection_path=f"/appStoreVersions/{version['id']}/appStoreVersionLocalizations",
            item_path_prefix="/appStoreVersionLocalizations",
            parent_type="appStoreVersion",
            parent_id=version["id"],
            locale_payloads=overrides.get("version_localizations", {}),
            locales=locales,
            apply=args.apply,
            create_missing_only=args.create_missing_only,
            fail_on_locked=args.fail_on_locked,
        )
        warning_count += warnings
        failure_count += failures
    elif version and version["id"] == "audit-placeholder":
        print("[audit] Version localization updates skipped in dry-run create-placeholder mode")
    else:
        print("[warn] No editable appStoreVersion found.")
        versions = list_versions(client, app_id, args.platform)
        for item in versions:
            attrs = item.get("attributes", {})
            print(
                f"  - version={attrs.get('versionString')} "
                f"state={attrs.get('appStoreState')}"
            )
        print("  Pass --version-string to create a new editable version before applying version localizations.")

    if failure_count:
        print(f"[done] Completed with {failure_count} failure(s) and {warning_count} warning(s)")
        return 1

    print("[done] Metadata audit complete" if not args.apply else "[done] Metadata apply complete")
    if warning_count:
        print(f"[note] Encountered {warning_count} warning(s), usually due to locked ASC state.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
