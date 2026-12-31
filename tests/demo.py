"""Create the synthetic review in an isolated local preview only."""

import secrets

import httpx

host = "http://127.0.0.1:3100"
client = httpx.Client(base_url=host + "/api/v1/")


def post(path, **data):
    r = client.post(path, json=data)
    r.raise_for_status()
    return r.json()


post(
    "auth/register",
    email=secrets.token_hex(8) + "@example.org",
    password=secrets.token_urlsafe(),
)
d = post("analyze", manual=True, text="Local demonstration only", title="Clothing shop")
d.update(
    base=1800000,
    budget=2000000,
    cards=[
        dict(
            id="tracking",
            question="Add order tracking?",
            reason="Customers could check where their order is after dispatch.",
            kind="binary",
            price=300000,
            days=3,
        )
    ],
)
p = post("projects", draft=d, rev=0, key=secrets.token_hex(16))
r = post(
    "projects/" + p["id"] + "/reviews",
    rev=0,
    key=secrets.token_hex(16),
    ids=["tracking"],
)
print(host + "/review#" + r["token"])
