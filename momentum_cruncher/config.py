"""Strategy configuration, NSE cap-tier definitions, and thematic mappings."""

from pathlib import Path

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

DEFAULT_DB_PATH = Path("data/cruncher.db")
DEFAULT_EXPORT_DIR = Path("output")

# Priority India NSE growth themes used to tag focus stocks
DEFAULT_THEMATIC_MAP: dict[str, str] = {
    "SOLARINDS": "Defense & Aerospace",
    "BHEL": "Defense & AI Power Infra",
    "TECHM": "AI & Enterprise Tech",
    "COFORGE": "AI & Enterprise Tech",
    "APARINDS": "AI Power & Data Center Infra",
    "NAVINFLUOR": "Semicon & Advanced Materials",
    "CPPLUS": "AI Edge Surveillance & Semicon Tech",
    "LTTS": "Semicon & AI ER&D",
    "PTCIL": "Defense & Aerospace",
    "SANSERA": "Semicon Equip. & Defense Precision",
    "SYRMA": "Semicon & EMS",
    "DIACABS": "AI Power & Data Center Infra",
    "TDPOWERSYS": "AI Power & Data Center Infra",
    "MTARTECH": "Defense, Space & AI Power Infra",
    "SIGMAADV": "Defense & Aerospace",
    "BBOX": "AI Data Center Infrastructure",
    "FINCABLES": "AI/Digital Optical & Power Cables",
    "ZENTEC": "Defense & Anti-Drone Tech",
    "APOLLO": "Defense Electronics & Missiles",
    "ASTRAMICRO": "Defense Radars & EW",
    "QPOWER": "AI Power & Grid Infrastructure",
    "AVALON": "Semicon Equip. & Aerospace EMS",
    "PARAS": "Defense & Space Optics",
    "UNIMECH": "Defense & Aerospace Tooling",
    "DYNAMATECH": "Defense & Aerospace",
    "NEOGEN": "EV/Electronic Battery Chemicals",
    "KMEW": "Marine & Defense Port Infra",
    "AXISCADES": "Defense, Aerospace & Semicon ER&D",
    "SBCL": "Semicon/Electronic Shunts & Bimetals",
    "SPECTRUM": "Electronic & Electrical Mfg",
    "AEROFLEX": "AI Data Center Liquid Cooling & Space",
    "ROSSTECH": "Defense, Space & Semicon Harnesses",
    "MARINE": "AI Data Center & Naval Electricals",
    "TATVA": "Semicon/Specialty Electrolyte Chem",
    "SASKEN": "Semicon, Embedded & AI ER&D",
    "MACPOWER": "Defense & Aerospace CNC Tooling",
    "ETERNAL": "AI-Driven Consumer Tech Platform",
    "NETWEB": "AI Infrastructure (Pure-Play)",
    "HAL": "Defense (Large Cap Bellwether)",
    "HCLTECH": "AI & Semicon Engineering",
    "POWERINDIA": "AI Power / HVDC Grid Infra",
    "BEL": "Defense Electronics",
    "DIXON": "Semicon & EMS Bellwether",
    "CGPOWER": "Semicon (OSAT) & AI Power",
}

FOCUS_THEME_KEYWORDS = ("AI", "Semicon", "Defense", "Data Center", "EMS", "Space")


def classify_nse_cap_tier(mcap_rank: int, mcap_cr: float) -> str:
    """Classify an NSE stock into SEBI / institutional market-cap tiers."""
    if mcap_rank <= 100:
        return "Large Cap (Top 100)"
    if mcap_rank <= 250:
        return "Mid Cap (SEBI 101-250)"
    if mcap_cr >= 10000:
        return "Mid Cap (₹10k–₹37k Cr)"
    if mcap_cr >= 5000:
        return "Mid Cap (₹5k–₹10k Cr)"
    return "Emerging Mid/Small (₹2.5k–₹5k Cr)"
