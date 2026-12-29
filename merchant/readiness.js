// On an HTTPS merchant page load https://pay.google.com/gp/p/js/pay.js first.
async function checkGooglePay(api = globalThis.google.payments.api) {
  const client = new api.PaymentsClient({environment:"TEST"});
  const request = {apiVersion:2,apiVersionMinor:0,allowedPaymentMethods:[
    {type:"CARD",parameters:{allowedCardNetworks:["VISA","MASTERCARD"],
       allowedAuthMethods:["PAN_ONLY","CRYPTOGRAM_3DS"]}}]};
  const answer = await client.isReadyToPay(request);
  return {testReady:answer.result === true, paymentConfirmed:false};
}
if (typeof module !== "undefined") module.exports = checkGooglePay;
