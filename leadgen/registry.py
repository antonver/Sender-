import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

SEARCH_URL = "https://recherche-entreprises.api.gouv.fr/search"
SEGMENTS = {
    "Wholesale: food and drinks": [
        "46.31Z", "46.32A", "46.32B", "46.32C", "46.33Z", "46.34Z", "46.36Z", "46.37Z", "46.38A", "46.38B", "46.39A", "46.39B",
    ],
    "Wholesale: building, plumbing, electrical": ["46.73A", "46.73B", "46.74A", "46.74B", "46.69A", "46.69B"],
    "Law firms": ["69.10Z"],
    "Insurance brokers": ["66.22Z"],
    "Perfumery and cosmetics": ["20.42Z", "46.45Z"],
    "Chemicals": ["20.12Z", "20.13B", "20.14Z", "20.30Z", "20.41Z", "20.52Z", "20.53Z", "20.59Z", "46.75Z"],
}
HEADCOUNT_3_TO_49 = ["02", "03", "11", "12"]
NON_EXECUTIVE_ROLES = re.compile(
    r"commissaire aux comptes|auditeur|liquidateur|mandataire|conseil de surveillance|administrateur|membre", re.IGNORECASE
)
PAGE_SIZE = 25
ROLE_PRIORITY = ["président", "gérant", "directeur général", "directeur", "associé", "notaire", "avocat"]


def get_json(url, attempts=4):
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "swiftwater-leadgen"}), timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != 429 and error.code < 500:
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"registry did not answer: {url}")


def search_page(naf_codes, page, headcounts=HEADCOUNT_3_TO_49):
    parameters = {
        "activite_principale": ",".join(naf_codes),
        "tranche_effectif_salarie": ",".join(headcounts),
        "etat_administratif": "A",
        "per_page": PAGE_SIZE,
        "page": page,
    }
    answer = get_json(f"{SEARCH_URL}?{urllib.parse.urlencode(parameters)}")
    time.sleep(0.2)
    return answer.get("results", []), answer.get("total_pages", 0)


def search_by_siren(siren):
    results = get_json(f"{SEARCH_URL}?{urllib.parse.urlencode({'q': siren, 'per_page': 1})}").get("results", [])
    time.sleep(0.2)
    return results[0] if results else {}


def people_of(entry, follow_holdings=True):
    people = []
    for director in entry.get("dirigeants", []):
        role = director.get("qualite") or ""
        if NON_EXECUTIVE_ROLES.search(role):
            continue
        if director.get("type_dirigeant") == "personne physique" and director.get("nom") and director.get("prenoms"):
            people.append({"first_names": director["prenoms"], "last_name": director["nom"], "role": role})
        elif director.get("type_dirigeant") == "personne morale" and director.get("siren") and follow_holdings:
            holding = search_by_siren(director["siren"])
            for owner in people_of(holding, follow_holdings=False):
                people.append(dict(owner, role=f"{owner['role']} via {director.get('denomination') or 'holding'}"))
    people.sort(key=lambda person: next((rank for rank, word in enumerate(ROLE_PRIORITY) if word in person["role"].lower()), len(ROLE_PRIORITY)))
    return people[:3]


def latest_finances(entry):
    finances = entry.get("finances") or {}
    if not finances:
        return {}
    year = max(finances)
    return {"year": year, "revenue": finances[year].get("ca"), "net_result": finances[year].get("resultat_net")}


def company_from_entry(entry, segment):
    seat = entry.get("siege") or {}
    return {
        "siren": entry["siren"],
        "name": entry.get("nom_raison_sociale") or entry.get("nom_complet") or "",
        "full_name": entry.get("nom_complet") or "",
        "brands": seat.get("liste_enseignes") or [],
        "segment": segment,
        "naf": entry.get("activite_principale"),
        "headcount": entry.get("tranche_effectif_salarie"),
        "created": entry.get("date_creation"),
        "address": seat.get("adresse") or "",
        "postal_code": seat.get("code_postal") or "",
        "city": seat.get("libelle_commune") or "",
        "department": seat.get("departement") or "",
        "people": people_of(entry),
        "finances": latest_finances(entry),
    }
