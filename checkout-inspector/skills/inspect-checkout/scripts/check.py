"""Offline diagnostics. Only normalized facts and synthetic request examples."""
from datetime import datetime, timedelta, timezone
import json
import re
import sys

ROUTES = {
    "google-pay": "Check browser/device readiness, merchant approval, gateway and sheet selection.",
    "wallet": "Check pass issuer access, class and signed object. Pass saving cannot authorize payments.",
    "link": "Check Stripe onboarding, enabled Link method, currency and session eligibility.",
    "stripe": "Check merchant country, card capability, currency and payment method settings.",
    "visa": "Check acquirer acceptance. For Visa Acceptance verify merchant onboarding and allowed origins.",
    "mastercard": "Check acquirer acceptance. For Mastercard Gateway verify merchant ID and region.",
    "sslcommerz": "Check store approval, IPN delivery and order validation with risk review.",
    "openai": "Identify web, App Store or Google Play billing. Check account entitlement independently.",
}

def need(ok):
    if not ok:
        raise ValueError("invalid sanitized fields")

def money(value, low=0):
    need(type(value) is int and low <= value <= 999999999)
    return value

def currency(value):
    need(value in ("BDT", "USD", "GBP", "EUR"))

def moment(value):
    need(isinstance(value,str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?(Z|[+-]\d\d:\d\d)",value))
    return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(timezone.utc)

def preview(p):
    origin = "https://shop.example"
    detail = {"totalAmount":"12.00","currency":"USD"}
    card = {"type":"CARD","parameters":{"allowedCardNetworks":["VISA","MASTERCARD"],
             "allowedAuthMethods":["PAN_ONLY","CRYPTOGRAM_3DS"]}}
    stripe = {"mode":"payment","payment_method_types":["card","link"],
              "line_items":[{"price_data":{"currency":"usd","unit_amount":1200,
              "product_data":{"name":"Notebook"}},"quantity":1}],"success_url":origin+"/result"}
    return {
        "stripe":stripe,"link":stripe,
        "google-pay":{"apiVersion":2,"apiVersionMinor":0,"allowedPaymentMethods":[card]},
        "wallet":{"classId":"1234567890.pickup","id":"1234567890.sample","state":"ACTIVE",
            "cardTitle":{"defaultValue":{"language":"en-US","value":"Store"}},
            "header":{"defaultValue":{"language":"en-US","value":"Pickup information"}}},
        "visa":{"targetOrigins":[origin],"country":"US","locale":"en_US",
            "data":{"orderInformation":{"amountDetails":detail}}},
        "mastercard":{"apiOperation":"INITIATE_CHECKOUT","interaction":{"operation":"PURCHASE",
            "merchant":{"name":"Example store"},"returnUrl":origin+"/result"},
            "order":{"id":"example-1","amount":"12.00","currency":"USD","description":"Notebook"}},
        "sslcommerz":{"tran_id":"example-1","total_amount":"120.00","currency":"BDT",
            "shipping_method":"NO","product_name":"Notebook","product_category":"stationery",
            "product_profile":"general","success_url":origin+"/success","fail_url":origin+"/fail",
            "cancel_url":origin+"/cancel","ipn_url":origin+"/ipn"},
        "openai":None
    }[p]

def check(x):
    need(type(x) is dict)
    op=x["op"]
    if op in ("route","preview"):
        need(set(x)<=({"op","provider","country","merchant"} if op=="route" else {"op","provider"}))
        p=x["provider"]
        result=dict(provider=p,next_check=ROUTES[p],account_access=False)
        if op=="preview":
            return dict(result,synthetic=True,fragment=preview(p))
        if "country" in x:
            need(re.fullmatch("[A-Z]{2}",x["country"]))
        if "merchant" in x:
            need(type(x["merchant"]) is bool)
        issues=[]
        if p in ("link","stripe") and x.get("country")=="BD":
            issues.append("BD_NOT_LISTED_FOR_STRIPE_MERCHANT_AT_BASELINE")
        if p!="openai" and x.get("merchant") is not True:
            issues.append("PROVIDER_ONBOARDING_UNCONFIRMED")
        return dict(result,issues=issues,availability="UNVERIFIED")
    if op=="compare":
        flags=dict(match=True,verified=True,risk=False,duplicate=False)
        need(set(x)<={"op","expected","actual","currency","received","state",*flags})
        issues=[]
        for field,want in flags.items():
            if field not in x:
                issues.append(field+"_unknown")
            else:
                need(type(x[field]) is bool)
                if x[field]!=want:
                    issues.append(field+"_unexpected")
        for f in ("currency","received"):
            currency(x[f])
        if money(x["expected"],1)!=money(x["actual"]):
            issues.append("amount_mismatch")
        if x["currency"]!=x["received"]:
            issues.append("currency_mismatch")
        state=x.get("state","unknown")
        need(state in ("paid","pending","declined","cancelled","refunded","disputed","authorized","unknown"))
        if state!="paid":
            issues.append(state)
        return dict(assessment="HOLD" if issues else "CONSISTENT_AS_REPORTED",issues=issues)
    need(op=="trial" and set(x)<={"op","today","renewal","currency","ends","cutoff","first_charge","as_of","eligible","auto"})
    result={"activation":"UNVERIFIED","reminder_created":False}
    for key in ("eligible","auto"):
        if key in x:
            need(type(x[key]) is bool)
    issues=[k+"_unknown" for k in ("today","currency","ends","eligible","auto") if k not in x]
    if "currency" in x:
        currency(x["currency"])
    if "today" in x and money(x["today"])>0:
        issues.append("nonzero_due_today")
    if x.get("eligible") is False:
        issues.append("ineligible")
    if "renewal" in x:
        money(x["renewal"])
    if x.get("auto") is not False:
        issues.append("possible_recurring_commitment")
        for key in ("renewal","cutoff"):
            if key not in x:
                issues.append(key+"_unknown")
    now=moment(x["as_of"]) if "as_of" in x else datetime.now(timezone.utc)
    times={k:moment(x[k]) for k in ("ends","cutoff","first_charge") if k in x}
    if "ends" in times and times["ends"]<=now:
        issues.append("trial_ended")
    if "cutoff" in times and times["cutoff"]<=now:
        issues.append("cutoff_reached")
    if times:
        warn=min(times.values())-timedelta(hours=48)
        result["suggested_review_utc"]=warn.isoformat()
        result["review_now"]=warn<=now
    return dict(result,issues=issues,terms={k:x[k] for k in ("today","currency","renewal","eligible","auto") if k in x})

def unique(pairs):
    d=dict(pairs)
    need(len(d)==len(pairs))
    return d

if __name__=="__main__":
    try:
        raw=sys.stdin.buffer.read(4097)
        need(len(raw)<=4096)
        print(json.dumps(check(json.loads(raw,object_pairs_hook=unique))))
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError):
        print('{"error":"Invalid or unsupported fields. Use only the documented normalized facts."}')
        sys.exit(2)
