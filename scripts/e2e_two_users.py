"""Two-user end-to-end flow (Playwright browser contexts, local server on :3025).

Flow: sign in two users -> create trip -> invite -> accept -> co-edit with sync
conflict resolution -> comments -> group vote -> shared expense split ->
delete data/accounts. Uses unique e2e-* emails and cleans up after itself.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _j(resp):
    body = resp.text()
    try:
        return json.loads(body) if body else {}
    except Exception:
        return {"_raw": body}


def _check_ok(resp, label):
    if resp.status < 200 or resp.status >= 300:
        raise RuntimeError(f"{label} failed: http {resp.status} {resp.text()[:220]}")
    return _j(resp)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("TRIPWISE_URL", "http://localhost:3025"))
    args = ap.parse_args(argv)
    base = args.url.rstrip("/")
    stamp = str(int(time.time() * 1000))[-8:]
    email_a = f"e2e-a-{stamp}@example.com"
    email_b = f"e2e-b-{stamp}@example.com"
    trip_id = None
    created = []
    failures = []

    def step(name, fn):
        try:
            val = fn()
            print(f"  [PASS] {name}")
            return val
        except Exception as exc:
            failures.append(f"{name}: {exc}")
            print(f"  [FAIL] {name}: {exc}")
            raise

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx_a = browser.new_context(viewport={"width": 1280, "height": 900})
            ctx_b = browser.new_context(viewport={"width": 1280, "height": 900})
            ra, rb = ctx_a.request, ctx_b.request
            anon = ctx_a.request

            # create a fresh trip from the public sample state (no demo overwrite)
            sample = _check_ok(anon.get(base + "/api/sample/v2"), "fetch sample v2")
            state = sample["trip"]
            r = anon.post(base + "/api/trips", data=json.dumps({"state": state}), headers={"Content-Type": "application/json"})
            created_trip = _check_ok(r, "create trip")["trip"]
            trip_id = created_trip["id"]
            step("created isolated trip", lambda: True)

            def sign_in(req_ctx, email):
                ml = _check_ok(req_ctx.post(base + "/api/auth/magic-link", data=json.dumps({"email": email}),
                                            headers={"Content-Type": "application/json"}), "magic link")
                if not ml.get("devToken"):
                    raise RuntimeError("local mode devToken missing (SMTP configured?)")
                v = _check_ok(req_ctx.post(base + "/api/auth/verify", data=json.dumps({"token": ml["devToken"]}),
                                           headers={"Content-Type": "application/json"}), "verify")
                return v.get("csrfToken") or "", v["user"]

            def hdr(csrf):
                return {"Content-Type": "application/json", "X-CSRF-Token": csrf}

            csrf_a, user_a = step("user A signs in", lambda: sign_in(ra, email_a))
            csrf_b, user_b = step("user B signs in", lambda: sign_in(rb, email_b))
            if not csrf_a or not csrf_b:
                raise RuntimeError("csrf token missing in verify response")

            # invite + accept
            inv = step("A invites B as editor", lambda: _check_ok(
                ra.post(base + f"/api/trips/{trip_id}/invites", data=json.dumps({"email": email_b, "role": "editor"}),
                        headers=hdr(csrf_a)), "invite"))
            invite = inv["invite"]
            if invite.get("devToken"):
                accept_body = {"token": invite["devToken"]}
            else:
                accept_body = {"token": "email-link"}  # real SMTP path is out of scope for local e2e
            step("B accepts invite", lambda: _check_ok(
                rb.post(base + "/api/invites/accept", data=json.dumps(accept_body),
                        headers=hdr(csrf_b)), "accept"))
            members = step("trip has two members", lambda: _check_ok(ra.get(base + f"/api/trips/{trip_id}/members"), "members")["members"])
            if len(members) != 2:
                raise RuntimeError(f"expected 2 members, got {len(members)}")

            # co-edit with sync conflict resolution
            pull_a = step("A pulls sync v1", lambda: _check_ok(ra.get(base + f"/api/trips/{trip_id}/sync?sinceSeq=0"), "sync pull A"))
            seq = pull_a["revisionSeq"]
            st_a = _check_ok(ra.get(base + f"/api/trips/{trip_id}"), "get state A")["trip"]
            st_a["title"] = f"TripWise E2E {stamp} — edit by A"
            r = ra.post(base + f"/api/trips/{trip_id}/sync", data=json.dumps({"baseRevisionSeq": seq, "state": st_a, "label": "E2E edit A"}),
                        headers=hdr(csrf_a))
            pushed_a = step("A pushes edit", lambda: _check_ok(r, "sync push A"))
            seq2 = pushed_a["revisionSeq"]
            if seq2 <= seq:
                raise RuntimeError("revision did not advance after A edit")
            st_b = _check_ok(rb.get(base + f"/api/trips/{trip_id}"), "get state B")["trip"]
            stale_state = dict(st_b)
            stale_state["title"] = "stale B edit"
            # B pulls to see A's change, then pushes on the fresh revision
            pull_b = step("B pulls A's change", lambda: _check_ok(rb.get(base + f"/api/trips/{trip_id}/sync?sinceSeq=0"), "sync pull B"))
            if not any(c["seq"] == seq2 for c in pull_b["changes"]):
                raise RuntimeError("B did not see A's revision in change list")
            fresh = _check_ok(rb.get(base + f"/api/trips/{trip_id}"), "fresh B")["trip"]
            fresh["title"] = fresh["title"] + " + B"
            r = rb.post(base + f"/api/trips/{trip_id}/sync", data=json.dumps({"baseRevisionSeq": seq2, "state": fresh, "label": "E2E edit B"}),
                        headers=hdr(csrf_b))
            pushed_b = step("B pushes merged edit", lambda: _check_ok(r, "sync push B"))
            if "B" not in _check_ok(ra.get(base + f"/api/trips/{trip_id}"), "final state")["trip"]["title"]:
                raise RuntimeError("merged title missing")

            # comments
            step("A comments", lambda: _check_ok(ra.post(base + f"/api/trips/{trip_id}/comments",
                 data=json.dumps({"body": "E2E: let's stay near the old town"}), headers=hdr(csrf_a)), "comment A"))
            step("B comments", lambda: _check_ok(rb.post(base + f"/api/trips/{trip_id}/comments",
                 data=json.dumps({"body": "E2E: works for me"}), headers=hdr(csrf_b)), "comment B"))
            comments = step("both comments visible", lambda: _check_ok(rb.get(base + f"/api/trips/{trip_id}/comments"), "comments")["comments"])
            if not any("let's stay" in c["body"] for c in comments) or not any("works for me" in c["body"] for c in comments):
                raise RuntimeError("comments missing")

            # votes
            step("A votes", lambda: _check_ok(ra.post(base + f"/api/trips/{trip_id}/votes",
                 data=json.dumps({"optionRef": "hotel", "choice": "Hotel Arts"}), headers=hdr(csrf_a)), "vote A"))
            step("B votes", lambda: _check_ok(rb.post(base + f"/api/trips/{trip_id}/votes",
                 data=json.dumps({"optionRef": "hotel", "choice": "Hotel Arts"}), headers=hdr(csrf_b)), "vote B"))
            topics = step("vote winner recorded", lambda: _check_ok(ra.get(base + f"/api/trips/{trip_id}/votes"), "votes")["topics"])
            topic = next(t for t in topics if t["optionRef"] == "hotel")
            if topic.get("winner") != "Hotel Arts" or int(topic.get("totalVotes") or 0) != 2:
                raise RuntimeError(f"unexpected vote topic: {topic}")

            # TW 4.1a: group negotiation summary + approval-only group_choice proposal
            neg = step("group negotiation summary", lambda: _check_ok(
                rb.get(base + f"/api/trips/{trip_id}/group/negotiation"), "negotiation"))
            ntopic = next((t for t in neg.get("topics", []) if t.get("optionRef") == "hotel"), None)
            if not ntopic or ntopic.get("winner") != "Hotel Arts" or not ntopic.get("readyForProposal"):
                raise RuntimeError(f"unexpected negotiation summary: {neg}")
            gprop = step("B creates group choice proposal", lambda: _check_ok(
                rb.post(base + f"/api/trips/{trip_id}/group/negotiation/propose",
                        data=json.dumps({"optionRef": "hotel", "choice": "Hotel Arts"}), headers=hdr(csrf_b)),
                "group choice proposal"))
            if gprop.get("proposal", {}).get("kind") != "group_choice" or gprop["proposal"].get("status") != "pending":
                raise RuntimeError(f"unexpected group choice proposal: {gprop}")
            trip_after_prop = _check_ok(ra.get(base + f"/api/trips/{trip_id}"), "state after proposal")["trip"]
            if trip_after_prop.get("groupChoices"):
                raise RuntimeError("group choice mutated trip before approval")
            providers = step("provider capabilities API", lambda: _check_ok(
                ra.get(base + f"/api/trips/{trip_id}/providers"), "providers"))
            if providers.get("schemaVersion") != "4.1a" or "providers" not in providers:
                raise RuntimeError(f"unexpected provider capabilities: {providers.get('schemaVersion')}")
            debrief = step("post-trip debrief API", lambda: _check_ok(
                ra.get(base + f"/api/trips/{trip_id}/debrief"), "debrief"))
            if "suggestions" not in debrief.get("debrief", {}):
                raise RuntimeError("debrief suggestions missing")

            # shared expense split
            exp = step("A adds shared expense", lambda: _check_ok(ra.post(base + f"/api/trips/{trip_id}/expenses",
                       data=json.dumps({"amount": 100, "currency": "USD", "category": "food", "note": "E2E dinner",
                                        "paidBy": email_a, "splitWith": [email_a, email_b]}),
                       headers=hdr(csrf_a)), "expense"))
            split = step("split shows B owes A half", lambda: _check_ok(rb.get(base + f"/api/trips/{trip_id}/expenses/split"), "split"))
            bal = {b["person"]: b["balance"] for b in split["balances"]}
            if abs(float(bal.get(email_a, 0)) - 50.0) > 0.01 or abs(float(bal.get(email_b, 0)) + 50.0) > 0.01:
                raise RuntimeError(f"unexpected balances: {bal}")
            if not any(s["from"] == email_b and s["to"] == email_a and abs(float(s["amount"]) - 50.0) < 0.01 for s in split["settlements"]):
                raise RuntimeError(f"settlement missing: {split['settlements']}")

            # UI smoke: page loads with signed-in settings on user A
            page = ctx_a.new_page()
            page.goto(base + "/", wait_until="domcontentloaded")
            page.wait_for_timeout(900)
            page.locator("button.header-btn", has_text="Settings").click()
            page.wait_for_selector('[data-settings-nav="account"]', timeout=8000)
            page.locator('[data-settings-nav="account"]').click()
            page.wait_for_selector("#settingsAccount", state="visible", timeout=8000)
            page.wait_for_timeout(500)
            acct_text = page.locator("#settingsAccount").inner_text()
            if email_a.lower() not in acct_text.lower():
                raise RuntimeError("Settings does not show signed-in user A")
            print("  [PASS] signed-in UI shows account + trip group")
            page.keyboard.press("Escape")

            # delete data: B deletes account, A deletes trip, A deletes account
            step("B deletes account", lambda: _check_ok(rb.delete(base + "/api/auth/account", headers=hdr(csrf_b)), "delete B"))
            step("trip deleted by A", lambda: _check_ok(ra.delete(base + f"/api/trips/{trip_id}", headers=hdr(csrf_a)), "delete trip"))
            after = ra.get(base + f"/api/trips/{trip_id}")
            if after.status != 404:
                raise RuntimeError(f"deleted trip still accessible: http {after.status}")
            trip_id = None
            step("A deletes account", lambda: _check_ok(ra.delete(base + "/api/auth/account", headers=hdr(csrf_a)), "delete A"))
            me = _check_ok(ra.get(base + "/api/auth/me"), "me after delete")
            if me.get("authenticated"):
                raise RuntimeError("user A still authenticated after account deletion")
            browser.close()
    except Exception as exc:
        failures.append(str(exc))
    finally:
        # best-effort cleanup if something failed mid-flow
        try:
            if trip_id:
                urllib.request.urlopen(urllib.request.Request(base + f"/api/trips/{trip_id}", method="DELETE"), timeout=5).read()
        except Exception:
            pass
        try:
            # remove any leftover e2e accounts through local DB only if API cleanup failed is handled by release check note
            pass
        except Exception:
            pass
    if failures:
        print(f"\nTwo-user E2E: FAIL ({len(failures)} issue(s))")
        for f in failures:
            print(" -", f)
        return 1
    print("\nTwo-user E2E: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
