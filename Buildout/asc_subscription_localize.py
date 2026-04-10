#!/usr/bin/env python3
"""Audit or apply App Store Connect subscription localizations.

The input JSON should follow this shape:

{
  "products": {
    "com.example.app.pro.monthly": {
      "en-US": {
        "name": "My App Pro Monthly",
        "description": "7 days free, then $4.99/month."
      }
    }
  }
}
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Dict, Optional

from asc_common import (
    ASCClient,
    ASCRequestError,
    attrs_match,
    describe_errors,
    first_data,
    is_locked_state_error,
    load_env,
)

MAX_DISPLAY_NAME_LENGTH = 30
MAX_DESCRIPTION_LENGTH = 45


def find_app_by_bundle_id(client: ASCClient, bundle_id: str) -> Optional[dict]:
    response = client.get("/apps", params={"filter[bundleId]": bundle_id, "limit": 1})
    return first_data(response)


def subscription_map_for_app(client: ASCClient, app_id: str) -> Dict[str, dict]:
    response = client.get(
        f"/apps/{app_id}/subscriptionGroups",
        params={"include": "subscriptions", "limit": 200},
    )
    subscriptions: Dict[str, dict] = {}
    for item in response.get("included", []):
        if item.get("type") != "subscriptions":
            continue
        product_id = item.get("attributes", {}).get("productId")
        if product_id:
            subscriptions[product_id] = item
    return subscriptions


def existing_subscription_localizations(client: ASCClient, subscription_id: str) -> Dict[str, dict]:
    response = client.get(
        f"/subscriptions/{subscription_id}/subscriptionLocalizations",
        params={"limit": 200},
    )
    existing: Dict[str, dict] = {}
    for item in response.get("data", []):
        locale = item.get("attributes", {}).get("locale")
        if locale:
            existing[locale] = item
    return existing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--products", required=True, help="Comma-separated product IDs")
    parser.add_argument("--localizations", required=True)
    parser.add_argument("--create-missing-only", action="store_true")
    parser.add_argument("--fail-on-locked", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def validate_localized_attrs(product_id: str, locale: str, attrs: dict) -> None:
    name = attrs.get("name", "")
    description = attrs.get("description", "")

    if len(name) < 2 or len(name) > MAX_DISPLAY_NAME_LENGTH:
        raise RuntimeError(
            f"Invalid subscription name for {product_id} [{locale}]: "
            f"{len(name)} chars (must be 2-{MAX_DISPLAY_NAME_LENGTH})"
        )

    if len(description) > MAX_DESCRIPTION_LENGTH:
        raise RuntimeError(
            f"Invalid subscription description for {product_id} [{locale}]: "
            f"{len(description)} chars (must be <= {MAX_DESCRIPTION_LENGTH})"
        )


def main() -> int:
    args = parse_args()

    with open(args.localizations, "r", encoding="utf-8") as handle:
        config = json.load(handle)

    client = ASCClient(
        load_env("ASC_ISSUER_ID"),
        load_env("ASC_KEY_ID"),
        load_env("ASC_PRIVATE_KEY_PATH"),
    )
    app = find_app_by_bundle_id(client, args.bundle_id)
    if not app:
        raise RuntimeError(f"No app found for bundle id '{args.bundle_id}'")

    product_ids = [value.strip() for value in args.products.split(",") if value.strip()]
    sub_map = subscription_map_for_app(client, app["id"])
    warnings = 0
    failures = 0

    for product_id in product_ids:
        subscription = sub_map.get(product_id)
        if not subscription:
            print(f"[warn] Subscription not found for product '{product_id}'")
            warnings += 1
            continue

        subscription_id = subscription["id"]
        existing = existing_subscription_localizations(client, subscription_id)
        locale_map = config.get("products", {}).get(product_id, {})
        if not locale_map:
            print(f"[skip] No localization payload for product '{product_id}'")
            continue

        print(f"[info] Processing subscription product '{product_id}' id={subscription_id}")

        for locale, attrs in locale_map.items():
            validate_localized_attrs(product_id, locale, attrs)

            if locale in existing:
                current = existing[locale]
                current_attrs = current.get("attributes", {})
                loc_id = current["id"]

                if attrs_match(current_attrs, attrs):
                    print(f"[skip] subscriptionLocalization locale={locale} already matches desired values")
                    continue

                if args.create_missing_only:
                    print(f"[skip] subscriptionLocalization locale={locale} exists and --create-missing-only was set")
                    continue

                print(f"[plan] PATCH subscriptionLocalization locale={locale} id={loc_id}")
                if args.dry_run:
                    continue

                try:
                    client.patch(
                        f"/subscriptionLocalizations/{loc_id}",
                        {
                            "data": {
                                "type": "subscriptionLocalizations",
                                "id": loc_id,
                                "attributes": attrs,
                            }
                        },
                    )
                except ASCRequestError as exc:
                    if is_locked_state_error(exc) and not args.fail_on_locked:
                        warnings += 1
                        print(f"[warn] Skipped locked subscriptionLocalization locale={locale}: {describe_errors(exc)}")
                    else:
                        failures += 1
                        print(f"[error] Failed to patch subscriptionLocalization locale={locale}: {describe_errors(exc)}")
                continue

            print(f"[plan] POST subscriptionLocalization locale={locale}")
            if args.dry_run:
                continue

            try:
                client.post(
                    "/subscriptionLocalizations",
                    {
                        "data": {
                            "type": "subscriptionLocalizations",
                            "attributes": {"locale": locale, **attrs},
                            "relationships": {
                                "subscription": {
                                    "data": {"type": "subscriptions", "id": subscription_id}
                                }
                            },
                        }
                    },
                )
            except ASCRequestError as exc:
                if is_locked_state_error(exc) and not args.fail_on_locked:
                    warnings += 1
                    print(f"[warn] Skipped locked subscriptionLocalization locale={locale}: {describe_errors(exc)}")
                else:
                    failures += 1
                    print(f"[error] Failed to create subscriptionLocalization locale={locale}: {describe_errors(exc)}")

    print("[note] Review screenshots, review notes, pricing, and availability in App Store Connect.")
    if failures:
        print(f"[done] Subscription localization run finished with {failures} failure(s) and {warnings} warning(s)")
        return 1

    print("[done] Subscription localization audit complete" if args.dry_run else "[done] Subscription localization apply complete")
    if warnings:
        print(f"[note] Encountered {warnings} warning(s), usually due to locked ASC state.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
