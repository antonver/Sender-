import re

SIGNATURE = (
    "{SENDER}, Swiftwater, 07 45 09 72 24\n"
    "Notre site web: https://swiftwaterai.tech\n"
    "Notre LinkedIn: https://www.linkedin.com/company/swiftwaterai"
)
SOURCE_SITE = "Adresse trouvée sur votre site. Pour ne plus recevoir de message de ma part, répondez STOP."
SOURCE_PUBLIC = "Coordonnées trouvées dans des sources publiques. Pour ne plus recevoir de message de ma part, répondez STOP."
WHATSAPP_FOOTER = "Numéro trouvé sur votre site. Répondez STOP pour ne plus recevoir de message."
DASHES = ("—", "–", " - ", "‑")
WORDS = re.compile(r"[\wÀ-ÿ'’]+")


def problems_of(letter, needs_whatsapp):
    problems = []
    note = letter.get("linkedin_note", "")
    subject = letter.get("email_subject", "")
    paragraphs = letter.get("email_paragraphs") or []
    whatsapp = letter.get("whatsapp", "")
    if not note or len(note) > 280 or note.count("?") > 1:
        problems.append("linkedin_note must be 1 to 280 characters with at most one question mark")
    if " : " not in subject or len(subject) > 45 or re.search(r"\bIA\b|\d|\?", subject):
        problems.append('email_subject must be "<company> : <2 to 4 words>", at most 45 characters, no IA, no digit, no question mark')
    if not 3 <= len(paragraphs) <= 4:
        problems.append("email_paragraphs must have 3 or 4 paragraphs")
    word_count = sum(len(WORDS.findall(paragraph)) for paragraph in paragraphs)
    if not 110 <= word_count <= 175:
        problems.append(f"email_paragraphs have {word_count} words, they must have 110 to 175")
    texts = [note, subject, whatsapp] + list(paragraphs)
    if any(dash in text for text in texts for dash in DASHES):
        problems.append("no dash characters (— – or a spaced hyphen)")
    if any("**" in text or re.search(r"(?m)^\s*([-•*]|\d+[.)])\s", text) for text in texts):
        problems.append("no bold and no lists")
    if any(paragraph.strip().lower().startswith("bonjour") for paragraph in paragraphs):
        problems.append('email_paragraphs must not repeat "Bonjour,": the code adds it')
    if needs_whatsapp and not 60 <= len(whatsapp) <= 350:
        problems.append("whatsapp must be 60 to 350 characters")
    return problems


def email_template(paragraphs, address_from_site):
    source = SOURCE_SITE if address_from_site else SOURCE_PUBLIC
    return "Bonjour,\n\n" + "\n\n".join(paragraph.strip() for paragraph in paragraphs) + f"\n\n{SIGNATURE}\n{source}"


def whatsapp_text(message):
    return f"{message.strip()}\n\n{WHATSAPP_FOOTER}"
