# Merchant setup and test plan

Use a private test runner with HTTPS egress to the selected provider. Never run these scripts inside a chat plugin or publish the runtime directory. Use synthetic data. Provision credentials through a managed secret store, never chat, source or command history. There is no live mode switch.

## Merchant session CLI

Use Python 3.11+ from the repository root. A trusted backend must authorize users and supply the order ID, price and currency from its own order store. The CLI itself is for a trusted operator. Amounts are positive integer minor units of USD, GBP, EUR or BDT. No customer-controlled amounts, live goods, recurring use or automated fulfillment.

Set MERCHANT_ORIGIN to a controlled HTTPS origin without a trailing slash, with /success, /fail and /cancel handlers. Return handlers only display pending status. Keep ORDER_DB on private persistent local storage outside the repository, with restricted permissions. Keep a single authoritative ledger. The default is orders.sqlite in the working directory. Never publish a session URL, database or API response.

| Route | Additional inputs from secret manager or trusted server |
|---|---|
| stripe | STRIPE_TEST_SECRET, test Checkout permission, cards and Link enabled. Hosted wallets depend on eligibility. |
| ssl | SSL_TEST_STORE, SSL_TEST_PASSWORD and TEST_CUS_NAME, TEST_CUS_EMAIL, TEST_CUS_ADD1, TEST_CUS_CITY, TEST_CUS_STATE, TEST_CUS_POSTCODE, TEST_CUS_COUNTRY, TEST_CUS_PHONE for a synthetic store pickup. BDT only. |
| mpgs | MPGS_TEST_ID beginning TEST, MPGS_TEST_PASSWORD, MPGS_TEST_NAME for a test-gateway.mastercard.com merchant provisioned for REST v100. |

Choose one provider per order. Run one start command only on an authorized test account.

```sh
python3 merchant/gateway.py start stripe testbook1 1200 USD
python3 merchant/gateway.py start ssl testbook2 12000 BDT
python3 merchant/gateway.py start mpgs testbook3 1200 USD
```

Stripe and SSLCOMMERZ return a hosted URL for a tester to open privately. For MPGS hand checkout_config to Checkout.configure on the merchant's approved test site using the regional SDK, then use Checkout.showPaymentPage in a user click handler. No hosted UI is included. After sandbox completion, query the original order, for example with this command.

```sh
python3 merchant/gateway.py verify testbook1
```

TEST_PAYMENT_OBSERVED describes a server response in test mode. ALREADY_OBSERVED prevents duplicate processing. HOLD or RESERVED requires investigation. Keep the original ID after a timeout and verify against the dashboard. New IDs can create duplicate attempts. There is no retry loop. The tool uses authenticated pulls. Receiving webhooks and real-time fulfillment are outside this CLI. Before production, implement durable event processing, signed notifications or validated IPNs, refund and dispute state, audit retention, customer authentication, tax and inventory controls. Disable query logging on all proxies for SSLCOMMERZ validator requests.

## Google Pay, Wallet and Visa Acceptance

For a readiness query load Google's pay.js on a test HTTPS page, followed by merchant/readiness.js and call checkGooglePay(). A TEST response cannot prove a real wallet or eligible card. For the hosted route leave wallet display to Stripe. No payment sheet token passes into this repository.

For a non-sensitive test Wallet pass, install requirements-test.txt, create a generic class under an authorized test issuer, and set GOOGLE_APPLICATION_CREDENTIALS to the path of a private, narrowly scoped service-account key outside the project. Set WALLET_ISSUER_ID, WALLET_CLASS_SUFFIX and WALLET_OBJECT_SUFFIX to test values. Never publish the result. Opening the signed link may create the object after user consent.

```sh
.venv/bin/python merchant/wallet.py "$WALLET_ISSUER_ID" "$WALLET_CLASS_SUFFIX" "$WALLET_OBJECT_SUFFIX"
```

Visa Acceptance is a separate SDK integration. In a dedicated environment install a vendor-approved version of cybersource-rest-client-python containing UnifiedCheckoutV1CaptureContextApi. Configure the vendor merchant dictionary with run_environment set to apitest.cybersource.com and enable_log set to False. Call merchant.visa.capture_context(config, origin, usd_cents) from a trusted backend. This narrow adapter covers US/USD test context generation. Verify the returned context through the current vendor SDK before rendering. No token submission or settlement is implemented.

## Upstream sample workspaces

Use independent directories. Review dependency files before installing. These commands reproduce upstream starting points and were not run against merchant accounts.

```sh
git clone https://github.com/google-pay/online-quickstart-web.git
git clone https://github.com/google-wallet/rest-samples.git
git clone https://github.com/sslcommerz/SSLCommerz-PHP.git
git clone https://github.com/CyberSource/cybersource-rest-samples-python.git
git clone https://github.com/stripe-samples/checkout-one-time-payments.git
cd checkout-one-time-payments/server/python
python3 -m venv env
env/bin/python -m pip install -r requirements.txt
# After following the upstream test-only environment setup
env/bin/python -m flask run --port=4242
```
