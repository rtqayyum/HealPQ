import assert from 'node:assert/strict'
import {extractDay} from './parse.mjs'
const d='2025-01-02'
for (const [s,lines] of [
  ['Neutron',['a | b: example | 01:11','b | a, response | 01:12']],
  ['Core',[d+'T01:11:00 <a> b: example',d+'T01:12:00 <b> a, response']],
  ['WHATWG',['01:11 | <a> | b: example','01:12 | <b> | a, response']]]){
  const x=extractDay(s,d,'Total lines: 2\nL0: '+lines[0]+'\nL1: '+lines[1])
  assert.deepEqual(x.events,[[s,d,71,1,0,0],[s,d,72,1,1,1]])
  assert.equal(extractDay(s,d,'Total lines: 2\nL0: '+lines[0]).status,'partial')
}
console.log('Parser checks passed.')
