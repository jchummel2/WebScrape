import re
import scrapy


def parse_price(text):
    """Return float price from a string like '$12.34' or '£9.99' or 'Free'."""
    if not text:
        return None
    text = text.strip()
    if not text:
        return None
    if text.lower().startswith("free"):
        return 0.0
    # Remove currency symbols and non-numeric characters except dot and comma
    cleaned = re.sub(r"[^0-9.,-]", "", text)
    # Replace comma with dot if comma looks like decimal separator (basic heuristic)
    if cleaned.count(',') == 1 and cleaned.count('.') == 0:
        cleaned = cleaned.replace(',', '.')
    cleaned = cleaned.replace(',', '')
    try:
        return float(cleaned)
    except Exception:
        return None


class SteamWishlistSpider(scrapy.Spider):
    name = "steam_wishlist"
    allowed_domains = ["store.steampowered.com", "steamcommunity.com"]

    custom_settings = {
        "ROBOTSTXT_OBEY": True,
        "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 4,
        "USER_AGENT": "scrapeproj-wishlist-bot (+https://github.com/yourname)",
    }

    def __init__(self, wishlist_url=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not wishlist_url:
            raise ValueError("Provide the wishlist URL with -a wishlist_url=<URL>")
        self.start_urls = [wishlist_url]

    def parse(self, response):
        """Parse the wishlist page, yield item dicts for each entry.

        This spider uses best-effort selectors; Steam sometimes renders some
        data by JavaScript. If prices are missing, consider using the store
        API or a logged-in session.
        """
        # Attempt to find wishlist entries (common patterns)
        rows = response.css("div.wishlistRow, .wishlistRow, .wishlistRowItem, .wishlist_item, .wishlistRowItem")

        # fallback: any anchor to /app/ on the page likely belongs to wishlist
        if not rows:
            rows = response.css("a[href*='/app/']")

        seen = set()
        for row in rows:
            # app id often present in data-appid or in href like /app/570/
            appid = row.attrib.get("data-appid") or row.attrib.get("data-appid")
            href = None
            if not appid:
                href = row.css("a::attr(href)").get() or row.attrib.get('href')
                if href:
                    m = re.search(r"/app/(\d+)", href)
                    if m:
                        appid = m.group(1)

            if not appid and href:
                # use href as unique key
                key = href
            else:
                key = appid

            if not key or key in seen:
                continue
            seen.add(key)

            # Title
            title = row.css(".wishlistRowItemText .title::text, .wishlistRowItemMainContent .title::text, .wishlist_row_name::text, .title::text").get()
            if not title:
                title = row.css("a::text").get()
            if title:
                title = title.strip()

            # Links
            url = None
            if href:
                url = response.urljoin(href)
            else:
                url = row.css("a::attr(href)").get()
                if url:
                    url = response.urljoin(url)

            # Prices and discounts
            final_price_text = row.css(".discount_final_price::text, .price::text, .wishlist_price::text").get()
            orig_price_text = row.css(".discount_original_price::text, .original_price::text").get()
            discount_pct_text = row.css(".discount_pct::text, .wishlist_discount_pct::text").get()

            final_price = parse_price(final_price_text)
            orig_price = parse_price(orig_price_text)
            discount_pct = None
            if discount_pct_text:
                m = re.search(r"(-?\d+)%", discount_pct_text)
                if m:
                    discount_pct = int(m.group(1))

            on_sale = False
            if discount_pct and discount_pct != 0:
                on_sale = True
            elif orig_price is not None and final_price is not None and final_price < orig_price:
                on_sale = True

            item = {
                "appid": appid,
                "title": title,
                "url": url,
                "final_price": final_price,
                "orig_price": orig_price,
                "discount_pct": discount_pct,
                "on_sale": on_sale,
            }

            # If we don't have a reliable title, or the item is on sale, follow
            # the store page to extract the canonical game name (helps with
            # truncated/missing titles on the wishlist page).
            if url and (on_sale or not title):
                yield scrapy.Request(url, callback=self.parse_game, meta={"partial": item})
            else:
                yield item

    def parse_game(self, response):
        """Enrich partial item with canonical title (and prices) from the store page."""
        partial = response.meta.get("partial", {})

        # Try common Steam store title selectors
        title = (
            response.css("div.apphub_AppName::text").get()
            or response.css("h1.apphub_AppName::text").get()
            or response.css("meta[property='og:title']::attr(content)").get()
            or response.css("meta[name='twitter:title']::attr(content)").get()
        )
        if title:
            title = title.strip()

        # Try to extract prices from store page as fallback
        # Try several selectors for prices; avoid invalid pseudo-element selectors
        final_price_text = response.css(
            "div.game_purchase_price::text, div.discount_final_price::text, .game_area_purchase_price::text"
        ).get()
        # The old selector used an invalid pseudo-element `::strike`; instead
        # select the `strike` element as a descendant to get the original price.
        orig_price_text = response.css(
            "div.discount_original_price::text, .game_area_purchase_price strike::text"
        ).get()
        final_price = parse_price(final_price_text) if final_price_text else partial.get("final_price")
        orig_price = parse_price(orig_price_text) if orig_price_text else partial.get("orig_price")

        # Merge and yield
        merged = dict(partial)
        if title:
            merged["title"] = title
        merged["final_price"] = final_price
        merged["orig_price"] = orig_price

        # Re-evaluate on_sale based on enriched prices
        on_sale = merged.get("on_sale")
        if not on_sale:
            if merged.get("final_price") is not None and merged.get("orig_price") is not None and merged["final_price"] < merged["orig_price"]:
                on_sale = True
        merged["on_sale"] = on_sale

        yield merged
