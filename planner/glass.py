"""Soft "liquid glass" look: a blurred colour backdrop with frosted, rounded cards on top.

Cards are Streamlit containers whose key starts with ``glass`` (Streamlit adds the CSS class
``st-key-<key>``), plus metric cards, tabs and the sidebar. Kept light on purpose: low-alpha fills
and a gentle blur, so text stays easy to read in both light and dark mode.
"""


def css(dark: bool, hide_sidebar: bool = False) -> str:
    if dark:
        base = "#0b0d14"
        blobs = ("rgba(99,102,241,.50)", "rgba(168,85,247,.36)", "rgba(20,184,166,.30)", "rgba(236,72,153,.26)")
        glass, edge, shine, shadow = "rgba(24,28,40,.46)", "rgba(255,255,255,.09)", "rgba(255,255,255,.06)", "rgba(0,0,0,.35)"
        side = "rgba(16,19,28,.50)"
        pill = "rgba(255,255,255,.10)"
    else:
        # light: one cool hue family at low strength, so the backdrop reads as a soft tint, not colour patches
        base = "#f4f6fb"
        blobs = ("rgba(129,140,248,.30)", "rgba(167,139,250,.20)", "rgba(56,189,248,.18)", "rgba(244,114,182,.10)")
        # cards: whiter than the backdrop, with a thin dark hairline so their edges show on white
        glass, edge, shine, shadow = "rgba(255,255,255,.66)", "rgba(15,23,42,.07)", "rgba(255,255,255,.95)", "rgba(30,41,90,.07)"
        side = "rgba(255,255,255,.58)"
        pill = "#ffffff"
    card = f"""
        background: {glass};
        backdrop-filter: blur(22px) saturate(160%);
        -webkit-backdrop-filter: blur(22px) saturate(160%);
        border: 1px solid {edge};
        box-shadow: 0 10px 34px {shadow}, inset 0 1px 0 {shine};
    """
    hide = """
        [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stSidebarHeader"] {display:none !important}
    """ if hide_sidebar else ""
    return f"""<style>
    .stApp {{ background: {base}; }}
    .stApp::before {{
        content: ""; position: fixed; inset: -12%; z-index: 0; pointer-events: none;
        background:
            radial-gradient(38% 34% at 12% 18%, {blobs[0]}, transparent 70%),
            radial-gradient(34% 32% at 88% 12%, {blobs[1]}, transparent 70%),
            radial-gradient(42% 40% at 78% 88%, {blobs[2]}, transparent 70%),
            radial-gradient(30% 30% at 18% 86%, {blobs[3]}, transparent 70%);
        filter: blur(70px);
    }}
    [data-testid="stHeader"] {{ background: transparent; }}
    [data-testid="stMain"], [data-testid="stSidebar"] {{ position: relative; z-index: 1; }}
    [data-testid="stSidebar"] {{ background: transparent !important; }}
    [data-testid="stSidebar"] > div:first-child {{ background: {side}; backdrop-filter: blur(26px); -webkit-backdrop-filter: blur(26px); }}
    [data-testid="stSidebar"] {{ border-right: 1px solid {edge}; }}

    [class*="st-key-glass"] {{ {card} border-radius: 28px; padding: 26px 28px; }}
    [class*="st-key-glass"][class*="hero"] {{ padding: 38px 40px 30px; }}
    [class*="st-key-glass_me"] {{ padding: 14px 16px; border-radius: 20px; }}
    [data-testid="stMetric"] {{ {card} border-radius: 22px !important; padding: 16px 20px !important; }}
    [data-testid="stTabs"] [role="tablist"] {{
        {card} border-radius: 999px; padding: 5px; gap: 2px; width: fit-content; max-width: 100%; border-bottom: 1px solid {edge};
    }}
    [data-testid="stTab"] {{ border-radius: 999px; padding: 7px 16px !important; margin: 0 !important; transition: background .15s; }}
    [data-testid="stTab"][aria-selected="true"] {{ background: {pill}; box-shadow: 0 2px 12px {shadow}; }}
    [data-testid="stTab"] .react-aria-SelectionIndicator {{ display: none; }}
    [data-testid="stExpander"] details {{ border-radius: 18px; background: {glass}; border-color: {edge}; }}
    [data-testid="stDataFrame"], [data-testid="stDataEditor"] {{ border-radius: 16px; overflow: hidden; }}
    [data-testid="stFileUploaderDropzone"] {{ border-radius: 18px; }}
    .stButton button, .stDownloadButton button, .stFormSubmitButton button {{ border-radius: 14px; }}
    [class*="st-key-pick_"] {{ border-radius: 16px; padding: 4px 8px; transition: background .15s; }}
    [class*="st-key-pick_"]:hover {{ background: {glass}; }}
    [class*="st-key-pick_"] [data-testid="stElementContainer"]:first-child {{ flex: none; width: auto; }}
    [class*="st-key-pick_"] button, [class*="st-key-pick_"] button > div, [class*="st-key-pick_"] button span {{
        justify-content: flex-start !important; text-align: left !important; width: 100%; }}
    [class*="st-key-pick_"] [data-testid="stMarkdownContainer"] p {{ text-align: left; line-height: 1.45; }}
    {hide}
    </style>"""


def avatar(initials: str, size=44, color="#4f46e5") -> str:
    return (f'<div style="width:{size}px;height:{size}px;border-radius:{size * .3:.0f}px;flex:none;'
            f'background:linear-gradient(135deg,{color},#a855f7);color:#fff;display:grid;place-items:center;'
            f'font-weight:600;font-size:{size * .4:.0f}px">{initials}</div>')
