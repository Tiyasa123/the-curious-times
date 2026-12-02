
import json
import re
import urllib.request
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path


# --------------------------------------------------
# 1. BASIC SETTINGS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
FEEDS_FILE = BASE_DIR / "feeds.json"
OUTPUT_FILE = BASE_DIR / "articles.json"

MAX_STORIES_PER_FEED = 8

CATEGORY_ORDER = [
    "Business & Startups",
    "Health",
    "Anime",
    "Science",
    "AI & Automation"
]


# --------------------------------------------------
# 2. CLEAN UP ARTICLE TEXT
# --------------------------------------------------

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts)


def clean_text(raw_text):
    if not raw_text:
        return ""

    extractor = TextExtractor()

    try:
        extractor.feed(raw_text)
        text = extractor.get_text()
    except Exception:
        text = raw_text

    text = unescape(text)
    text = re.sub(r"\s+", " ", text)
    text = text.strip()

    # Remove common leftover feed clutter.
    text = re.sub(
        r"^(read more|continue reading)\s*[:\-]?\s*",
        "",
        text,
        flags=re.IGNORECASE
    )

    return text[:500]


# --------------------------------------------------
# 3. READ VALUES FROM RSS OR ATOM
# --------------------------------------------------

def local_tag(tag):
    """Remove XML namespace information from a tag."""
    return tag.split("}")[-1].lower()


def get_child_text(element, possible_names):
    for child in element:
        if local_tag(child.tag) in possible_names:
            value = " ".join(child.itertext()).strip()

            if value:
                return value

    return ""


def get_article_link(element):
    # RSS feeds usually use a <link> element.
    link = get_child_text(element, {"link"})

    if link:
        return link

    # Atom feeds usually use <link href="..."/>.
    for child in element:
        if local_tag(child.tag) == "link":
            href = child.attrib.get("href", "")

            if href:
                return href

    return ""


# --------------------------------------------------
# 4. HANDLE PUBLICATION DATES
# --------------------------------------------------

def parse_date(date_string):
    if not date_string:
        return None

    date_string = date_string.strip()

    # Try RSS date format first.
    try:
        date = parsedate_to_datetime(date_string)

        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)

        return date.astimezone(timezone.utc)

    except (TypeError, ValueError, OverflowError):
        pass

    # Try ISO date format, commonly used by Atom.
    try:
        date = datetime.fromisoformat(
            date_string.replace("Z", "+00:00")
        )

        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)

        return date.astimezone(timezone.utc)

    except ValueError:
        return None


# --------------------------------------------------
# 5. COLLECT STORIES FROM ONE FEED
# --------------------------------------------------

def fetch_feed(feed):
    url = feed["url"]
    source = feed["name"]
    category = feed["category"]

    print(f"Checking: {source}")

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "TheCuriousTimes/1.0"
        }
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            xml_data = response.read()

        root = ET.fromstring(xml_data)

    except Exception as error:
        print(f"Could not fetch {source}: {error}")
        return []

    entries = []

    for element in root.iter():
        if local_tag(element.tag) in {"item", "entry"}:
            entries.append(element)

    stories = []

    for entry in entries[:MAX_STORIES_PER_FEED]:
        title = get_child_text(entry, {"title"})

        description = get_child_text(
            entry,
            {"description", "summary", "content", "encoded"}
        )

        link = get_article_link(entry)

        published = get_child_text(
            entry,
            {
                "pubdate",
                "published",
                "updated",
                "date"
            }
        )

        title = clean_text(title)
        description = clean_text(description)

        if not title or not link:
            continue

        stories.append({
            "title": title,
            "description": description,
            "link": link,
            "published": published,
            "source": source,
            "category": category
        })

    print(f"  Found {len(stories)} stories")
    return stories


# --------------------------------------------------
# 6. CHECK WHETHER AN AI STORY IS REALLY ABOUT AI
# --------------------------------------------------

AI_KEYWORDS = [
    "artificial intelligence",
    "machine learning",
    "generative ai",
    "large language model",
    "chatbot",
    "robot",
    "robotics",
    "automation",
    "deep learning",
    "neural network",
    "openai",
    "chatgpt",
    "google deepmind",
    "anthropic",
    "ai model",
    "ai-powered",
    "automated system"
]


def is_really_about_ai(story):
    text = (
        story["title"] + " " + story["description"]
    ).lower()

    return any(keyword in text for keyword in AI_KEYWORDS)


# --------------------------------------------------
# 7. SCORE HOW INTERESTING A STORY LOOKS
# --------------------------------------------------

CURIOSITY_WORDS = [
    "discovery",
    "discovers",
    "breakthrough",
    "first time",
    "new study",
    "researchers",
    "scientists",
    "reveals",
    "unveils",
    "mystery",
    "unexpected",
    "surprising",
    "unusual",
    "record",
    "launches",
    "raises",
    "funding",
    "innovation",
    "experiment",
    "evidence",
    "new species",
    "solves",
    "explains",
    "promising"
]


def score_story(story, now):
    score = 0

    title = story["title"].lower()
    description = story["description"].lower()
    combined_text = title + " " + description

    # A clear, substantial description is useful.
    if len(description) >= 100:
        score += 4

    # Reward curiosity-provoking words.
    for word in CURIOSITY_WORDS:
        if word in combined_text:
            score += 3

    # Headlines matter more than descriptions.
    for word in CURIOSITY_WORDS:
        if word in title:
            score += 2

    # Prefer recent stories, without choosing only the newest.
    published_date = parse_date(story["published"])

    if published_date:
        age_hours = (
            now - published_date
        ).total_seconds() / 3600

        if age_hours < 0:
            score -= 5
        elif age_hours <= 24:
            score += 30
        elif age_hours <= 72:
            score += 24
        elif age_hours <= 168:
            score += 15
        elif age_hours <= 336:
            score += 5
        else:
            return -1000

    else:
        # Stories without dates are still considered,
        # but receive no freshness bonus.
        score -= 5

    # Small source relevance bonus.
    if story["source"] in {
        "NASA",
        "Anime News Network",
        "TechCrunch"
    }:
        score += 3

    return score


# --------------------------------------------------
# 8. CHOOSE ONE STORY FOR EACH SECTION
# --------------------------------------------------

def select_daily_stories(all_stories):
    now = datetime.now(timezone.utc)

    selected = []

    for category in CATEGORY_ORDER:
        candidates = [
            story for story in all_stories
            if story["category"] == category
        ]

        # Do not fill the AI section with ordinary tech news.
        if category == "AI & Automation":
            candidates = [
                story for story in candidates
                if is_really_about_ai(story)
            ]

        ranked = []

        for story in candidates:
            score = score_story(story, now)

            if score > -1000:
                ranked.append((score, story))

        ranked.sort(
            key=lambda item: item[0],
            reverse=True
        )

        if ranked:
            best_story = ranked[0][1]
            selected.append(best_story)

            print(
                f"Selected for {category}: "
                f"{best_story['title']}"
            )

        else:
            print(f"No suitable story found for {category}")

    return selected


# --------------------------------------------------
# 9. DAILY ANIME RECOMMENDATION
# --------------------------------------------------

ANIME_RECOMMENDATIONS = [
    {
        "title": "Barakamon",
        "genres": "Slice of Life, Comedy",
        "description": "A young calligrapher moves to a quiet island and finds his world turned upside down by its lively residents.",
        "why_watch": "A warm, funny story about creativity, community and starting over."
    },
    {
        "title": "Violet Evergarden",
        "genres": "Drama, Fantasy",
        "description": "A former soldier becomes a letter writer, trying to understand the emotions behind the words people leave unsaid.",
        "why_watch": "Beautiful animation and thoughtful stories about human connection."
    },
    {
        "title": "Mob Psycho 100",
        "genres": "Action, Comedy, Supernatural",
        "description": "A quiet teenager with extraordinary psychic powers tries to grow as a person rather than rely on his abilities.",
        "why_watch": "Wildly creative animation with a surprisingly heartfelt centre."
    },
    {
        "title": "A Place Further Than the Universe",
        "genres": "Adventure, Drama",
        "description": "Four high-school girls set out on an unlikely journey towards Antarctica.",
        "why_watch": "An uplifting adventure about friendship, courage and taking the first step."
    },
    {
        "title": "The Apothecary Diaries",
        "genres": "Mystery, Historical",
        "description": "A sharp-witted young woman working in an imperial palace uses her knowledge of medicine to unravel unusual mysteries.",
        "why_watch": "Clever mysteries, fascinating details and a wonderfully curious lead."
    },
    {
        "title": "Haikyuu!!",
        "genres": "Sports, Comedy",
        "description": "A determined young volleyball player joins a team full of contrasting personalities and big ambitions.",
        "why_watch": "A wonderfully energetic story about teamwork and persistence."
    },
    {
        "title": "Frieren: Beyond Journey's End",
        "genres": "Fantasy, Adventure",
        "description": "After a great adventure ends, an elf mage begins a new journey to understand the people and memories she has outlived.",
        "why_watch": "A gentle, thoughtful take on time, friendship and what makes a life meaningful."
    },
    {
        "title": "Odd Taxi",
        "genres": "Mystery, Thriller",
        "description": "A quiet taxi driver gets tangled in a strange web of conversations and disappearances across a city.",
        "why_watch": "A tightly woven mystery where seemingly ordinary details matter."
    },
    {
        "title": "Keep Your Hands Off Eizouken!",
        "genres": "Comedy, Creative",
        "description": "Three students team up to bring their wildly imaginative animation ideas to life.",
        "why_watch": "A joyful celebration of imagination and the process of making things."
    },
    {
        "title": "Natsume's Book of Friends",
        "genres": "Supernatural, Slice of Life",
        "description": "A boy who can see spirits inherits a book connecting him to supernatural beings from his grandmother's past.",
        "why_watch": "Gentle, atmospheric stories about kindness, loneliness and belonging."
    },
    {
        "title": "Erased",
        "genres": "Mystery, Thriller",
        "description": "A young man finds himself sent back to childhood and gets a chance to prevent a series of tragic events.",
        "why_watch": "A gripping mystery with emotional stakes."
    },
    {
        "title": "Laid-Back Camp",
        "genres": "Slice of Life, Adventure",
        "description": "A group of girls discover the small joys of camping, nature and spending time together.",
        "why_watch": "A cosy watch full of beautiful landscapes and peaceful moments."
    }
]


def choose_anime_recommendation():
    today = datetime.now(timezone.utc).date()

    # The same recommendation appears throughout the day.
    index = today.toordinal() % len(ANIME_RECOMMENDATIONS)

    recommendation = ANIME_RECOMMENDATIONS[index].copy()
    recommendation["date"] = today.isoformat()

    return recommendation


# --------------------------------------------------
# 10. MAIN PROGRAM
# --------------------------------------------------

def main():
    print("\nTHE CURIOUS TIMES")
    print("Building today's edition...\n")

    if not FEEDS_FILE.exists():
        print("Error: feeds.json was not found.")
        return

    with open(FEEDS_FILE, "r", encoding="utf-8") as file:
        feed_data = json.load(file)

    feeds = feed_data.get("feeds", [])

    all_stories = []

    for feed in feeds:
        stories = fetch_feed(feed)
        all_stories.extend(stories)

    # Remove duplicate articles using their links.
    unique_stories = {}
    for story in all_stories:
        unique_stories[story["link"]] = story

    all_stories = list(unique_stories.values())

    print(f"\nTotal unique candidate stories: {len(all_stories)}")

    selected_stories = select_daily_stories(all_stories)

    anime_recommendation = choose_anime_recommendation()

    edition = {
        "edition_created": datetime.now(timezone.utc).isoformat(),
        "total_stories": len(selected_stories),
        "candidate_stories": len(all_stories),
        "articles": selected_stories,
        "anime_recommendation": anime_recommendation
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            edition,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\n--------------------------------")
    print("Today's edition has been created!")
    print(f"Selected news stories: {len(selected_stories)}")
    print(f"Anime pick: {anime_recommendation['title']}")
    print(f"Saved to: {OUTPUT_FILE}")
    print("--------------------------------")


if __name__ == "__main__":
    main()
