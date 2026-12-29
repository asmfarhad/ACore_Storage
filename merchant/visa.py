"""Create a Visa Acceptance capture context through the CyberSource SDK, test host only."""
import json
import re

def capture_context(config,origin,usd_cents,api_class=None):
    if config.get("run_environment")!="apitest.cybersource.com" or config.get("proxy_host") or config.get("enable_log") is not False:
        raise ValueError("use the test SDK environment with logging off")
    if not re.fullmatch(r"https://[a-z0-9.-]+\.[a-z]{2,}",origin) or type(usd_cents) is not int or not 1<=usd_cents<=99999999:
        raise ValueError("invalid origin or amount")
    if api_class is None:
        from CyberSource import UnifiedCheckoutV1CaptureContextApi as api_class
    body=dict(targetOrigins=[origin],country="US",locale="en_US",
              data={"orderInformation":{"amountDetails":{"totalAmount":f"{usd_cents//100}.{usd_cents%100:02d}","currency":"USD"}}})
    return api_class(config).generate_unified_checkout_v1_capture_context(json.dumps(body))
