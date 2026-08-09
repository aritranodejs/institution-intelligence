"""West Bengal–focused locality catalog for vacancy location filtering."""

from __future__ import annotations

REGION_LOCALITIES: dict[str, list[str]] = {
    "Kolkata Metro": [
        "Kolkata",
        "Salt Lake",
        "New Town",
        "Rajarhat",
        "Dum Dum",
        "Behala",
        "Tollygunge",
        "Jadavpur",
        "Garia",
        "Howrah",
        "Shibpur",
        "Bally",
    ],
    "South 24 Parganas": [
        "Maheshtala",
        "Budge Budge",
        "Bawali",
        "Bakrahat",
        "Bakhra",
        "Baruipur",
        "Diamond Harbour",
        "Canning",
        "Sonarpur",
        "Rajpur Sonarpur",
        "Joynagar",
        "Kakdwip",
        "Falta",
        "Bishnupur",
        "Amtala",
        "Joka",
        "Thakurpukur",
        "Batanagar",
        "Birlapur",
        "Pujali",
        "Nodakhali",
    ],
    "North 24 Parganas": [
        "Barrackpore",
        "Barasat",
        "Madhyamgram",
        "Naihati",
        "Habra",
        "Basirhat",
        "Panihati",
        "Khardaha",
    ],
    "Howrah": [
        "Howrah",
        "Shibpur",
        "Bally",
        "Uluberia",
        "Sankrail",
        "Domjur",
        "Panchla",
    ],
}

PLACE_ALIASES: dict[str, list[str]] = {
    "budge budge": ["budge budge", "budge-budge", "budgebudge"],
    "bawali": ["bawali"],
    "maheshtala": ["maheshtala", "mahestala"],
    "bakrahat": ["bakrahat", "bakhra", "bakhra hat", "bakra hat"],
    "bakhra": ["bakhra", "bakrahat"],
    "kolkata": ["kolkata", "calcutta"],
    "howrah": ["howrah"],
    "salt lake": ["salt lake", "bidhannagar", "saltlake"],
    "new town": ["new town", "newtown"],
    "diamond harbour": ["diamond harbour", "diamond harbor"],
    "sonarpur": ["sonarpur", "rajpur sonarpur"],
    "rajpur sonarpur": ["rajpur sonarpur", "sonarpur"],
}


def normalize_key(value: str) -> str:
    text = (value or "").strip().lower()
    text = text.replace("-", " ").replace("_", " ")
    return " ".join(text.split())


def expand_location_selections(locations: list[str] | None) -> set[str]:
    terms: set[str] = set()
    for loc in locations or []:
        raw = (loc or "").strip()
        if not raw:
            continue
        key = normalize_key(raw)
        terms.add(key)
        for alias in PLACE_ALIASES.get(key, []):
            terms.add(normalize_key(alias))

        for region_name, members in REGION_LOCALITIES.items():
            if normalize_key(region_name) == key:
                for place in members:
                    pk = normalize_key(place)
                    terms.add(pk)
                    for alias in PLACE_ALIASES.get(pk, []):
                        terms.add(normalize_key(alias))
    return terms


def location_matches(vacancy_location: str, terms: set[str]) -> bool:
    if not terms:
        return True
    loc = normalize_key(vacancy_location or "")
    if not loc:
        return False
    for term in terms:
        if term in loc or loc in term:
            return True
    return False
