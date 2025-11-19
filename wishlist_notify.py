#!/usr/bin/env python3
"""Run the `steam_wishlist` spider and show Windows notifications for sale items.

Usage:
  python wishlist_notify.py --url "https://store.steampowered.com/wishlist/profiles/USERID/wishlist/" [--limit 5]

This script runs the Scrapy spider programmatically, collects items, filters
for items on sale, and uses `win10toast` to show a toast for each.
"""
import argparse
import sys
from scrapy.crawler import CrawlerProcess
from scrapy import signals

try:
    from win10toast import ToastNotifier
    TOASTER_AVAILABLE = True
except Exception:
    TOASTER_AVAILABLE = False

from scrapeproj.scrapeproj.spiders.steam_wishlist import SteamWishlistSpider


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=False, help="Steam wishlist URL")
    parser.add_argument("--pid", required=False, help="Steam profile SteamID64 (numeric PID).")
    parser.add_argument("--limit", type=int, default=10, help="Max notifications to show")
    args = parser.parse_args()

    # Resolve URL from --pid if provided
    if not args.url and not args.pid:
        parser.error("Either --url or --pid must be provided")

    if args.pid:
        pid = args.pid.strip()
        # Basic validation: SteamID64 is numeric and typically 17 digits
        import re
        if not re.match(r"^\d{17,20}$", pid):
            parser.error("--pid must be a numeric SteamID64 (usually 17 digits). Got: %s" % pid)
        args.url = f"https://store.steampowered.com/wishlist/profiles/{pid}/wishlist/"

    print(f"Using wishlist URL: {args.url}")

    items = []

    process = CrawlerProcess(settings={
        # avoid writing feed/export files accidentally
        "LOG_ENABLED": True,
    })

    # Prepare toaster before crawl so we can show toasts as items arrive
    toast = ToastNotifier() if TOASTER_AVAILABLE else None

    notified_count = 0

    def _collect(item, response, spider):
        nonlocal notified_count
        items.append(item)

        # Send immediate notification for sale items (during crawl).
        try:
            if item.get("on_sale") and notified_count < args.limit:
                title = item.get("title") or "Unknown"
                discount = item.get("discount_pct")
                final = item.get("final_price")
                orig = item.get("orig_price")
                body_parts = []
                if discount:
                    body_parts.append(f"-{discount}%")
                if final is not None:
                    body_parts.append(f"Now: {final}")
                if orig is not None:
                    body_parts.append(f"Was: {orig}")
                body = " | ".join(body_parts) or item.get("url")

                print(f"NOTIFY (live): {title} — {body}")
                if toast:
                    try:
                        # Use threaded=True so the call returns immediately
                        toast.show_toast(title, body, duration=8, threaded=True)
                    except Exception as e:
                        print("Toast failed:", e)
                notified_count += 1
        except Exception as e:
            # Don't let notification errors stop the crawl
            spider.logger.exception(f"Notification error: {e}")

    # create crawler and attach signal
    crawler = process.create_crawler(SteamWishlistSpider)
    crawler.signals.connect(_collect, signal=signals.item_scraped)

    process.crawl(crawler, wishlist_url=args.url)
    process.start()

    # Summary after crawl
    sales = [i for i in items if i.get("on_sale")]
    if not sales:
        print("No sale items found on wishlist.")
        return

    print(f"Found {len(sales)} sale items; showed {notified_count} notifications (limit {args.limit}).")


if __name__ == "__main__":
    if sys.platform != "win32":
        print("This notifier is designed for Windows (win32).")
    main()
