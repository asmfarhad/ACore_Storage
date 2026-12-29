# Checkout Inspector | পেমেন্ট ইন্টিগ্রেশন অডিট

২৯ ডিসেম্বর ২০২৬ · v1.0.0 · Public source review and offline tests

## সিদ্ধান্ত

কথায় বলা অনুরোধ থেকে অঙ্ক, মুদ্রা, অফারের শর্ত ও ঝুঁকির হিসাব করা যায়। কার্ড আগে কোনো অ্যাপে সেভ করা আছে মানেই অন্য কোনো অ্যাপের সেই কার্ড দিয়ে চার্জ করার অধিকার আছে, এমন সিদ্ধান্ত নেওয়া যায় না। এখানে তিনটি আলাদা প্রমাণ দরকার। প্রথমে merchant ও account যোগ্য কি না। তারপর ব্যবহারকারী ঠিক কোন শর্ত মঞ্জুর করেছেন। শেষে provider সেই অর্ডারের কোন অবস্থা জানিয়েছে। সাবস্ক্রিপশন চালু হওয়ার প্রমাণ আরও আলাদা।

এই অডিটের প্রমাণ [উৎসতালিকা](sources.json)-তে আছে। ১৪টি GitHub ফাইলের blob SHA এবং ৩২টি নথি বা সার্চ-রেফারেন্স রাখা হয়েছে। সব URL সরাসরি খোলা যায়নি। কয়েকটির ক্ষেত্রে search excerpt ও GitHub connector ব্যবহার করা হয়েছে। কোনো ব্যক্তিগত backend, proprietary fraud engine, গোপন endpoint, ব্যাংকের অপ্রকাশিত decision rule বা production codebase পাওয়ার দাবি নেই। ফাইলের blob SHA একটি নির্দিষ্ট ফাইল শনাক্ত করে, পুরো repository commit নয়।

## কে কোন কাজ করে

| ব্যবস্থাপনা | প্রোটোকল ও প্রমাণ | বাস্তব সীমা |
|---|---|---|
| Google Wallet | Generic class → object → RS256 signed JWT → Save URL → ব্যবহারকারীর save | পাস ইস্যু করা যায়। পেমেন্ট কার্ড তোলা বা ডেবিট করা যায় না। |
| Google Pay | PaymentsClient → isReadyToPay → user gesture → loadPaymentData → gateway | TEST readiness authorization নয়। DIRECT পদ্ধতির জন্য উপযুক্ত PCI DSS পরিবেশ ও Google-এর অনুমোদন দরকার। |
| Stripe Link | Checkout Session-এ card ও link → hosted page → server-side retrieve | Merchant settings, মুদ্রা, ডিভাইস ও ক্রেতার যোগ্যতার ওপর পদ্ধতি প্রদর্শন নির্ভর করে। |
| Visa Acceptance | Sessions API → signed context → অনুমোদিত merchant origin → SDK | Context কোনো সফল চার্জ নয়। এই কোডে শুধু session-এর অংশ। |
| Mastercard Gateway | INITIATE_CHECKOUT → session.id → merchant SDK → Retrieve Order | Acquirer-এর merchant ID ও region/version মেলাতে হবে। SDK পেজ চালানো হয়নি। |
| SSLCOMMERZ | Hosted session → session query → val_id validation → risk review | স্থানীয় store credentials দরকার। আন্তর্জাতিক কার্ড গ্রহণের অনুমতি ব্যবসাভেদে যাচাই করতে হবে। |
| ChatGPT Wallet | ব্যবহারকারী নির্দিষ্ট ক্রয় অনুমোদন করেন। বিক্রেতার checkout ও processor অর্ডার চালায়। | প্রকাশ্য নথিতে Plus চার্জ করার সাধারণ merchant API পাওয়া যায়নি। Android-এর in-app subscription Google Play পরিচালনা করে। |

[Google Pay production](https://developers.google.com/pay/api/web/guides/test-and-deploy/request-prod-access) · [Wallet](https://developers.google.com/wallet/generic/web) · [Stripe Link](https://docs.stripe.com/payments/link/checkout-link) · [Stripe countries](https://stripe.com/global) · [SSLCOMMERZ](https://sandbox.sslcommerz.com/docs) · [OpenAI merchant payments](https://developers.openai.com/commerce/guides/accept-payments) · [OpenAI billing](https://help.openai.com/en/articles/10421635-multicurrency-billing)

## ডেভেলপার কোডের গুরুত্বপূর্ণ ফাইল

| Repository ও ফাইল | কী পরীক্ষা করা হয়েছে | ইন্টিগ্রেশনে প্রয়োগ |
|---|---|---|
| google-pay/google-pay-button · src/lib/button-manager.ts | ২৭৮ ও ৩৫১ লাইনে readiness ও payment sheet-এর পৃথক call | readiness.js কেবল প্রথমটির ফল জানায়। |
| google-wallet/rest-samples · python/demo_generic.py | create_class, create_object, create_jwt_new_objects, validate_jwt | আগে থেকে তৈরি class, নতুন object, শংসাপত্র দিয়ে স্থানীয় signature test। |
| stripe-samples/checkout-one-time-payments · server/python/server.py | Session.create, Session.retrieve ও শর্তসাপেক্ষ Webhook.construct_event | এই toolkit সরাসরি provider-কে query করে। unsigned callback দিয়ে status বদলায় না। |
| sslcommerz/SSLCommerz-PHP · checkout_hosted.php ও lib/SslCommerzNotification.php | makePayment, orderValidate, validate, VALID/VALIDATED | TLS verification চালু থাকে। অঙ্ক, currency, transaction ও risk না মিললে HOLD। |
| CyberSource/cybersource-rest-client-python · CyberSource/api/unified_checkout_capture_context_api.py | POST /up/v1/capture-contexts | পূর্ববর্তী SDK route শনাক্ত করা হয়েছে। |
| একই repo · CyberSource/api/unified_checkout_v1_capture_context_api.py | POST /uc/v1/sessions | visa.py-তে V1 class ব্যবহার করা হয়েছে। বাস্তব merchant SDK call এখনও বাকি। |

[Visa Acceptance](https://developer.visaacceptance.com/docs/vas/en-us/unified-checkout/developer/all/rest/unified-checkout.html) · [Stripe webhook verification](https://docs.stripe.com/webhooks/signature) · [SSLCOMMERZ validation](https://sandbox.sslcommerz.com/doc/v4/order-validation.html)

## বাংলাদেশের ব্যবহারকারীর জন্য সিদ্ধান্ত

Stripe-এর প্রকাশিত merchant onboarding তালিকায় বাংলাদেশ দেখা যায়নি। এটি বাংলাদেশে ইস্যু করা সব কার্ড আন্তর্জাতিক merchant-এর কাছে অচল হওয়ার প্রমাণ নয়। দেশীয় ব্যবসার ক্ষেত্রে SSLCOMMERZ test store দিয়ে শুরু করা যায়। কোন currency, card network ও cross-border সুবিধা অনুমোদিত তা প্রতিষ্ঠানের চুক্তি ও acquirer থেকে নিশ্চিত করতে হবে। গ্রাহক হিসেবে কোনো নির্দিষ্ট বিক্রেতার checkout-এ যা দেখা যায় এবং ব্যাংকের অনুমোদনই প্রাসঙ্গিক।

## Trial ও পেমেন্ট ব্যর্থতার তদন্ত

| দেখা যাচ্ছে | এখনো যা অজানা | পরবর্তী প্রমাণ |
|---|---|---|
| Free trial banner | বর্তমান account যোগ্য কি না | একই account-এর চূড়ান্ত terms ও আজকের total |
| আজ শূন্য টাকা | ভবিষ্যৎ auto-renewal বা temporary hold | পরের তারিখ, tax-সহ amount, cancellation deadline |
| OTP নেই | challenge তৈরি হয়েছিল কি না | PSP status, issuer challenge outcome ও সময়, OTP-এর মান নয় |
| Wallet-এ কার্ড আছে, checkout-এ নেই | merchant বা issuer কোনটি সীমা দিয়েছে | merchant country, currency, payment settings, device readiness |
| success পেজ | captured, pending, refunded অথবা অন্য order | server query, amount, currency, risk ও original order match |
| অর্ডার timeout | provider আগেই session বানিয়েছে কি না | একই order-এর dashboard record, নতুন attempt নয় |
| Payment paid | subscription সুবিধা সক্রিয় কি না | billing channel-এর entitlement, receipt, plan ও renewal status |

[Google Play trial terms](https://support.google.com/googleplay/answer/2476088?hl=en) · [OpenAI promotions](https://help.openai.com/en/articles/8381046-chatgpt-promotional-subscriptionsfree-trial-invites-faq)

ফ্রি ট্রায়াল যাচাইয়ে আগে জানা cutoff, প্রথম চার্জ ও trial end-এর মধ্যে প্রথম সময়টি থেকে ৪৮ ঘণ্টা বাদ দিয়ে প্রস্তাবিত review সময় দেখায়। এটি কোনো provider-এর নিশ্চিত নিরাপদ cutoff নয়। অ্যালার্ম বা subscription তৈরি হয় না। বাংলাদেশি টাকায় ২৫০০.০০ হলে দুই দশমিকের minor unit ইনপুট ২৫০০০০। অজানা সময় বা শূন্যের চেয়ে বেশি অগ্রিম চার্জ স্পষ্ট দেখায়।

## যাচাই ও প্রকাশনা

২১টি Python test এবং ৩টি JS response case স্থানীয়ভাবে পাস করেছে। Wallet URL-এ সাময়িক RSA key দিয়ে স্বাক্ষর করা এবং public key দিয়ে যাচাই করা হয়েছে। Stripe, SSLCOMMERZ, MPGS, Visa SDK ও Google Pay-এর উত্তর পরীক্ষায় অনুকরণ করা হয়েছে। এগুলো লাইভ লেনদেন, Google Wallet-এ pass save বা ব্যাংক গ্রহণের প্রমাণ দেয় না। [কমান্ড ও সেটআপ](Setup.md) আলাদা রাখা হয়েছে।

OpenAI-এর [Plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines) অনুযায়ী সাধারণ plugin commerce বর্তমানে physical goods-এ সীমিত। অনুমোদিত ব্যতিক্রম ছাড়া checkout merchant-এর site-এ হয়। প্যাকেজটির নিজস্ব কোনো পণ্য, checkout, billable action বা stored credential নেই। [Public submission](https://developers.openai.com/plugins/deploy/submission)-এর জন্য যাচাইকৃত পরিচয় ও review দরকার। GitHub handle কেবল project attribution। এটি verified OpenAI developer নামের নিশ্চয়তা দেয় না।
