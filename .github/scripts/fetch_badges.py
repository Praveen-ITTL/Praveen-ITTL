import os
import re
import urllib.request
from playwright.sync_api import sync_playwright

PROFILE_URL = os.environ.get(
    "GOOGLE_PROFILE_URL", "https://me.developers.google.com/u/npraveenkumar"
)
README_PATH = "README.md"
BADGES_DIR = "badges"
START_MARKER = "<!-- GOOGLE-BADGES:START -->"
END_MARKER = "<!-- GOOGLE-BADGES:END -->"


def fetch_badges(url: str) -> list[dict]:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, wait_until="networkidle", timeout=60000)
        # Give the SPA a moment to finish rendering badge cards
        page.wait_for_timeout(4000)

        badges = page.evaluate(
            """() => {
                const results = [];
                const seen = new Set();
                const imgs = document.querySelectorAll('img');
                for (const img of imgs) {
                    const src = img.src || '';
                    if (
                        src.includes('profile/badges') ||
                        src.includes('badge') ||
                        (src.includes('googleusercontent.com') && img.width >= 48 && img.width <= 250)
                    ) {
                        if (seen.has(src)) continue;
                        seen.add(src);
                        const alt = (img.alt || '').trim();
                        const card = img.closest('a, [role="listitem"], div');
                        const title = alt || (card ? (card.innerText || '').split('\\n')[0].trim() : 'Google Badge');
                        results.push({ src, title: title || 'Google Badge' });
                    }
                }
                return results;
            }"""
        )
        browser.close()
        return badges


def download_badges(badges: list[dict]) -> list[dict]:
    os.makedirs(BADGES_DIR, exist_ok=True)
    local_badges = []
    for idx, b in enumerate(badges, start=1):
        src = b["src"]
        ext = ".svg" if ".svg" in src.lower() else ".png"
        filename = f"badge_{idx:02d}{ext}"
        filepath = os.path.join(BADGES_DIR, filename)
        try:
            urllib.request.urlretrieve(src, filepath)
            local_badges.append({"src": f"./{BADGES_DIR}/{filename}", "title": b["title"]})
        except Exception as e:
            print(f"Failed to download {src}: {e}")
    return local_badges


def build_section(badges: list[dict]) -> str:
    if not badges:
        return (
            f"{START_MARKER}\n"
            f"_No public badges found yet. Make sure your [Google Developer Profile]({PROFILE_URL}) is public._\n"
            f"{END_MARKER}"
        )

    items = "\n".join(
        f'  <img src="{b["src"]}" alt="{b["title"]}" title="{b["title"]}" width="80" height="80" />'
        for b in badges
    )
    return (
        f"{START_MARKER}\n"
        f'<p align="left">\n'
        f"{items}\n"
        f"</p>\n"
        f"{END_MARKER}"
    )


def update_readme(section: str) -> bool:
    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}", re.DOTALL
    )
    if pattern.search(content):
        new_content = pattern.sub(section, content)
    else:
        new_content = content.rstrip() + f"\n\n## Google Developer Badges\n\n{section}\n"

    if new_content == content:
        return False

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(new_content)
    return True


if __name__ == "__main__":
    badges = fetch_badges(PROFILE_URL)
    print(f"Fetched {len(badges)} badge(s).")
    local_badges = download_badges(badges)
    section = build_section(local_badges)
    changed = update_readme(section)
    print(f"README updated: {changed}")
