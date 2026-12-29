"""Merchant-side sandbox sessions. Use only from a trusted backend."""
import base64
from decimal import Decimal
import http.client
import json
import os
import re
import sqlite3
import sys
from urllib.parse import urlencode, urlsplit

STRIPE="api.stripe.com"
SSL="sandbox.sslcommerz.com"
MC="test-gateway.mastercard.com"

def require(value):
    if not value:
        raise ValueError("configuration or evidence check failed")

def send(host,path,fields=None,headers=None):
    require(host in (STRIPE,SSL,MC))
    headers=dict(headers or {})
    body=None
    if fields is not None:
        if host==MC:
            headers["Content-Type"]="application/json"
            body=json.dumps(fields)
        else:
            headers["Content-Type"]="application/x-www-form-urlencoded"
            body=urlencode(fields)
    con=http.client.HTTPSConnection(host,timeout=15)
    try:
        con.request("POST" if body else "GET",path,body,headers)
        r=con.getresponse()
        require(200<=r.status<300)
        data=r.read(1048577)
        require(len(data)<=1048576)
        return json.loads(data)
    finally:
        con.close()

def secure(url,host):
    require(isinstance(url,str) and url.startswith("https://"+host+"/"))
    require(urlsplit(url).netloc==host and all(32<ord(i)<127 and i!='\\' for i in url))
    return url

def config(provider,env):
    if provider=="stripe":
        key=env["STRIPE_TEST_SECRET"]
        require(re.fullmatch(r"(sk|rk)_test_[a-zA-Z0-9]+",key))
        return {"Authorization":"Bearer "+key}
    if provider=="ssl":
        require(env["SSL_TEST_STORE"] and env["SSL_TEST_PASSWORD"])
        return dict(store_id=env["SSL_TEST_STORE"],store_passwd=env["SSL_TEST_PASSWORD"],format="json")
    require(provider=="mpgs")
    mid=env["MPGS_TEST_ID"]
    require(re.fullmatch("TEST[A-Za-z0-9_-]+",mid) and env["MPGS_TEST_PASSWORD"])
    token=base64.b64encode(("merchant."+mid+":"+env["MPGS_TEST_PASSWORD"]).encode()).decode()
    return {"Authorization":"Basic "+token}

class Sandbox:
    def __init__(self,db,env=None,http=send):
        self.env=os.environ if env is None else env
        self.http=http
        self.db=sqlite3.connect(db,timeout=10)
        self.db.execute("""CREATE TABLE IF NOT EXISTS orders
        (oid TEXT PRIMARY KEY, provider TEXT, units INTEGER, currency TEXT,
         session TEXT, phase TEXT, UNIQUE(provider, session))""")

    def start(self,provider,oid,units,currency):
        require(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{1,29}",oid))
        require(type(units) is int and 1<=units<=99999999 and currency in ("USD","EUR","GBP","BDT"))
        env=self.env
        origin=env["MERCHANT_ORIGIN"]
        require(re.fullmatch(r"https://[a-z0-9.-]+\.[a-z]{2,}",origin))
        auth=config(provider,env)
        amount=f"{units//100}.{units%100:02d}"
        if provider=="ssl":
            require(currency=="BDT" and units>=1000)
            customer={"cus_"+name:env["TEST_CUS_"+name.upper()] for name in
                      ["name","email","add1","city","state","postcode","country","phone"]}
            require(all(customer.values()))
        if provider=="mpgs":
            require(env["MPGS_TEST_NAME"])
        # Reserve before network I/O. Ambiguous requests are never replayed automatically.
        with self.db:
            self.db.execute("INSERT INTO orders VALUES(?,?,?,?,NULL,'RESERVED')",(oid,provider,units,currency))
        result={"sandbox":True,"order":oid,"phase":"SESSION_CREATED"}
        if provider=="stripe":
            r=self.http(STRIPE,"/v1/checkout/sessions",{
                "mode":"payment","client_reference_id":oid,
                "success_url":origin+"/success","cancel_url":origin+"/cancel",
                "payment_method_types[0]":"card","payment_method_types[1]":"link",
                "line_items[0][price_data][currency]":currency.lower(),
                "line_items[0][price_data][product_data][name]":"Sandbox order "+oid,
                "line_items[0][price_data][unit_amount]":units,"line_items[0][quantity]":1},
                dict(auth,**{"Idempotency-Key":"checkout-v1-"+oid}))
            session=r["id"]
            require(r["livemode"] is False and re.fullmatch("cs_test_[a-zA-Z0-9]+",session))
            result["hosted_url"]=secure(r["url"],"checkout.stripe.com")
        elif provider=="ssl":
            r=self.http(SSL,"/gwprocess/v4/api.php",dict(auth,**customer,tran_id=oid,
                currency=currency,total_amount=amount,shipping_method="NO",product_name="Sandbox pickup",
                product_category="stationery",product_profile="general",num_of_item=1,
                success_url=origin+"/success",fail_url=origin+"/fail",cancel_url=origin+"/cancel"))
            require(r["status"]=="SUCCESS")
            session=r["sessionkey"]
            result["hosted_url"]=secure(r["GatewayPageURL"],SSL)
        else:
            path="/api/rest/version/100/merchant/"+env["MPGS_TEST_ID"]+"/session"
            r=self.http(MC,path,{"apiOperation":"INITIATE_CHECKOUT",
                "interaction":{"operation":"PURCHASE","merchant":{"name":env["MPGS_TEST_NAME"]},
                               "returnUrl":origin+"/success"},
                "order":{"id":oid,"amount":amount,"currency":currency,"description":"Sandbox order"}},auth)
            require(r["result"]=="SUCCESS")
            session=r["session"]["id"]
            result["checkout_config"]={"session":{"id":session}}
        require(isinstance(session,str) and 1<=len(session)<=256)
        with self.db:
            self.db.execute("UPDATE orders SET session=?,phase='SESSION_CREATED' WHERE oid=?",(session,oid))
        return result

    def verify(self,oid):
        row=self.db.execute("SELECT provider,units,currency,session,phase FROM orders WHERE oid=?",(oid,)).fetchone()
        require(row and row[3])
        p,units,cc,sid,phase=row
        auth=config(p,self.env)
        if p=="stripe":
            r=self.http(STRIPE,"/v1/checkout/sessions/"+sid,None,auth)
            require(r["livemode"] is False and r["id"]==sid and r["client_reference_id"]==oid
                    and r["mode"]=="payment" and r["currency"]==cc.lower()
                    and type(r["amount_total"]) is int and r["amount_total"]==units)
            ok=r["payment_status"]=="paid" and r["status"]=="complete"
        elif p=="ssl":
            r=self.http(SSL,"/validator/api/merchantTransIDvalidationAPI.php?"+urlencode(dict(auth,sessionkey=sid)))
            require(r["sessionkey"]==sid and r["tran_id"]==oid)
            ok=r["status"] in ("VALID","VALIDATED")
            if ok:
                v=self.http(SSL,"/validator/api/validationserverAPI.php?"+urlencode(dict(auth,val_id=r["val_id"])))
                require(v["val_id"]==r["val_id"] and v["tran_id"]==oid and v["currency"]==cc
                        and Decimal(str(v["amount"]))==Decimal(units)/100)
                ok=v["status"] in ("VALID","VALIDATED") and str(v["risk_level"])=="0"
        else:
            path="/api/rest/version/100/merchant/"+self.env["MPGS_TEST_ID"]+"/order/"+oid
            r=self.http(MC,path,None,auth)
            require(r["id"]==oid and r["currency"]==cc and r["merchant"]==self.env["MPGS_TEST_ID"]
                    and Decimal(str(r["amount"]))==Decimal(units)/100)
            ok=r["status"]=="CAPTURED" and Decimal(str(r["totalCapturedAmount"]))==Decimal(units)/100 and Decimal(str(r["totalRefundedAmount"]))==0
        if not ok:
            return "HOLD"
        with self.db:
            n=self.db.execute("UPDATE orders SET phase='OBSERVED' WHERE oid=? AND phase='SESSION_CREATED'",(oid,)).rowcount
        return "TEST_PAYMENT_OBSERVED" if n else "ALREADY_OBSERVED"

if __name__=="__main__":
    os.umask(0o077)
    try:
        cmd,*args=sys.argv[1:]
        s=Sandbox(os.environ.get("ORDER_DB","orders.sqlite"))
        if cmd=="start":
            provider,oid,units,cc=args
            print(json.dumps(s.start(provider,oid,int(units),cc)))
        else:
            require(cmd=="verify" and len(args)==1)
            print(s.verify(args[0]))
    except sqlite3.IntegrityError:
        sys.exit("Duplicate order or session. Check the original attempt.")
    except Exception:
        sys.exit("HOLD. Check sandbox configuration, order record and provider dashboard. No automatic retry.")
