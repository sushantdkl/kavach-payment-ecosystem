"""Accounts for looking at the website, made through the real API.

    python scripts/sandbox.py

Creates a customer, the owner of an approved shop and an administrator in the local cluster. Their
random passwords are written to data/sandbox-accounts.json, which git ignores. Safe to run again.
"""

import json
import secrets

from campaign import staff
from cluster import ROOT, kubectl

FILE = ROOT / "data" / "sandbox-accounts.json"
PEOPLE = {
    "customer": ("asha@sandbox.example", "Asha Sharma"),
    "merchant": ("bikram@sandbox.example", "Bikram Thapa"),
    "administrator": ("office@sandbox.example", "Kavach Office"),
}

# Runs inside the cluster, where the services have addresses. Reads the accounts from its input.
INSIDE = r'''
import json, sys, urllib.error, urllib.request, uuid

AUTH, PAY = "http://backend-auth:8000", "http://backend-payments:8000"
people, shop = json.load(sys.stdin), sys.argv[1] == "shop"

def ask(method, url, body=None, token=None):
    headers = {"Content-Type": "application/json", "Idempotency-Key": uuid.uuid4().hex}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data, headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as reply:
            return reply.status, json.loads(reply.read() or b"null")
    except urllib.error.HTTPError as refused:
        return refused.code, json.loads(refused.read() or b"null")

def sign_in(p):
    status, reply = ask("POST", AUTH + "/v1/auth/login", {"email": p["email"], "password": p["password"]})
    if status != 200:
        sys.exit(f"{p['email']} could not sign in: {reply}")
    return reply["access_token"]

if not shop:
    for p in people.values():
        status, reply = ask("POST", AUTH + "/v1/auth/register", p)
        if status not in (201, 409):
            sys.exit(f"{p['email']}: {status} {reply}")
        sign_in(p)

else:
    status, reply = ask("POST", PAY + "/v1/merchant", {"name": "Himal Books", "category": "Books"},
                        sign_in(people["merchant"]))
    if status not in (201, 409):
        sys.exit(f"shop: {status} {reply}")
    token = sign_in(people["administrator"])
    _, waiting = ask("GET", PAY + "/v1/admin/merchants?status=pending", token=token)
    for found in waiting["items"]:
        if found["name"] == "Himal Books":
            status, reply = ask("PUT", f"{PAY}/v1/admin/merchants/{found['id']}/status",
                                {"status": "approved"}, token)
            print("shop approved" if status < 300 else reply)
'''


def inside(people: dict, part: str) -> None:
    kubectl("exec", "-i", "deploy/backend-webhooks", "--", "python", "-c", INSIDE, part, stdin=json.dumps(people))


if __name__ == "__main__":
    if not FILE.exists():
        FILE.parent.mkdir(exist_ok=True)
        made = {
            role: {"email": email, "full_name": name, "password": secrets.token_urlsafe(15)}
            for role, (email, name) in PEOPLE.items()
        }
        FILE.write_text(json.dumps(made, indent=2), encoding="utf-8")
    people = json.loads(FILE.read_text(encoding="utf-8"))
    # MPIN enrolment is done by the owner in Security. Never put PINs in this file.
    for person in people.values():
        person.pop("pin", None)
    inside(people, "people")
    staff(people["administrator"]["email"])
    inside(people, "shop")
    print(f"Sign in at http://localhost:8080 with the accounts in {FILE.relative_to(ROOT)}")
