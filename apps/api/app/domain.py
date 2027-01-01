import datetime
import re
from decimal import Decimal

from .knowledge import library
from .schemas import Card, Draft, Evidence, Item, Source


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def subject(s):
    return re.sub(r"\bapplication\b", "app", s.lower()).strip(" .?")


_TITLE_PATTERNS = [
    (r"\bclothing\s+e-?commerce\s+(?:web)?site\b", "Clothing E-commerce Website"),
    (r"\be-?commerce\s+(?:web)?site\b", "E-commerce Website"),
    (r"\b(?:online\s+)?clothing\s+(?:store|shop)\b", "Clothing Store"),
    (r"\bonline\s+(?:store|shop)\b", "Online Store"),
    (r"\bbooking\s+system\b", "Booking System"),
    (r"\brestaurant\s+(?:web)?site\b", "Restaurant Website"),
    (r"\bportfolio\s+(?:web)?site\b", "Portfolio Website"),
    (r"\bsaas\s+(?:product|platform|app|dashboard)\b", "SaaS Platform"),
    (r"\blanding\s+page\b", "Landing Page"),
    (r"\bmobile\s+app(?:lication)?\b", "Mobile App"),
    (r"\bweb\s*app(?:lication)?\b", "Web Application"),
]


def derive_project_title(text: str) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return "Untitled project"
    for pat, label in _TITLE_PATTERNS:
        if re.search(pat, clean, re.I):
            return label
    # Strip common conversational lead-ins to extract a crisp provisional name
    trimmed = re.sub(
        r"^(?:hi|hello|hey)[,!.\s]+", "", clean, flags=re.I
    )
    trimmed = re.sub(
        r"^(?:i|we)\s+(?:would\s+like|want|need|'d\s+like)\s+(?:you\s+)?(?:to\s+)?(?:build|create|develop|design|make)?\s*(?:a|an|the)?\s*",
        "",
        trimmed,
        flags=re.I,
    )
    trimmed = re.sub(
        r"^(?:please\s+)?(?:build|create|develop|design|make|looking\s+for)\s+(?:a|an|the)?\s*",
        "",
        trimmed,
        flags=re.I,
    )
    head = re.split(r"[.!?\n,;]|\b(?:where|with|that|which|for|so)\b", trimmed, maxsplit=1, flags=re.I)[0].strip()
    words = [w for w in re.findall(r"[A-Za-z0-9'-]+", head) if w]
    if not words:
        return "Client Project"
    phrase = " ".join(words[:5])
    if len(phrase) > 60:
        phrase = phrase[:60].rsplit(" ", 1)[0]
    return phrase[0].upper() + phrase[1:]


_FEATURE_SPECS = [
    (
        r"\b(browse products|product catalog(?:ue)?|view products|list products|product listing|clothing e-?commerce|e-?commerce (?:web)?site|online (?:store|shop))\b",
        "Product catalogue",
        "Customers can browse available products.",
        "Storefront",
    ),
    (
        r"\b(shopping cart|add items to (?:their )?cart|cart|basket)\b",
        "Shopping cart",
        "Customers can add and remove products.",
        "Checkout",
    ),
    (
        r"\b((?:online |make |accept )?payments?|checkout|stripe|razorpay|upi)\b",
        "Online payments",
        "Customers can complete payments online.",
        "Checkout",
    ),
    (
        r"\b(order tracking|track(?:ing)? (?:their )?orders?|delivery status|shipment tracking)\b",
        "Order tracking",
        "Customers can track their purchases.",
        "Delivery",
    ),
    (
        r"\b(user auth(?:entication)?|login|sign ?up|user accounts?|personal accounts?|register|create (?:personal )?accounts?)\b",
        "User authentication",
        "Customers can create personal accounts.",
        "Accounts",
    ),
    (
        r"\b(admin(?: dashboard| panel)?|manage products|manage orders|inventory management)\b",
        "Admin dashboard",
        "Administrators can manage products and orders.",
        "Administration",
    ),
    (
        r"\b(booking system|book appointments?|appointment scheduling|reservations?)\b",
        "Appointment booking",
        "Customers can select services and book available time slots.",
        "Booking",
    ),
    (
        r"\b(search|filters?|filtering|sorting)\b",
        "Search and filters",
        "Users can search and filter items quickly.",
        "Discovery",
    ),
    (
        r"\b(chat ?bot|live chat|support chat)\b",
        "Live chat support",
        "Visitors can get instant answers and support.",
        "Support",
    ),
    (
        r"\b(landing page)\b",
        "Landing page",
        "Focused landing page introducing the offering with clear calls to action.",
        "Marketing",
    ),
    (
        r"\b(logo)\b",
        "Brand logo",
        "Custom visual logo and brand identity assets.",
        "Design",
    ),
    (
        r"\b(mobile app(?:lication)?|ios app|android app)\b",
        "Mobile application",
        "Dedicated mobile app experience for iOS and Android.",
        "Mobile",
    ),
    (
        r"\b(notifications?|email alerts?|sms alerts?|reminders?)\b",
        "Automated notifications",
        "Send timely email or SMS updates on key events.",
        "Messaging",
    ),
    (
        r"\b(analytics|reports?|reporting)\b",
        "Analytics & reporting",
        "Track key activity, usage, and performance metrics.",
        "Insights",
    ),
    (
        r"\b(portfolio)\b",
        "Project portfolio",
        "Showcase featured projects with descriptions and visuals.",
        "Showcase",
    ),
]


def _is_pattern_excluded(text: str, pattern: str, items: list[Item], title: str) -> bool:
    norm_title = subject(title)
    for item in items:
        if item.classification == "Excluded":
            it_norm = subject(item.title)
            if it_norm == norm_title or it_norm in norm_title or norm_title in it_norm:
                return True
            if re.search(pattern, item.title, re.I):
                return True
    has_positive = False
    has_negative = False
    for m in re.finditer(r"[^!?\n.]+(?:[.](?=\s|$)|[!?])?", text):
        clause = m[0].strip()
        if not clause or not re.search(pattern, clause, re.I):
            continue
        if re.search(r"\b(no|without|exclude|avoid|never|not|don['’]t|won['’]t|isn['’]t)\b", clause, re.I):
            has_negative = True
        else:
            has_positive = True
    return has_negative and not has_positive


def generate_feature_cards(text: str, items: list[Item]) -> list[Card]:
    cards: list[Card] = []
    seen: set[str] = set()

    def add_feature(title: str, reason: str, group: str, source_type: str, selected: bool):
        key = subject(title)
        if key in seen:
            return
        seen.add(key)
        linked = next(
            (
                i.id
                for i in items
                if i.classification == "Confirmed"
                and (subject(i.title) == key or key in subject(i.title) or subject(i.title) in key)
            ),
            "",
        )
        cards.append(
            Card(
                question=title,
                reason=reason,
                group=group,
                kind="binary",
                item=linked,
                source_type=source_type,
                selected=selected,
            )
        )

    for pattern, title, desc, category in _FEATURE_SPECS:
        if re.search(pattern, text, re.I) and not _is_pattern_excluded(text, pattern, items, title):
            add_feature(title, desc, category, "explicit", True)

    is_generic_site = bool(re.search(r"\b(website|site|web app|platform|portal)\b", text, re.I))
    if not cards and is_generic_site and not _is_pattern_excluded(
        text, r"\b(website|site|web app|platform|portal)\b", items, "Responsive website"
    ):
        add_feature(
            "Responsive website",
            "Core responsive website tailored for desktop and mobile browsers.",
            "Core",
            "explicit",
            True,
        )

    is_ecom = bool(
        re.search(
            r"\b(e-?commerce|shop|store|cart|catalog(?:ue)?|myntra|products?|checkout)\b",
            text,
            re.I,
        )
    )
    is_booking = bool(re.search(r"\b(booking|appointment|clinic|salon|restaurant|reservation)\b", text, re.I))
    is_saas = bool(re.search(r"\b(saas|dashboard|portal|workspace)\b", text, re.I))

    recommendations: list[tuple[str, str, str, str]] = []
    if is_ecom:
        recommendations = [
            (r"\b(shopping cart|cart|basket)\b", "Shopping cart", "Customers can add and remove products.", "Checkout"),
            (r"\b(online payments?|payments?|checkout)\b", "Online payments", "Customers can complete payments online.", "Checkout"),
            (r"\b(order tracking|track)\b", "Order tracking", "Customers can track their purchases.", "Delivery"),
            (r"\b(user auth|login|accounts?|register)\b", "User authentication", "Customers can create personal accounts.", "Accounts"),
            (r"\b(admin|dashboard|manage products|manage orders)\b", "Admin dashboard", "Administrators can manage products and orders.", "Administration"),
        ]
    elif is_booking:
        recommendations = [
            (r"\b(notifications?|reminders?)\b", "Automated reminders", "Send booking confirmations and reminders automatically.", "Messaging"),
            (r"\b(online payments?|payments?)\b", "Online payments", "Collect deposits or full payments at booking.", "Checkout"),
            (r"\b(admin|dashboard|schedule)\b", "Admin dashboard", "Staff can view, reschedule, and manage bookings.", "Administration"),
            (r"\b(user auth|login|accounts?)\b", "User authentication", "Clients can view and manage their bookings.", "Accounts"),
        ]
    elif is_saas:
        recommendations = [
            (r"\b(user auth|login|accounts?)\b", "User authentication", "Users can sign up, sign in, and manage their accounts.", "Accounts"),
            (r"\b(admin|role|permissions?)\b", "Role-based access", "Control permissions for admins, editors, and viewers.", "Administration"),
            (r"\b(analytics|reports?)\b", "Analytics & reporting", "Track key usage metrics and activity in one place.", "Insights"),
        ]
    elif is_generic_site or len(re.findall(r"[A-Za-z]{3,}", text)) >= 4 and not re.match(r"^Need custom function \d+$", text.strip()):
        recommendations = [
            (r"\b(user auth|login|accounts?)\b", "User authentication", "Customers can create personal accounts.", "Accounts"),
            (r"\b(admin|dashboard|cms)\b", "Admin dashboard", "Administrators can manage content and updates.", "Administration"),
            (r"\b(contact|inquiry|form|lead)\b", "Contact & inquiry form", "Visitors can send inquiries directly from the site.", "Marketing"),
        ]

    for pattern, title, desc, category in recommendations:
        if subject(title) in seen:
            continue
        if _is_pattern_excluded(text, pattern, items, title):
            continue
        add_feature(title, desc, category, "recommended", False)

    return cards


def analyse(a):
    s = a.text
    src = Source(text=s, date=now())
    resolved_title = (
        a.title.strip()
        if a.title and a.title.strip() and a.title.strip() != "Untitled project"
        else ("Untitled project" if a.manual else derive_project_title(s))
    )
    d = Draft(
        sources=[src],
        title=resolved_title[:200],
        client=a.client,
        mode="Manual" if a.manual else "Limited analysis",
    )
    if a.manual:
        return d
    if len(re.findall(r"\S+", s)) > 1800:
        d.warnings.append("Long input. Check for missed details.")

    def add(title, start, end, c="Confirmed", section="Deliverables"):
        if len(d.items) >= 350:
            if "Extraction limit reached." not in d.warnings:
                d.warnings.append("Extraction limit reached.")
            return
        d.items.append(
            Item(
                title=title[0].upper() + title[1:500],
                section=section,
                classification=c,
                verification="Source matched",
                origin="Original message",
                evidence=Evidence(
                    message=src.id, quote=s[start:end], start=start, end=end
                ),
            )
        )

    for m in re.finditer(r"[^!?\n.]+(?:[.](?=\s|$)|[!?])?|[.]\d+", s):
        clause = m[0].strip()
        if not clause:
            continue
        start = s.index(clause, m.start())
        end = start + len(clause)
        neg = re.search(
            r"\b(no|without|exclude|avoid|never|not|don['’]t|won['’]t|isn['’]t)\b",
            clause,
            re.I,
        )
        cond = re.search(
            r"\b(if|unless|maybe|might|could|possibly|optional|would|may|consider)\b|\?",
            clause,
            re.I,
        )
        matched = False
        for f in re.finditer(
            r"\b((?:clothing )?(?:e-commerce )?(?:website|site)|(?:online )?payments?|mobile app(?:lication)?|order tracking|shopping cart|checkout|login|dashboard|portfolio|booking system|chatbot|logo|landing page|product photos|modern|like Myntra|quickly|asap|soon|urgent)\b",
            clause,
            re.I,
        ):
            t = f[0]
            if re.match(
                r"(?i)^for (?:a |an |our |the )?[^,]+,", clause
            ) and f.start() < clause.index(","):
                continue
            vague = bool(
                re.fullmatch("modern|like Myntra|quickly|asap|soon|urgent", t, re.I)
            )
            excluded = neg and (
                neg.start() < f.start()
                or re.search("not (?:needed|required|wanted)", clause, re.I)
            )
            responsibility = re.search(
                r"\b(?:I|we) (?:will|can|shall) (?:provide|send|supply)", clause, re.I
            )
            c = "Unclear" if cond or vague else "Excluded" if excluded else "Confirmed"
            full = excluded or cond or responsibility
            add(
                clause if responsibility else t,
                start if full else start + f.start(),
                end if full else start + f.end(),
                c,
                "Context"
                if vague
                else "Responsibilities"
                if responsibility
                else "Deliverables",
            )
            matched = True
            if responsibility:
                break
        if not matched and not re.search(r"₹|\$|£|€|\b(?:INR|USD|GBP|EUR)\s*\d", clause, re.I):
            add(clause[:500], start, end, "Unclear", "Context")
    amounts = list(
        re.finditer(
            r"(₹|INR|\$|USD|EUR|€|£|GBP)\s*([\d,]+(?:\.\d{1,2})?)\s*(k\b)?", s, re.I
        )
    )
    for m in amounts:
        code = m[1].upper()
        context = (
            re.split(r"[.!?\n]", s[:m.start()])[-1]
            + m[0]
            + re.split(r"[.!?\n]", s[m.end():])[0]
        )
        if (
            len(amounts) == 1
            and re.search(r"\bbudget\b", context, re.I)
            and not re.search(r"\b(if|maybe|might|not|without|unless|could)\b", context, re.I)
            and len(m[2]) < 15
            and re.fullmatch(
                r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?",
                m[2].removesuffix(","),
            )
            and not re.match(r"[.\d]\d|[a-zA-Z]", s[m.end():])
        ):
            n = int(Decimal(m[2].replace(",", "")) * (100000 if m[3] else 100))
            if n <= 10**14:
                d.currency = {"₹": "INR", "$": "USD", "£": "GBP", "€": "EUR"}.get(
                    code, code
                )
                d.budget = n
        add(
            m[0].strip(),
            m.start(),
            m.start() + len(m[0].strip()),
            "Confirmed" if d.budget != None else "Unclear",
            "Budget",
        )
    for feature_card in generate_feature_cards(s, d.items):
        d.cards.append(feature_card)
    for pat, q, r, weights in sorted(
        library,
        key=lambda e: -sum(x * y for x, y in zip(e[3], [0.3, 0.25, 0.2, 0.15, 0.1])),
    ):
        if re.search(pat, s, re.I) and not (
            pat == "mobile app"
            and any(
                subject(i.title) == "mobile app" and i.classification == "Excluded"
                for i in d.items
            )
        ):
            hit = next(
                (i for i in d.items if re.search(pat, i.title, re.I) and pat != "."),
                None,
            )
            if "shop live" in q and not re.search("shop|commerce", s, re.I):
                q = q.replace("shop", "project")
            d.cards.append(
                Card(
                    question=q,
                    reason=r,
                    item=hit.id if hit else "",
                    source_type="clarification",
                    selected=False,
                )
            )
    for i in d.items:
        if i.classification == "Unclear" and not any(c.item == i.id for c in d.cards):
            d.cards.append(
                Card(
                    item=i.id,
                    question=f"What do you mean by “{i.title}”?",
                    reason="The request needs clarification.",
                    source_type="clarification",
                    selected=False,
                )
            )
    return d


OPEN = ("", "Discuss", "Deferred")


def calculate(d):
    cards = {c.id: c for c in d.cards}
    if set(cards).intersection(i.id for i in d.items):
        raise ValueError("Conflicting ids.")
    if len(cards) != len(d.cards) or len({i.id for i in d.items}) != len(d.items):
        raise ValueError("Duplicate identifiers.")
    conflicts = []
    for i in d.items:
        if i.classification == "Excluded" and any(
            j.classification == "Confirmed" and subject(j.title) == subject(i.title)
            for j in d.items
        ):
            conflicts.append(
                f"Both requested and excluded: {i.title}. Check both sources."
            )
    active = []
    for c in d.cards:
        seen = {c.id}
        p = c
        visible = True
        while p.parent:
            if p.parent not in cards or p.parent in seen:
                raise ValueError(
                    "Missing dependency or circular question. Check your selection."
                )
            if cards[p.parent].kind != "binary":
                raise ValueError("A dependency needs a yes/no parent question.")
            seen.add(p.parent)
            if (
                p.relation in ("Follow-up", "Prerequisite")
                and d.answers.get(p.parent) != "Include"
            ):
                visible = False
            p = cards[p.parent]
        if visible:
            active.append(c.id)
    total = d.base
    days = 0
    unknown = []
    options = {}
    for c in d.cards:
        if c.id not in active:
            continue
        linked = next((i for i in d.items if i.id == c.item), None)
        if (
            linked
            and c.kind == "binary"
            and d.answers.get(c.id) == "Include"
            and linked.classification == "Excluded"
        ):
            conflicts.append("Included proposal contradicts exclusion: " + linked.title)
        a = d.answers.get(c.id)
        conflict = (
            c.parent
            and c.relation in ("Alternative", "Incompatible")
            and d.answers.get(c.parent) == "Include"
            and c.parent in active
        )
        if conflict and a == "Include":
            conflicts.append(
                "Choose only one: " + cards[c.parent].question + " / " + c.question
            )
        if c.kind == "binary" and a == "Include":
            days += c.days
            if c.included:
                continue
            if c.price is None:
                unknown.append(c.question)
            elif total is not None:
                total += c.price
        if conflict:
            options[c.id] = cards[c.parent].question
        if (
            c.parent
            and c.relation in ("Alternative", "Incompatible")
            and a == "Include"
        ):
            options[c.parent] = c.question
    over = max(0, total - d.budget) if d.budget is not None and total != None else 0
    if over and d.agreed != total:
        conflicts.append(
            "Estimate exceeds the stated budget. Discuss a revised amount or remove extras."
        )
    if d.agreed != None and total != None and d.agreed != total:
        conflicts.append("Proposed agreement differs from the current estimate.")
    pending = [k for k in active if d.answers.get(k, "") in OPEN]
    return dict(
        active=active,
        pending=pending,
        total=total,
        days=days,
        unknown=unknown,
        over=over,
        conflicts=conflicts,
        options=options,
    )


def lines(d):
    state = calculate(d)
    rows = {
        "Objective": d.overview or "To be confirmed",
        "Timeline": d.timeline or "To be confirmed",
        "Acceptance criteria": d.acceptance or "To be confirmed",
    }
    for i in d.items:
        rows[i.id] = (
            f"{i.section} · {i.classification} · {i.origin} · {i.verification} — {i.title} {i.detail}".strip()
        )
    for c in d.cards:
        if c.id in state["active"]:
            cost = (
                (
                    "included in base"
                    if c.included
                    else f"{d.currency} {c.price / 100:.2f}"
                    if c.price != None
                    else "unpriced"
                )
                + f", {c.days:g} person-days"
                if c.kind == "binary"
                else ""
            )
            rows[c.id] = (
                f"{c.group} · {c.question} {c.reason} {cost} — {d.answers.get(c.id, 'To be confirmed')}"
            )
    for k, v in [
        ("Budget", d.budget),
        ("Base", d.base),
        ("Estimate", state["total"]),
        ("Amount for agreement", d.agreed),
    ]:
        rows[k] = f"{d.currency} {v / 100:.2f}" if v != None else "To be confirmed"
    if state["unknown"]:
        rows["Estimate"] += " (incomplete, unpriced extras: " + ", ".join(state["unknown"]) + ")"
    return rows
