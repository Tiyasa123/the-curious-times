
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from html import unescape
from html.parser import HTMLParser
from datetime import datetime, timezone


class TextExtractor(HTMLParser):
    """Extract readable text from HTML descriptions."""

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts)


def clean_text(raw_text):
    """Remove HTML tags and clean up text."""

    parser = TextExtractor()

    try:
        parser.feed(raw_text or "")
        text = " ".join(parser.get_text().split())
    except Exception:
        text = re.sub(r"<[^>]+>", " ", raw_text or "")

    return unescape(text)


def get_value(element, possible_names):
    """Find a field in RSS or Atom XML."""

    if element is None:
        return ""

    for child in element:
        tag = child.tag.split("}")[-1].lower()

        if tag in possible_names:
            return "".join(child.itertext()).strip()

    return ""


def fetch_feed(feed):
    """Download and read one RSS or Atom feed."""

    print("Reading:", feed["name"])

    request = urllib.request.Request(
        feed["url"],
        headers={"User-Agent": "TheCuriousTimes/1.0"}
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            xml_data = response.read()

        root = ET.fromstring(xml_data)

        stories = []

        # RSS feeds usually use <item>.
        # Atom feeds usually use <entry>.
        entries = [
            element for element in root.iter()
            if element.tag.split("}")[-1].lower() in ("item", "entry")
        ]

        for entry in entries[:8]:

            title = get_value(entry, ["title"])
            description = get_value(
                entry,
                ["description", "summary", "content", "encoded"]
            )

            link = get_value(entry, ["link", "guid"])

            # Atom links sometimes store the URL as an attribute.
            if not link:
                for child in entry:
                    if child.tag.split("}")[-1].lower() == "link":
                        link = child.attrib.get("href", "")
                        break

            published = get_value(
                entry,
                ["pubdate", "published", "updated", "date"]
            )

            if title and link:
                stories.append({
                    "title": clean_text(title),
                    "description": clean_text(description)[:500],
                    "link": link,
                    "published": published,
                    "source": feed["name"],
                    "category": feed["category"]
                })

        print("  Found", len(stories), "stories")
        return stories

    except Exception as error:
        print("  Could not read feed:", error)
        return []


def main():

    with open("feeds.json", "r", encoding="utf-8") as file:
        config = json.load(file)

    all_stories = []
    seen_links = set()

    for feed in config["feeds"]:

        stories = fetch_feed(feed)

        for story in stories:

            if story["link"] not in seen_links:
                seen_links.add(story["link"])
                all_stories.append(story)

    # Newest first where publication dates are available.
    all_stories.sort(
        key=lambda story: story["published"],
        reverse=True
    )

    output = {
        "edition_created": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_stories": len(all_stories),
        "articles": all_stories
    }

    with open("articles.json", "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)

    print("\n-----------------------------")
    print("THE CURIOUS TIMES")
    print("Stories collected:", len(all_stories))
    print("Saved to articles.json")
    print("-----------------------------")


if __name__ == "__main__":
    main()
