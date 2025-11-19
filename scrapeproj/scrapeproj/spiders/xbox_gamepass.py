import scrapy


class XboxGamepassSpider(scrapy.Spider):
    name = "xbox_gamepass"
    allowed_domains = ["xbox.com"]
    start_urls = ["https://www.xbox.com/en-US/xbox-game-pass/games"]

    # Keep polite defaults and obey robots.txt; tweak as needed
    custom_settings = {
        "ROBOTSTXT_OBEY": True,
        "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 8,
        "USER_AGENT": "scrapeproj-bot (+https://github.com/yourname)",
    }

    def parse(self, response):
        """
        Parse the listing page for game tiles/links. The Xbox site changes layout
        occasionally, so this uses a few fallbacks. Adjust the CSS/XPath selectors
        below if you inspect the current site and find different markup.
        """
        # Try several likely card selectors; pick the first that matches
        selectors = [
            "a.c-gallery-card",
            "a.m-channel-placement-item",
            "a[class*='game-card']",
            "div.grid a[href*='/en-US/games/']",
            "a[href*='/games/']",
        ]

        cards = []
        for sel in selectors:
            cards = response.css(sel)
            if cards:
                break

        # Fallback: any anchor that looks like a game link
        if not cards:
            cards = response.css("a[href*='/games/']")

        for card in cards:
            href = card.attrib.get("href") or card.css("::attr(data-href)").get()
            if not href:
                continue
            url = response.urljoin(href)

            # Attempt to get a sensible title
            title = (card.css("h3::text").get() or card.css("h2::text").get()
                     or card.css("::text").get())
            if title:
                title = title.strip()

            # Image (if present)
            image = card.css("img::attr(src)").get() or card.css("img::attr(data-src)").get()

            # Yield a lightweight listing item and follow link for details
            yield {
                "title": title,
                "url": url,
                "image": response.urljoin(image) if image else None,
            }

            # Follow game detail page to extract richer metadata
            yield scrapy.Request(url, callback=self.parse_game)

        # Pagination (if the site uses next links)
        next_page = response.css("a[rel='next']::attr(href)").get() or response.css("a.next::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)

    def parse_game(self, response):
        """
        Extract details from an individual game page.
        The selectors here are best-effort and should be adjusted after inspecting
        the live page HTML for the fields you care about.
        """
        title = response.css("h1::text, .product-title::text").get()
        if title:
            title = title.strip()

        description = (
            response.css("meta[name='description']::attr(content)").get()
            or response.css(".description::text, .game-description::text").get()
        )
        if description:
            description = description.strip()

        genres = response.css("a[href*='/genres/']::text").getall()
        genres = [g.strip() for g in genres if g and g.strip()]

        release = None
        # Best-effort release date extraction (site-specific)
        rel = response.xpath("//text()[contains(., 'Release')]/following::text()[1]").get()
        if rel:
            release = rel.strip()

        platforms = response.css(".platforms img::attr(alt), .platforms span::text").getall()
        platforms = [p.strip() for p in platforms if p and p.strip()]

        image = (
            response.css("meta[property='og:image']::attr(content)").get()
            or response.css("img.hero::attr(src)").get()
        )

        availability = None
        if "Game Pass" in response.text or "Xbox Game Pass" in response.text:
            availability = "Game Pass"

        yield {
            "title": title,
            "url": response.url,
            "description": description,
            "genres": genres,
            "release_date": release,
            "platforms": platforms,
            "image": response.urljoin(image) if image else None,
            "availability": availability,
        }
