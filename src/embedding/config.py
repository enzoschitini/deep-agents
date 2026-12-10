"""Ajustes da quebra em chunks do fluxo de embedding (tamanhos em caracteres)."""

CHUNK_SIZE = 2000
CHUNK_OVERLAP = 200
HEADING_SEPARATOR = " > "

NAMESPACE = "knowledge_base_temp"
COLLECTION = "knowledge_bases"
DEFAULT_BASES = (
    {
        "id": "kb_default_oboticario",
        "name": "O Boticário",
        "description": "Product catalogs with perfumes, makeup, skin, hair and body care, gift kits and prices.",
        "coverage": "8 catalogs, 2025 and 2026 cycles",
        "about": (
            "This base gathers the digital sales catalogs of O Boticário, the Brazilian beauty brand, "
            "plus one catalog of its perfumery label O.U.i. A cycle is a sales period: each one brings its own "
            "launches, offers and prices.",
            "Use it to look up products, compare options, find prices and product codes, or gather material for "
            "a sales message or a post. The catalogs are in Portuguese, but you can ask in any language.",
        ),
        "topics": (
            {"title": "Perfumery", "text": "Fragrances for women and men, olfactory families and notes, sizes."},
            {"title": "Makeup", "text": "Lipsticks, foundations and other items, with shades, finishes and codes."},
            {"title": "Skin and sun care", "text": "Facial care and sun protection."},
            {"title": "Hair and body", "text": "Shampoos, masks, oils, lotions and body sprays."},
            {"title": "Gifts and kits", "text": "Gift sets, what comes in each one and limited editions."},
            {"title": "Prices and offers", "text": "List prices, discounts and progressive offers per catalog."},
        ),
        "questions": (
            {"title": "Perfumes", "items": ("Quais perfumes masculinos amadeirados aparecem nos catálogos?",
                                            "Quais são as opções da linha Lily e o que muda entre elas?")},
            {"title": "Care and makeup", "items": ("Que protetores solares existem e para que tipo de pele?",
                                                   "Quais cores de batom estão disponíveis no ciclo 02-2026?")},
            {"title": "Gifts", "items": ("Sugira três kits de presente com preço e o que vem em cada um.",
                                         "Que presentes há para quem gosta de cuidados com o corpo?")},
            {"title": "Sales", "items": ("Monte uma mensagem de WhatsApp oferecendo uma rotina capilar com preços.",
                                         "Quais lançamentos o ciclo 03-2026 destaca?")},
        ),
        "tips": (
            "Name the cycle (for example, 03-2026) when you need a price: it changes between cycles and regions.",
            "Name the product line or the product code to get a more precise answer.",
            "Answers come from the passages most similar to your question, not from a full reading of the catalogs.",
            "Check prices in the official catalog before quoting them to a customer.",
        ),
        "documents": (
            "O Boticário · Cycle 05-2025", "O Boticário · Cycle 07-2025", "O Boticário · Cycle 14-2025",
            "O Boticário · Cycle 16-2025", "O Boticário · Cycle 01-2026", "O Boticário · Cycle 02-2026",
            "O Boticário · Cycle 03-2026", "O.U.i · Cycle 01-2026",
        ),
        "namespace": "knowledge_base_content_agent_oboticario",
    },
)
ACCEPTED_EXTENSIONS = ("txt", "pdf", "docx", "csv")
MAX_FILE_BYTES = 50 * 1024 * 1024
FILE_ID_LENGTH = 16
BASE_ID_LENGTH = 12
NAME_MAX_LENGTH = 80
DESCRIPTION_MAX_LENGTH = 300
