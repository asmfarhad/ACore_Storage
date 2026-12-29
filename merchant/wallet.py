"""Sign a non-sensitive Google Wallet information pass with a pre-existing generic class."""
import base64
import json
import os
import re
import sys
import time
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import padding,rsa

def encode(obj):
    return base64.urlsafe_b64encode(obj).rstrip(b"=")

def make_link(issuer,cls,suffix,account):
    if not re.fullmatch("[0-9]+",issuer) or not all(re.fullmatch("[a-zA-Z0-9_-]{1,50}",k) for k in (cls,suffix)):
        raise ValueError()
    key=serialization.load_pem_private_key(account["private_key"].encode(),password=None)
    if not isinstance(key,rsa.RSAPrivateKey) or key.key_size<2048:
        raise ValueError()
    def label(s):
        return {"defaultValue":{"language":"en-US","value":s}}
    obj={"id":issuer+"."+suffix,"classId":issuer+"."+cls,"state":"ACTIVE",
         "cardTitle":label("Store information"),"header":label("Pickup information"),
         "textModulesData":[{"header":"Pickup desk","body":"Ask at customer service for pickup assistance.","id":"help"}]}
    payload={"iss":account["client_email"],"aud":"google","typ":"savetowallet","iat":int(time.time()),
             "origins":[],"payload":{"genericObjects":[obj]}}
    data=b".".join(encode(json.dumps(o,separators=(",",":")).encode()) for o in ({"alg":"RS256","typ":"JWT"},payload))
    sig=key.sign(data,padding.PKCS1v15(),hashes.SHA256())
    return "https://pay.google.com/gp/v/save/"+(data+b"."+encode(sig)).decode()

if __name__=="__main__":
    try:
        with open(os.environ["GOOGLE_APPLICATION_CREDENTIALS"]) as f:
            print(make_link(*sys.argv[1:],json.load(f)))
    except Exception:
        sys.exit("Check issuer, class, object suffix and server-side signer.")
