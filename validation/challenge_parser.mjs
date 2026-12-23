export function extractDay(source,date,s) {
  const n=Number(s.match(/Total lines: (\d+)/)?.[1]||0)
  const lines=[...s.matchAll(/^L(\d+):\s*?(.*)$/gm)].map(m=>[Number(m[1]),m[2].trim()])
  if(!n || n!==lines.length||lines.some(([i],j)=>i!==j))return {status:n?'partial':'unavailable',n,posts:0,events:[]}
  const posts=[]
  const deny=new Set(['bitcoin-git','bitcoin-github','gribble','opendevreview','openstack','openstackgerrit','openstackstatus','opendevstatus','meetbot','gerritbot','zuul','openstackbot','matrixbot','ubottu','ubot3','ubot5','ubot93','ubuntulog','ubot'])
  for(const [i,line] of lines){
    const a=line.replace(/【\d+†(\d\d:\d\d)】/g,'$1')
    let tm,name,body,m
    if(source==='Core'){
      m=a.match(/\d{4}-\d\d-\d\dT(\d\d:\d\d):\d\d\s+<([A-Za-z0-9_-]{1,30})>\s+(.+)$/)
      if(!m)continue
      ;[,tm,name,body]=m
    }else if(source==='WHATWG'){
      m=a.match(/^(\d\d:\d\d)\s*\|\s*<([^<>|]{1,60})>\s*\|\s*(.*)$/)
      if(!m)continue
      ;[,tm,name,body]=m
    }else{
      m=a.match(/^([A-Za-z0-9_-]{1,30})\s*\|\s*(.+?)\s*\|\s*(\d\d:\d\d)$/)
      if(!m)continue
      ;[,name,body,tm]=m
    }
    const other=body.match(/^([^:,|<>]{1,60})[:,](?:\s|$)/)
    const sender=name.toLowerCase().trim()
    if(deny.has(sender))continue
    posts.push([Number(tm.slice(0,2))*60+Number(tm.slice(3)),sender,other?other[1].trim().toLowerCase():''])
  }
  const names=new Set(posts.map(t=>t[1])),seen=new Set(),pairs=new Map(),events=[]
  for (const [t,u,v] of posts) {
    if (names.has(v)&&u!==v){
      let key=JSON.stringify([u,v].sort())
      if(!pairs.has(key)) pairs.set(key,[pairs.size+1,u])
      let [id,first]=pairs.get(key)
      events.push([source,date,t,id,Number(first!==u),Number(seen.has(v))])
    }
    seen.add(u)
  }
  return {status:'complete',n,posts:posts.length,events}
}
