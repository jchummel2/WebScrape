# WebScrape — Steam Wishlist Notifier & Xbox Game Pass Scraper

Small collection of Scrapy spiders and a Windows notifier for monitoring Steam wishlist sales
and scraping Xbox Game Pass game details. This repository contains a Steam wishlist spider
that detects sale items and a small runner that shows Windows toasts when wishlist games go
on sale.

This README explains how to set up the project, run the spiders, and use the notifier.

---

## Requirements

- Python 3.11+ (your environment)
- A virtual environment is recommended
- See `requirements.txt` for Python dependencies (`scrapy`, `win10toast`)

## Quickstart (PowerShell)

1. Create and activate a virtual environment in the repository root:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Run the Steam wishlist notifier using your SteamID64 (PID) or a wishlist URL.

Using `--pid` (recommended for convenience):

```powershell
python wishlist_notify.py --pid 76561198012345678 --limit 5
```

Or pass the wishlist URL directly:

```powershell
python wishlist_notify.py --url "https://store.steampowered.com/wishlist/profiles/76561198012345678/wishlist/" --limit 5
```

Notes:
- `--limit` caps how many live notifications will be shown during a run.
- The PID (SteamID64) is the numeric identifier for your Steam profile; the script will construct the correct wishlist URL.

## Run the Xbox Game Pass spider

The spider template is at `scrapeproj/scrapeproj/spiders/xbox_gamepass.py`.

To run it and save results to JSON:

```powershell
# from repo root
python -m scrapy crawl xbox_gamepass -o xbox_gamepass.json
```

If the `scrapy` CLI is not available in your shell, use the module form shown above (`python -m scrapy ...`).

## Output

- `wishlist_notify.py` shows Windows toast notifications for items detected as on-sale (requires `win10toast`).
- You can also run `python -m scrapy crawl steam_wishlist -a wishlist_url="<URL>" -o wishlist.json` to dump scraped items.

## Troubleshooting

- Typo: the correct package is `scrapy` (no extra `p`). Installing `scrappy` will fail.
- Steam price information is sometimes rendered client-side (JavaScript) or requires login/account region. If prices are missing, consider:
  - Using the Steam store API endpoints, or
  - Running a headless browser that renders JS (Playwright) to collect prices.
- If Windows toasts do not appear until the script exits, make sure to run the script from PowerShell and have `win10toast` installed in the same Python environment. The notifier now shows toasts as items are scraped (live), and keeps a short summary after the run.

## Customization

- Tweak CSS/XPath selectors in `scrapeproj/scrapeproj/spiders/steam_wishlist.py` and
  `scrapeproj/scrapeproj/spiders/xbox_gamepass.py` if Steam or Xbox site HTML changes.
- To schedule regular checks, add a Windows Task Scheduler job that runs `python wishlist_notify.py --pid <YOUR_PID> --limit <N>`.

## Contributing

Open a pull request with improvements (selector fixes, pipelines, persistence, or better notification behavior). If you want me to add a persistent store (SQLite) or scheduled runner, tell me and I can implement it.

---

Happy scraping — please respect site terms and `robots.txt`.