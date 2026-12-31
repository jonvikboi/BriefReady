# Question library v1. Factors: impact, risk, reach, cost, uncertainty.
library = [
    (
        "myntra",
        "Which features of Myntra do you need for launch?",
        "The reference could imply very different features.",
        (1, 1, 1, 1, 1),
    ),
    (
        "quickly|asap|urgent|soon",
        "What date do you need the shop live, and is that fixed?",
        "A fixed launch date affects what fits.",
        (1, 1, 1, 0.9, 1),
    ),
    (
        ".",
        "What must work for you to approve the first version?",
        "This defines how you will check the work.",
        (1, 0.9, 1, 0.9, 1),
    ),
    (
        "budget|₹",
        "Is your stated budget a hard ceiling?",
        "This limits the available options.",
        (1, 0.9, 0.9, 0.9, 1),
    ),
    (
        "modern",
        "Which examples capture the look you want?",
        "Design references reduce rework.",
        (0.6, 0.5, 0.3, 0.4, 1),
    ),
    (
        "photos",
        "When will you supply the product photos?",
        "Content affects launch.",
        (0.7, 0.7, 0.5, 0.4, 1),
    ),
    (
        "website|site|shop",
        "How many pages do you need?",
        "Page count affects the work.",
        (0.7, 0.6, 0.5, 0.7, 1),
    ),
    (
        "website|site|shop",
        "Who will supply the remaining content?",
        "Missing content can delay launch.",
        (0.7, 0.6, 0.6, 0.5, 1),
    ),
    (
        "website|site|shop",
        "Who will arrange hosting?",
        "Hosting needs an owner.",
        (0.5, 0.5, 0.4, 0.4, 1),
    ),
    (
        "restaurant",
        "Who will supply the menu prices?",
        "Prices need an authoritative source.",
        (0.8, 0.6, 0.4, 0.4, 1),
    ),
    (
        "portfolio",
        "Which projects should appear?",
        "This sets the content scope.",
        (0.8, 0.6, 0.4, 0.4, 1),
    ),
    (
        "mobile app",
        "Which devices must be supported?",
        "Platform coverage affects testing.",
        (0.8, 0.7, 0.7, 0.8, 1),
    ),
    (
        "school|learning|education",
        "Who can view student records?",
        "Access needs boundaries.",
        (0.9, 1, 0.8, 0.6, 1),
    ),
    (
        "saas",
        "Which user roles are required?",
        "Roles determine access.",
        (0.8, 0.7, 0.7, 0.8, 1),
    ),
    (
        r"\bai\b",
        "What data may the model use?",
        "Data access affects privacy.",
        (1, 1, 0.8, 0.8, 1),
    ),
    (
        "e-commerce|shop",
        "How many products will be ready at launch?",
        "Catalogue size affects setup.",
        (0.6, 0.5, 0.4, 0.5, 1),
    ),
]
