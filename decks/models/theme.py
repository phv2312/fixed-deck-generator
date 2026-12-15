from typing import Literal

ThemeName = Literal["green", "orange"]
DEFAULT_THEME: ThemeName = "green"

# Semantic tokens. Slides reference these names as CSS variables.
THEMES: dict[str, dict[str, str]] = {
    "green": {
        "bg": "#FFFFFF",
        "text": "#1F2937",
        "muted": "#6B7280",
        "primary": "#0B3D2E",
        "accent": "#2FA37A",
        "light": "#A7E3D2",
        "ink": "#06281E",
        "tint": "#D5F0E6",
        "grid": "#D1D5DB",
    },
    # graphite text and headings with a burnt-orange accent on white,
    # instead of a cream/terracotta look
    "orange": {
        "bg": "#FFFFFF",
        "text": "#1F2933",
        "muted": "#667085",
        "primary": "#1F2933",
        "accent": "#D9480F",
        "light": "#FFC8A2",
        "ink": "#0F1419",
        "tint": "#F4F1EE",
        "grid": "#D9D5D0",
    },
}
# What each token is for. The slide writer reads this list in its prompt.
TOKEN_ROLES: dict[str, str] = {
    "primary": "headings and key text; the strongest dark shade",
    "accent": "the one highlighted series, node or number",
    "light": "secondary fills next to accent",
    "tint": "soft background panels and bands",
    "muted": "axis labels, captions and secondary text",
    "grid": "axes, grid lines and borders",
    "text": "default body text",
    "ink": "text on a primary or accent fill",
    "bg": "the slide background; also text on a primary or accent fill",
}
# One family on purpose (the owner's reference decks are sans); fonts that exist on every machine
# keep a later PPTX export predictable.
FONT = "'Helvetica Neue', Helvetica, Arial, sans-serif"
