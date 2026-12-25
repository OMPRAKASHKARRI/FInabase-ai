import test from 'node:test'
import assert from 'node:assert/strict'
import {historyFor} from './src/history.js'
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
