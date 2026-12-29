# Checkout Inspector · 1.0.0

An independent developer project maintained on GitHub by **asmfarhad**. It diagnoses checkout configuration, reconciles sanitized evidence and checks renewal terms. The merchant sandbox is a separate integration toolkit. The plugin never makes a purchase, starts a trial, or reads saved cards. No affiliation with payment providers.

[Research and evidence](docs/Research.md) · [Source inventory](docs/sources.json) · [Merchant setup](docs/Setup.md) · [Support](docs/Support.md) · [Data handling](docs/Privacy.md) · [Usage](docs/Usage.md)

## Try the offline check

Use Python 3.11 or later. The plugin needs no packages or keys.

```sh
printf '%s\n' '{"op":"trial","today":0,"currency":"BDT","renewal":250000,"auto":true,"ends":"2027-02-01T10:00+06:00","cutoff":"2027-01-31T10:00+06:00","as_of":"2027-01-12T12:00Z"}' | python3 checkout-inspector/skills/inspect-checkout/scripts/check.py
```

Expected review time is January 29, 2027 at 10:00 in Dhaka. Account eligibility remains unknown. This example creates no alarm and no subscription.

In a host with the plugin selected, ask “ফ্রি ট্রায়ালে আজ ০ টাকা, পরে মাসে ৫০০ টাকা। বাতিলের সময় দেওয়া নেই। কী কী যাচাই করব?” The answer should identify missing eligibility and dates. Enter no personal details.

## Test and package

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -B -m unittest discover -s tests -v
node tests/google.cjs
python3 build.py
```

The last command builds the six-file portable plugin from an explicit allowlist. Only the plugin directory belongs in a plugin upload. The full source tree also includes sandbox merchant code.

## Coverage

| Component | Works offline | Needs a provider |
|---|---|---|
| Plugin | Readiness, request fragments, evidence and trial checks | No remote account integration |
| Stripe and Link | Checkout contract tests | Test account, method availability, hosted page |
| SSLCOMMERZ | Session, query and risk checks with fixtures | Sandbox store, synthetic customer and callbacks |
| Mastercard Gateway | Session and order adapter tests | Test merchant, region and SDK handoff |
| Visa Acceptance | SDK calls against a test double | Actual V1 SDK, merchant test credentials and frontend |
| Google Pay | TEST readiness logic | Eligible browser, hosted checkout and merchant |
| Wallet | Real signing and signature verification with an ephemeral key | Issuer, class, authorized signer, user save |
| ChatGPT billing | Purchase-channel guidance | Official product account and checkout |

No live payment, verified trial redemption, account-specific method availability, production certification or directory approval is implied.
