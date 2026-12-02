
import json
import os
import html
import urllib.request
import urllib.error
from datetime import date

BREVO_API_KEY = os.environ["BREVO_API_KEY"]
TO_EMAIL = os.environ["BREVO_TO_EMAIL"]
FROM_EMAIL = os.environ["BREVO_FROM_EMAIL"]

WEBSITE_URL = "https://tiyasa123.github.io/the-curious-times/"

with open("articles.json", "r", encoding="utf-8") as file:
    edition = json.load(file)

articles = edition.get("articles", [])
anime = edition.get("anime_recommendation", {})

def safe(value):
    return html.escape(str(value or ""))

def make_story(article):
    title = safe(article.get("title", "Untitled story"))
    description = safe(article.get("description", ""))
    source = safe(article.get("source", "Original source"))
    link = article.get("link", "")

    if not link.startswith(("https://", "http://")):
        link = WEBSITE_URL

    return f"""
    <div style="padding:18px 0;border-bottom:1px solid #e8dfd0;">
      <h3 style="font-family:Georgia,serif;font-size:21px;color:#29251f;margin:0 0 10px;">
        {title}
      </h3>
      <p style="font-size:14px;line-height:1.7;color:#514b42;">
        {description}
      </p>
      <p style="font-size:12px;color:#887d6e;">
        {source}
      </p>
      <a href="{html.escape(link, quote=True)}"
         style="color:#a34e35;font-weight:bold;text-decoration:none;">
        Read the full story →
      </a>
    </div>
    """

sections = {
    "Business & Startups": [],
    "Health": [],
    "Anime": [],
    "Science": [],
    "AI & Automation": []
}

for article in articles:
    category = article.get("category", "")
    if category in sections:
        sections[category].append(article)

section_html = ""

for category, stories in sections.items():
    if category == "Anime":
        continue

    section_html += f"""
    <h2 style="font-family:Georgia,serif;color:#a34e35;
               font-size:23px;margin-top:32px;">
      {safe(category)}
    </h2>
    """

    for story in stories:
        section_html += make_story(story)

anime_news = sections["Anime"]

section_html += """
<h2 style="font-family:Georgia,serif;color:#a34e35;
           font-size:23px;margin-top:32px;">Anime</h2>
"""

for story in anime_news:
    section_html += make_story(story)

if anime:
    section_html += f"""
    <div style="background:#f5ead7;padding:20px;margin-top:18px;
                border-radius:12px;">
      <p style="font-size:12px;letter-spacing:2px;color:#a34e35;">
        TODAY'S SURPRISE PICK
      </p>
      <h3 style="font-family:Georgia,serif;font-size:23px;">
        {safe(anime.get("title"))}
      </h3>
      <p style="line-height:1.7;">{safe(anime.get("description"))}</p>
      <p><strong>Genres:</strong> {safe(anime.get("genres"))}</p>
      <p><strong>Why watch?</strong> {safe(anime.get("why_watch"))}</p>
    </div>
    """

edition_date = date.today().strftime("%d %B %Y")

email_html = f"""
<!DOCTYPE html>
<html>
<body style="margin:0;background:#eee8dc;padding:20px;">
<div style="max-width:650px;margin:auto;background:#fffdf7;
            padding:30px;border:1px solid #e5dccd;">

  <p style="text-align:center;font-size:12px;letter-spacing:3px;
            color:#a34e35;">A LITTLE MORE CURIOUS EVERY DAY</p>

  <h1 style="font-family:Georgia,serif;text-align:center;
             font-size:42px;color:#29251f;margin:10px 0;">
    The Curious Times
  </h1>

  <p style="text-align:center;color:#887d6e;">
    Your daily edition · {edition_date}
  </p>

  <hr style="border:0;border-top:2px solid #29251f;margin:25px 0;">

  <p style="font-family:Georgia,serif;font-size:17px;line-height:1.7;">
    A handful of interesting things happening around the world.
    Here's your little daily dose of curiosity.
  </p>

  {section_html}

  <div style="background:#29251f;color:#fffdf7;padding:25px;
              margin-top:35px;text-align:center;">
    <h2 style="font-family:Georgia,serif;">Ready to play?</h2>
    <p>Today's challenge is waiting in the Quiz Playground.</p>
    <a href="{WEBSITE_URL}#quiz"
       style="display:inline-block;background:#e9c77b;color:#29251f;
              padding:12px 20px;text-decoration:none;font-weight:bold;">
      Enter the Quiz Playground →
    </a>
  </div>

  <p style="text-align:center;color:#887d6e;font-size:12px;
            margin-top:30px;">
    Made with curiosity by The Curious Times.
  </p>
  <p style="text-align:center;">
    <a href="{WEBSITE_URL}" style="color:#a34e35;">
      Visit the full newspaper
    </a>
  </p>

</div>
</body>
</html>
"""

payload = {
    "sender": {
        "name": "The Curious Times",
        "email": FROM_EMAIL
    },
    "to": [{"email": TO_EMAIL}],
    "subject": f"The Curious Times | {edition_date}",
    "htmlContent": email_html
}

request = urllib.request.Request(
    "https://api.brevo.com/v3/smtp/email",
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "api-key": BREVO_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json"
    },
    method="POST"
)

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        print("Email sent successfully!")
        print(response.read().decode("utf-8"))

except urllib.error.HTTPError as error:
    print("Brevo rejected the email.")
    print(error.read().decode("utf-8"))
    raise
