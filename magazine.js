
let current = 0;
let pages = [];
let dots = [];

const main = document.querySelector("main");
const cover = document.querySelector(".page.cover");

const categoryIcons = {
  "World": "🌍",
  "Technology & AI": "🤖",
  "Business & Startups": "🚀",
  "Health & Wellness": "🌿",
  "Science & Discoveries": "🔭",
  "Anime": "🎌",
  "Money & Markets": "💰",
  "Internet Discoveries": "🪄"
};

const colours = ["sage", "lavender", "yellow", "pink"];

async function loadNews() {
  try {
    const response = await fetch("articles.json");

    if (!response.ok) {
      throw new Error("Could not load articles.json");
    }

    const data = await response.json();
    const articles = data.articles.slice(0, 10);

    // Remove the old sample stories.
    document.querySelectorAll(".page:not(.cover)")
      .forEach(page => page.remove());

    // Update the edition date.
    const date = new Date(data.edition_created);

    document.getElementById("edition-date").textContent =
      date.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "long",
        year: "numeric"
      });

    // Create one magazine page for each story.
    articles.forEach((article, index) => {
      const page = document.createElement("section");
      page.className = "page";

      const category = document.createElement("div");
      category.className = "eyebrow";
      category.textContent = article.category;

      const heading = document.createElement("h2");
      heading.textContent = article.title;

      const art = document.createElement("div");
      art.className = "art " + colours[index % colours.length];

      const icon = document.createElement("span");
      icon.textContent = categoryIcons[article.category] || "✨";
      art.appendChild(icon);

      const description = document.createElement("p");
      description.textContent =
        article.description || "Open the original story to learn more.";

      const source = document.createElement("div");
      source.className = "source-note";
      source.textContent = "SOURCE: " + article.source;

      const link = document.createElement("a");
      link.href = article.link;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Read the full story →";

      page.append(category, heading, art, description, source, link);
      main.insertBefore(page, document.getElementById("dots"));
    });

    // Rebuild the page navigation.
    setupNavigation();

  } catch (error) {
    console.error(error);

    const message = document.createElement("p");
    message.textContent =
      "Today's stories couldn't be loaded. Please try again later.";

    main.appendChild(message);
  }
}

function setupNavigation() {
  pages = document.querySelectorAll(".page");
  const dotsContainer = document.getElementById("dots");

  dotsContainer.innerHTML = "";

  pages.forEach((page, index) => {
    const dot = document.createElement("div");
    dot.className = "dot";
    dot.addEventListener("click", () => showPage(index));
    dotsContainer.appendChild(dot);
  });

  dots = document.querySelectorAll(".dot");
  current = 0;
  showPage(0);
}

function showPage(index) {
  pages.forEach(page => page.classList.remove("active"));
  pages[index].classList.add("active");

  current = index;

  document.getElementById("page-label").textContent =
    current === 0 ? "THE COVER" : "TODAY'S STORIES";

  document.getElementById("page-count").textContent =
    String(current + 1).padStart(2, "0") +
    " / " + String(pages.length).padStart(2, "0");

  document.getElementById("progress-fill").style.width =
    ((current + 1) / pages.length * 100) + "%";

  document.getElementById("prev").disabled = current === 0;
  document.getElementById("next").disabled =
    current === pages.length - 1;

  dots.forEach((dot, index) => {
    dot.classList.toggle("active", index === current);
  });

  window.scrollTo({ top: 0, behavior: "smooth" });
}

function move(direction) {
  const nextPage = current + direction;

  if (nextPage >= 0 && nextPage < pages.length) {
    showPage(nextPage);
  }
}

// Mobile swipe navigation.
let touchStartX = 0;

document.addEventListener("touchstart", event => {
  touchStartX = event.changedTouches[0].screenX;
}, { passive: true });

document.addEventListener("touchend", event => {
  const difference =
    event.changedTouches[0].screenX - touchStartX;

  if (Math.abs(difference) > 70) {
    move(difference < 0 ? 1 : -1);
  }
}, { passive: true });

// Start the magazine.
loadNews();
