import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error, sync_playwright

from .workflow import ReviewRequired, process_order


def main():
    parser = argparse.ArgumentParser(description="SIP-1001 siparişini tarayıcıda hazırla.")
    parser.add_argument("--record", action="store_true", help="Adımları yavaşlat ve WebM kaydı al.")
    args = parser.parse_args()
    origin = os.environ.get("DEMO_ORIGIN", "http://127.0.0.1:8010").rstrip("/")
    url = urlsplit(origin)
    if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "simulation"}
            or url.username or url.path or url.query or url.fragment):
        parser.error("Yalnızca yerel simülasyon adresi kullanılabilir.")

    def report(message):
        print(message, flush=True)
        if args.record:
            time.sleep(1.8)

    size = {"width": 1280, "height": 900}
    options = {}
    if args.record:
        options = {"record_video_dir": "/tmp" if os.name == "posix" else "test-results",
                   "record_video_size": size}
    with sync_playwright() as driver:
        browser = driver.chromium.launch()
        context = browser.new_context(locale="tr-TR", viewport=size, **options)
        page = context.new_page()
        try:
            result = process_order(page, origin, report)
            print(f"SIP-1001 | {result.invoice_number} | Stok {result.remaining_stock} | Kargo Hazır")
        finally:
            context.close()
            if args.record:
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
                path = Path("test-results") / f"SIP-1001-{stamp}.webm"
                page.video.save_as(path)
                page.video.delete()
                print(f"Kayıt · {path}")
            browser.close()


if __name__ == "__main__":
    try:
        main()
    except ReviewRequired as exc:
        print(f"İnceleme gerekiyor · {exc}", file=sys.stderr)
        sys.exit(2)
    except Error as exc:
        print(f"Tarayıcı hatası · {exc}", file=sys.stderr)
        sys.exit(1)
