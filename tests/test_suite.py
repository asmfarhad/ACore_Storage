import base64, json, os, sqlite3, subprocess, sys, unittest
from pathlib import Path
from unittest.mock import Mock
from merchant import gateway as g,visa,wallet
from cryptography.hazmat.primitives.asymmetric import padding,rsa
from cryptography.hazmat.primitives import hashes,serialization

helper=Path(__file__).resolve().parents[1]/"checkout-inspector/skills/inspect-checkout/scripts"
sys.path.insert(0,str(helper))
from check import check,ROUTES
good=dict(op="compare",expected=100,actual=100,currency="USD",received="USD",state="paid",
          verified=True,match=True,risk=False,duplicate=False)
trial=dict(op="trial",ends="2027-01-04T12:00+06:00",cutoff="2027-01-03T00:00+06:00",
           as_of="2026-12-29T00:00Z",auto=True,today=0,renewal=250000,currency="BDT")
class Inspector(unittest.TestCase):
    def test_compare(self):
        self.assertEqual(check(good)["assessment"],"CONSISTENT_AS_REPORTED")
    def test_hold(self):
        for item in [dict(actual=99),dict(state="authorized"),dict(state="refunded"),dict(state="disputed"),
                     dict(risk=True),dict(match=False),dict(duplicate=True),dict(verified=False),dict(received="BDT")]:
            self.assertEqual(check(good|item)["assessment"],"HOLD")
    def test_omission(self):
        self.assertIn("risk_unknown",check({k:v for k,v in good.items() if k!="risk"})["issues"])
    def test_reject(self):
        for item in [dict(actual=True),dict(actual=1.1),dict(verified=1),dict(extra="ignored"),dict(currency="ABC")]:
            with self.assertRaises(ValueError):check(good|item)
    def test_stdin(self):
        for data in ['{"op":"trial","op":"trial"}','{"op":"trial","extra":"secret-marker"}',"["*4097]:
            p=subprocess.run([sys.executable,str(helper/"check.py")],input=data,text=True,capture_output=True)
            self.assertEqual(p.returncode,2)
            self.assertNotIn("secret-marker",p.stdout+p.stderr)
    def test_routes(self):
        for provider in ROUTES:
            self.assertFalse(check(dict(op="route",provider=provider))["account_access"])
            self.assertEqual(check(dict(op="preview",provider=provider))["fragment"] is None,provider=="openai")
    def test_bd(self):
        self.assertIn("BD_NOT_LISTED_FOR_STRIPE_MERCHANT_AT_BASELINE",check(dict(op="route",provider="link",country="BD"))["issues"])
    def test_trial(self):
        r=check(trial)
        self.assertEqual(r["suggested_review_utc"],"2026-12-31T18:00:00+00:00")
        self.assertFalse(r["reminder_created"])
        self.assertIn("eligible_unknown",r["issues"])
    def test_trial_end(self):
        self.assertIn("trial_ended",check(trial|dict(as_of="2027-02-01T00:00Z"))["issues"])
    def test_trial_nonzero(self):
        self.assertIn("nonzero_due_today",check(trial|dict(today=1))["issues"])
    def test_trial_timezone(self):
        with self.assertRaises(ValueError): check(trial|dict(ends="2027-04-01"))
class Sandbox(unittest.TestCase):
    def setUp(self):
        self.env=dict(MERCHANT_ORIGIN="https://shop.example",STRIPE_TEST_SECRET="rk_test_fixture",
            SSL_TEST_STORE="fixture",SSL_TEST_PASSWORD="fixture",MPGS_TEST_ID="TESTfixture",
            MPGS_TEST_PASSWORD="fixture",MPGS_TEST_NAME="Test")
        self.env.update({"TEST_CUS_"+k:"synthetic" for k in "NAME EMAIL ADD1 CITY STATE POSTCODE COUNTRY PHONE".split()})
        self.f=Mock()
        self.s=g.Sandbox(":memory:",self.env,self.f)
        self.start=dict(id="cs_test_fixture",url="https://checkout.stripe.com/c/test",livemode=False)
        self.paid=dict(id="cs_test_fixture",livemode=False,client_reference_id="lab1",mode="payment",
                       currency="usd",amount_total=1200,payment_status="paid",status="complete")
    def tearDown(self):
        self.s.db.close()
    def stripe(self):
        self.f.return_value=self.start
        self.s.start("stripe","lab1",1200,"USD")
        self.assertEqual(self.f.call_args.args[2]["payment_method_types[1]"],"link")
        self.f.return_value=self.paid
    def test_idempotent(self):
        self.stripe()
        self.assertEqual(self.s.verify("lab1"),"TEST_PAYMENT_OBSERVED")
        self.assertEqual(self.s.verify("lab1"),"ALREADY_OBSERVED")
    def test_unknown(self):
        self.f.side_effect=TimeoutError
        with self.assertRaises(TimeoutError): self.s.start("stripe","lab1",1200,"USD")
        with self.assertRaises(sqlite3.IntegrityError): self.s.start("stripe","lab1",1200,"USD")
        self.assertEqual(self.f.call_count,1)
    def test_reject_live(self):
        self.env["STRIPE_TEST_SECRET"]="wrong"
        with self.assertRaises(ValueError): self.s.start("stripe","lab1",1200,"USD")
        self.f.assert_not_called()
    def test_wrong_host(self):
        self.f.return_value=self.start|dict(url="https://checkout.stripe.com.invalid/")
        with self.assertRaises(ValueError):self.s.start("stripe","lab1",1200,"USD")
    def test_wrong_amount(self):
        self.stripe()
        self.f.return_value=self.paid|dict(amount_total=1199)
        with self.assertRaises(ValueError): self.s.verify("lab1")
    def test_unpaid(self):
        self.stripe()
        self.f.return_value=self.paid|dict(payment_status="unpaid")
        self.assertEqual(self.s.verify("lab1"),"HOLD")
    def test_ssl(self):
        q=dict(sessionkey="test",tran_id="lab1",val_id="v1",status="VALID")
        v=dict(q,amount="12.00",currency="BDT",risk_level="0")
        self.f.side_effect=[dict(sessionkey="test",status="SUCCESS",GatewayPageURL="https://sandbox.sslcommerz.com/test"),
                            q,v|dict(risk_level=1),q,v]
        self.s.start("ssl","lab1",1200,"BDT")
        self.assertEqual(self.s.verify("lab1"),"HOLD")
        self.assertEqual(self.s.verify("lab1"),"TEST_PAYMENT_OBSERVED")
    def test_mpgs(self):
        self.f.return_value=dict(session={"id":"test"},result="SUCCESS")
        self.s.start("mpgs","lab1",1200,"USD")
        r=dict(id="lab1",currency="USD",amount=12,status="CAPTURED",merchant="TESTfixture",totalCapturedAmount=12,totalRefundedAmount=0)
        self.f.return_value=r|dict(totalRefundedAmount=1)
        self.assertEqual(self.s.verify("lab1"),"HOLD")
        self.f.return_value=r
        self.assertEqual(self.s.verify("lab1"),"TEST_PAYMENT_OBSERVED")
    def test_visa(self):
        api=Mock()
        visa.capture_context({"run_environment":"apitest.cybersource.com","enable_log":False},"https://shop.example",100,api)
        body=json.loads(api.return_value.generate_unified_checkout_v1_capture_context.call_args.args[0])
        self.assertEqual(body["data"]["orderInformation"]["amountDetails"]["totalAmount"],"1.00")
        with self.assertRaises(ValueError):visa.capture_context({},"https://shop.example",100,api)
    def test_wallet_signature(self):
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        pem=key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())
        url=wallet.make_link("123456","demo","test",dict(private_key=pem.decode(),client_email="test@example.invalid"))
        data,sig=url.split("/")[-1].rsplit(".",1)
        key.public_key().verify(base64.urlsafe_b64decode(sig+"=="),data.encode(),padding.PKCS1v15(),hashes.SHA256())
        payload=json.loads(base64.urlsafe_b64decode(data.split(".")[1]+"=="))
        self.assertEqual(payload["payload"]["genericObjects"][0]["classId"],"123456.demo")
