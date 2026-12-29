# Inputs and decision rules

Run python3 scripts/check.py from the skill directory, piping one object. No network or files are opened by the helper. Arguments below are JSON.

    {"op":"route","provider":"google-pay","country":"BD","merchant":false}
    {"op":"preview","provider":"visa"}
    {"op":"compare","expected":12000,"actual":12000,"currency":"BDT","received":"BDT","state":"paid","match":true,"verified":true,"duplicate":false,"risk":false}

Route or preview takes one provider from google-pay, wallet, link, stripe, visa, mastercard, sslcommerz, openai. Optional route country is the two-letter merchant country. Merchant means confirmed provider onboarding. Omit unknowns. Preview uses fixed synthetic inputs, and openai has no payment request. For a general international card route compare the merchant's acquirer and hosted provider. Avoid implying direct network access.

Compare uses positive integer minor units for two-decimal USD, EUR, GBP and BDT. Convert an exact decimal price by multiplying by 100. Reject fractional minor units. State may be paid, pending, declined, cancelled, refunded, disputed, authorized or unknown. Only include a flag when known. Match means the order and session match. Verified means merchant reports authenticated server-side confirmation. Duplicate means this event or payment was already handled. Risk means flagged for review. Report every reason to hold. A missing field, non-paid state, risk, duplicate, verification gap, order, amount or currency mismatch blocks consistency. A consistent result describes supplied evidence only.

## Provider map

* [Google Wallet passes](https://developers.google.com/wallet/generic/web) use a class and an object. A pass save provides no payment evidence. [Issuer integration](https://developers.google.com/pay/issuers) is separate.
* [Google Pay](https://developers.google.com/pay/api/web/guides/tutorial) requires an eligible method, supported gateway, proper environment and user interaction. DIRECT has additional compliance conditions.
* [Stripe Link](https://docs.stripe.com/payments/link/checkout-link) requires an eligible merchant and enabled method. [Stripe availability](https://stripe.com/global) omitted Bangladesh at baseline. Buyer and merchant geography are different. [Google Pay on Stripe](https://docs.stripe.com/google-pay) is conditional.
* [Visa Acceptance](https://developer.visaacceptance.com/) and [Mastercard Gateway](https://ap.gateway.mastercard.com/) involve separate merchant products. A card brand alone does not grant gateway access.
* [SSLCOMMERZ](https://sandbox.sslcommerz.com/docs) needs server validation against the original order, including amount, currency and risk level.
* [OpenAI billing](https://help.openai.com/en/articles/10421635-multicurrency-billing) depends on purchase channel. Android in-app purchases are handled by Google Play. [Merchant checkout](https://developers.openai.com/commerce/guides/accept-payments) concerns approved customer purchases on a merchant site. Never offer subscription sales or checkout links.

## Trial assessment

    {"op":"trial","currency":"BDT","today":0,"renewal":250000,"auto":true,"eligible":true,"ends":"2027-02-01T10:00+06:00","cutoff":"2027-01-31T10:00+06:00"}

Use for any product category. All facts are optional. Supply only explicitly stated prices, auto-renewal, account eligibility, trial end, cancellation cutoff, and optional first charge time (first_charge). Use zoned ISO timestamps, no invented midnight or timezone. A public offer alone cannot set eligible. Use as_of only with an explicit reference instant. The suggested review is 48 hours before the earliest known event. Convert UTC to the user's zone. This is a suggestion with no scheduled reminder. Explain when the cutoff is unknown, a renewal is possible, or today's price is nonzero. Never infer an activated trial. For unsupported currencies give a manual review using the quoted currency and amounts. [Google Play](https://support.google.com/googleplay/answer/2476088) and [OpenAI offers](https://help.openai.com/en/articles/8381046-chatgpt-promotional-subscriptionsfree-trial-invites-faq) are separate.
