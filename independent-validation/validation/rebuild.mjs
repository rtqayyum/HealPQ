// Optional independent check from archived, line-numbered page renderings.
// The published experiments read the reduced CSV, so they do not need Node.js.
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import assert from 'node:assert/strict'
import {extractDay} from './parse.mjs'
const dir=fileURLToPath(new URL('../data/external/',import.meta.url))
const renderings=process.argv[2]
if(!renderings) throw Error('Usage: node validation/rebuild.mjs DIRECTORY > rebuilt.csv')
const read=f=>readFileSync(f,'utf8').trimEnd().replaceAll('\r\n','\n')
const header='source,date,minute,pair,side,target_previously_posted'
const result=[header]
const manifest=read(join(dir,'days.csv')).split('\n').slice(1)
for (const line of manifest){
  // These seven fields contain no commas or quoted strings.
  const [source,date,url,status,n,posts,count]=line.split(',')
  if(status!=='complete')continue
  const x=extractDay(source,date,read(join(renderings,source+'-'+date+'.txt')))
  assert.deepEqual([x.status,x.n,x.posts,x.events.length],[status,+n,+posts,+count],url)
  for(const event of x.events)result.push(event.join(','))
}
process.stdout.write(result.join('\n')+'\n')
assert.equal(result.join('\n'),read(join(dir,'events.csv')),'The regenerated metadata changed')
