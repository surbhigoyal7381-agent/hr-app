"""Real HTTP checks of the slice-175 doors against the a175 dev server (127.0.0.1:8175, Host test_site).
Reads the seed JSON from argv[1]. Prints one line per call: who, call, HTTP status, first words of the answer."""
import json, sys, urllib.request, urllib.error, urllib.parse
S = json.load(open(sys.argv[1])); BASE = "http://127.0.0.1:8175"
TOK = {k: v["token"] for k, v in S["users"].items()}
def call(who, method, path, data=None, form=True):
    h = {"Host": "test_site", "Accept": "application/json"}
    if who: h["Authorization"] = "token " + TOK[who]
    body = None
    if data is not None:
        if form: body = urllib.parse.urlencode(data).encode(); h["Content-Type"] = "application/x-www-form-urlencoded"
        else: body = json.dumps(data).encode(); h["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=body, headers=h, method=method)
    try:
        r = urllib.request.urlopen(req, timeout=60); code, txt = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        code, txt = e.code, e.read().decode()
    return code, txt
def msg(txt):
    try:
        j = json.loads(txt)
    except Exception:
        return txt[:100].replace("\n", " ")
    m = j.get("_server_messages")
    if m:
        try: m = " | ".join(json.loads(x).get("message", "") for x in json.loads(m))
        except Exception: pass
        import re; return re.sub("<[^>]+>", "", str(m))[:130]
    if j.get("exc_type"): return j["exc_type"] + (" (traceback present!)" if "Traceback" in txt else "")
    return json.dumps(j.get("message", j))[:130]
rows = []
def go(label, who, method, path, data=None, form=True, expect=None):
    code, txt = call(who, method, path, data, form)
    ok = "" if expect is None else ("OK " if (code in expect) else "UNEXPECTED ")
    line = "%s%-9s %-44s -> %s  %s" % (ok, who or "anon", label, code, msg(txt)); rows.append(line); print(line, flush=True)
    return code, txt
def adv(name, fields="alvoraa_paid_on,alvoraa_paid_by,alvoraa_docs_received,alvoraa_deduction"):
    c, t = call("hr", "GET", "/api/resource/Employee%20Advance/" + urllib.parse.quote(name)); d = json.loads(t).get("data", {})
    return {k: d.get(k) for k in fields.split(",")}
REFUSED = (401, 403, 404, 417, 400, 500)
T = S["waiting_pay_loan"]; ADV = S["waiting_pay_adv"]; DOCS = S["waiting_docs_loan"]
print("== record_advance_payment on a loan waiting for payment (" + T + ")")
today = json.loads(call("hr", "GET", "/api/method/frappe.client.get_value?doctype=Employee%20Advance&fieldname=posting_date&filters=" + urllib.parse.quote(json.dumps({"name": T})))[1])["message"]["posting_date"]
go("no login", None, "POST", "/api/method/alvoraa_portal.hr_api.record_advance_payment", {"name": T, "paid_on": today, "paid_by": "Cash"}, expect=(401, 403))
for who in ("qxaarav", "e2", "la", "hu", "sm", "hrb"):
    go("record payment", who, "POST", "/api/method/alvoraa_portal.hr_api.record_advance_payment", {"name": T, "paid_on": today, "paid_by": "Cash"}, expect=REFUSED)
print("   state after the refusals:", adv(T))
go("GET instead of POST (HR)", "hr", "GET", "/api/method/alvoraa_portal.hr_api.record_advance_payment?name=%s&paid_on=%s&paid_by=Cash" % (urllib.parse.quote(T), today), expect=(403, 405))
go("a name that does not exist (HR)", "hr", "POST", "/api/method/alvoraa_portal.hr_api.record_advance_payment", {"name": "HR-EAD-9999-99999", "paid_on": today, "paid_by": "Cash"}, expect=REFUSED)
go("future date (HR)", "hr", "POST", "/api/method/alvoraa_portal.hr_api.record_advance_payment", {"name": T, "paid_on": "2099-01-01", "paid_by": "Cash"}, expect=REFUSED)
go("paid_by = Cheque (HR)", "hr", "POST", "/api/method/alvoraa_portal.hr_api.record_advance_payment", {"name": T, "paid_on": today, "paid_by": "Cheque"}, expect=REFUSED)
go("zero date (HR)", "hr", "POST", "/api/method/alvoraa_portal.hr_api.record_advance_payment", {"name": T, "paid_on": "0000-00-00", "paid_by": "Cash"}, expect=REFUSED)
print("   state after bad input:", adv(T))
print("== set_advance_documents (the tick) on a loan whose documents are not in (" + DOCS + ")")
for who in ("e2", "la", "hu", "sm", "hrb", "qxaarav"):
    go("tick", who, "POST", "/api/method/alvoraa_portal.hr_api.set_advance_documents", {"name": DOCS, "received": 1}, expect=REFUSED)
print("   state after the refusals:", adv(DOCS))
print("== accept_my_advance")
N = S["needs_answer_loan"]
for who in ("e2", "hr", "sm"):
    go("accept Ramesh's loan", who, "POST", "/api/method/alvoraa_portal.hr_api.accept_my_advance", {"name": N}, expect=REFUSED)
print("== direct writes of Paid on / Paid by (" + T + ")")
for who in ("hr", "sm"):
    go("frappe.client.set_value paid_on", who, "POST", "/api/method/frappe.client.set_value", {"doctype": "Employee Advance", "name": T, "fieldname": "alvoraa_paid_on", "value": today}, expect=REFUSED)
    go("frappe.client.set_value paid_by", who, "POST", "/api/method/frappe.client.set_value", {"doctype": "Employee Advance", "name": T, "fieldname": "alvoraa_paid_by", "value": "Cash"}, expect=REFUSED)
    go("REST PUT paid_on+paid_by", who, "PUT", "/api/resource/Employee%20Advance/" + urllib.parse.quote(T), {"alvoraa_paid_on": today, "alvoraa_paid_by": "Cash"}, form=False, expect=REFUSED)
go("REST insert carrying paid_on (borrower)", "e2", "POST", "/api/resource/Employee%20Advance", {"employee": S["emps"]["e2"], "company": S["company_a"], "advance_amount": 100, "purpose": "x", "alvoraa_paid_on": today}, form=False, expect=REFUSED)
print("   state after the direct writes:", adv(T))
print("== Company payout mode (" + S["company_a"] + ")")
for who in ("hr", "hu", "la"):
    go("PUT alvoraa_payout_mode", who, "PUT", "/api/resource/Company/" + urllib.parse.quote(S["company_a"]), {"alvoraa_payout_mode": "Make a draft payment for accounts"}, form=False, expect=REFUSED)
go("PUT alvoraa_payout_mode", "sm", "PUT", "/api/resource/Company/" + urllib.parse.quote(S["company_a"]), {"alvoraa_payout_mode": "Make a draft payment for accounts"}, form=False)
go("PUT same value (default) ", "hr", "PUT", "/api/resource/Company/" + urllib.parse.quote(S["company_a"]), {"alvoraa_payout_mode": "HR records the paid date"}, form=False)
print("== the happy path, HR of the company, on the advance waiting for payment (" + ADV + ")")
go("record payment (HR, Cash, today)", "hr", "POST", "/api/method/alvoraa_portal.hr_api.record_advance_payment", {"name": ADV, "paid_on": today, "paid_by": "Cash"}, expect=(200,))
print("   state:", adv(ADV))
go("change to Bank transfer (HR)", "hr", "POST", "/api/method/alvoraa_portal.hr_api.record_advance_payment", {"name": ADV, "paid_on": today, "paid_by": "Bank transfer"}, expect=(200,))
print("   state:", adv(ADV))
bad = [r for r in rows if r.startswith("UNEXPECTED")]
print("\nUNEXPECTED lines:", len(bad)); [print(" ", b) for b in bad]
