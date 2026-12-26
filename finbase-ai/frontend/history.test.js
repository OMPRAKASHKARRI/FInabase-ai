import test from 'node:test'
import assert from 'node:assert/strict'
import {historyFor,restoreChats,requestAnswer} from './src/history.js'
const turn = question => ({question,sources:[{}]})
test('preserves topic across successive follow-ups',()=>{
 assert.deepEqual(historyFor(['Loan foreclosure','What if I close it after 18 months?','What about after 30 months?'].map(turn)),['Loan foreclosure'])
})
test('bounds context and excludes failures',()=>{
 assert.deepEqual(historyFor([...['one','two','three','four','What about UPI?'].map(turn),{error:true}]),['two','three','four','What about UPI?'])
})
test('keeps a new topic and excludes subsequent time-only turns',()=>{
 const turns=['Loan foreclosure','What about NEFT?','And after 7 days?'].map(turn)
 assert.deepEqual(historyFor(turns),['Loan foreclosure','What about NEFT?'])
})
test('abstention clears stale context without mutating another chat',()=>{
 const a=[turn('Loan foreclosure')], b=[turn('UPI limit'),{mode:'abstention'}]
 assert.deepEqual(historyFor(b),[])
 assert.deepEqual(historyFor(a),['Loan foreclosure'])
})

const rich={question:'What about national holidays?',answer:'Untrusted text',sources:[
 {chunk_id:'0123456789abcdef',document_name:'Client claim'}, {chunk_id:'0123456789abcdef'}]}
test('transmits only question and unique opaque references',()=>{
 assert.deepEqual(historyFor([rich]),[{question:rich.question,chunk_ids:['0123456789abcdef']}])
})
test('reload retains existing messages and recovers an interrupted turn',()=>{
 const saved=[{id:'a',title:'Test',turns:[rich,{question:'pending'}]}]
 const chat=restoreChats(JSON.stringify(saved),()=>null)[0]
 assert.deepEqual(chat.turns[0],rich)
 assert.match(chat.turns[1].error,/interrupted/)
 assert.deepEqual(historyFor(chat.turns),historyFor([rich]))
})
test('invalid local storage does not crash rendering',()=>{
 assert.deepEqual(restoreChats('invalid',()=>({id:'new'})),[{id:'new'}])
})
test('stale references fall back once to the legacy payload after validation failure',async()=>{
 const sent=[]
 const api={post:async(path,body)=>{
  sent.push([path,body])
  if(sent.length===1)throw {response:{status:422}}
  return {data:'ok'}
 }}
 await requestAnswer(api,'Next?','id',[rich])
 assert.equal(sent.length,2)
 assert.deepEqual(sent[1],['/chat',{question:'Next?',history:[rich.question],session_id:'id'}])
})
test('rate limits never trigger an unrequested frontend retry',async()=>{
 let calls=0
 await assert.rejects(requestAnswer({post:async()=>{calls++;throw {response:{status:429}}}},'Why?','a',[rich]))
 assert.equal(calls,1)
})
