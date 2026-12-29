const check=require('../merchant/readiness.js'), assert=require('node:assert/strict');
(async()=>{
 for(const result of [true,false,undefined]){
   const api={PaymentsClient:class{
    constructor(o){assert.equal(o.environment,"TEST")}
    async isReadyToPay(r){assert.deepEqual(r.allowedPaymentMethods[0].parameters.allowedCardNetworks,["VISA","MASTERCARD"]);return {result}}
   }};
   assert.deepEqual(await check(api),{testReady:result===true,paymentConfirmed:false});
 }
 console.log("Google Pay readiness: 3 simulated responses passed");
})().catch(e=>{console.error(e);process.exitCode=1});
