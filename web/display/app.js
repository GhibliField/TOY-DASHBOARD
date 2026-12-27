const $=s=>document.querySelector(s), el=id=>document.getElementById(id)
let ws, retry, last=0, state, received, toastTimer, oldCard, lyricKey, line, stopped=false
const main=$('main'),gate=el('gate'), assets={}
const send=(op,value)=>{if(state&&ws?.readyState===1)ws.send(JSON.stringify({op,value}))}
function toast(s){
  clearTimeout(toastTimer)
  el('toast').textContent=s
  el('toast').hidden=false
  toastTimer=setTimeout(()=>el('toast').hidden=true,5000)
}
function picture(id,key){
  const img=el(id), old=assets[id]
  if(old?.key===key)return
  if(old?.url)URL.revokeObjectURL(old.url)
  old?.controller.abort()
  const item=assets[id]={key,controller:new AbortController()}
  img.hidden=true
  img.removeAttribute('src')
  if(id==='image'){
    el('ambient').style.backgroundImage=''
    weatherLayer.stop()
  }
  if(!key)return
  fetch('/media/'+key,{headers:{'X-Session':sessionStorage.session},signal:item.controller.signal})
  .then(r=>r.ok?r.blob():Promise.reject()).then(async blob=>{
    if(assets[id]!==item)return
    item.url=URL.createObjectURL(blob)
    img.src=item.url
    await img.decode()
    if(assets[id]!==item)return
    img.hidden=false
    if(id==='image'){
      el('ambient').style.backgroundImage='url('+item.url+')'
      $('.photo').style.setProperty('--aspect',img.naturalWidth/img.naturalHeight)
      weatherLayer.update()
    }
    if(!weatherLayer.motion.matches)img.animate([{opacity:0},{opacity:1}],500)
  }).catch(()=>{
    if(assets[id]!==item)return
    item.key=null
    if(id==='image'){
      el('empty').hidden=false
      label('empty','图片暂不可用，正在重试')
    }
  })
}
function disconnect(lost){
  closeMenus()
  dialog.close()
  pendingVolume=null
  weatherLayer.stop()
  main.hidden=true
  state=null
  el('lines').replaceChildren()
  for(const node of levels.querySelectorAll('button'))node.removeAttribute('aria-pressed')
  volume.removeAttribute('title')
  volume.setAttribute('aria-label','音量')
  el('sky').removeAttribute('title')
  effects.removeAttribute('title')
  el('dots').removeAttribute('title')
  oldCard=lyricKey=dotsKey=null
  el('quote').textContent=''
  $('output').textContent='—'
  el('dots').replaceChildren()
  for(const id of ['title','artist','type','by','sky','source','work','position','elapsed'])label(id,'')
  $('progress').value=0
  el('volume').classList.remove('mute')
  el('effects').removeAttribute('aria-pressed')
  $('dialog div').textContent=''
  el('toast').textContent=''
  picture('image','')
  picture('cover','')
  el('toast').hidden=true
  gate.hidden=false
  gate.textContent=lost?'看板已由其他设备接管，或服务已重启':'连接中断，正在重试…'
  if(lost){
    stopped=true
    const btn=document.createElement('button')
    btn.textContent='重新接管'
    btn.onclick=()=>connect(true)
    gate.append(btn)
  }
}
function connect(claim=false){
  clearTimeout(retry)
  if(stopped&&!claim)return
  // A frozen tab may still hold a half-open socket when it returns to the foreground.
  if(ws?.readyState<2)ws.close()
  stopped=false
  gate.replaceChildren(claim?'正在接管…':'正在连接看板…')
  const socket=ws=new WebSocket('ws://'+location.host+'/live')
  socket.onopen=()=>{
    if(socket!==ws)return socket.close()
    socket.send(JSON.stringify(claim||!sessionStorage.session?{op:'claim'}:{op:'resume',token:sessionStorage.session}))
  }
  socket.onmessage=e=>{
    if(socket!==ws)return
    const data=JSON.parse(e.data)
    if(data.token){sessionStorage.session=data.token;last=0;return}
    if(data.error){pendingVolume=null;return toast(data.error)}
    if(data.seq<=last)return
    last=data.seq
    render(data)
  }
  socket.onclose=e=>{
    if(socket!==ws)return
    disconnect(e.code===4001)
    if(!stopped)retry=setTimeout(()=>connect(),2500)
  }
}
const volume=el('volume'), levels=el('levels'), effects=el('effects')
const dialog=$('dialog')
let closeTimer, pendingVolume, dotsKey
function closeMenus(){
  clearTimeout(closeTimer)
  for(const id of ['levels','source'])el(id).hidden=true
  for(const id of ['volume','sky'])el(id).setAttribute('aria-expanded','false')
}
function toggle(button,panel){
  const open=panel.hidden
  closeMenus()
  if(open){
    panel.hidden=false
    button.setAttribute('aria-expanded','true')
    closeTimer=setTimeout(closeMenus,6500)
  }
}
volume.onclick=()=>toggle(volume,levels)
el('sky').onclick=()=>toggle(el('sky'),el('source'))
document.addEventListener('pointerdown',e=>{
  if(!e.target.closest('#volume,#levels,#sky,#source'))closeMenus()
})
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeMenus()})
effects.onclick=()=>{if(state)send('effects',!state.effects)}
for(let v=0;v<=100;v+=20){
  const button=document.createElement('button')
  button.textContent=v+'%'
  button.dataset.volume=v
  button.onclick=()=>{
    pendingVolume=v
    send('volume',v)
  }
  levels.append(button)
}
$('dialog button').onclick=()=>dialog.close()
dialog.onclick=e=>{if(e.target===dialog)dialog.close()}
function details(node,getText){
  node.tabIndex=0
  node.onclick=()=>{
    if(!state)return
    $('dialog div').textContent=getText()
    closeMenus()
    dialog.showModal()
  }
  node.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();node.click()}}
}
details($('.meta'),()=>[state.track.title,state.track.artist,state.track.album].filter(Boolean).join('\n'))
details($('.card'),()=>state.card.join('\n'))
details(el('lyrics'),()=>state.lyric.plain||state.lyric.lines?.map(row=>row[1]).join('\n')||el('lines').textContent)

function label(id,v){const n=el(id);if(n.textContent!==v)n.textContent=v}
function render(s){
  const changed=state?.track.id!==s.track.id
  state=s;received=performance.now()
  gate.hidden=true;main.hidden=false
  const date=new Date(s.clock)
  $('time').textContent=s.clock.slice(11,16)
  label('date',date.toLocaleDateString('zh-CN',{month:'long',day:'numeric'})+' \n'+date.toLocaleDateString('zh-CN',{weekday:'long'}))
  label('work','WorkBuddy · '+s.work)
  $('.buddy').style.setProperty('--dot',({'执行中':'#65efc7','等待确认':'#ffbb61','异常':'#ff7373','已完成':'#65efc7'})[s.work]||'#aaa')
  if(s.notice && s.sent-s.notice<15 && sessionStorage.notice!=s.notice){
    sessionStorage.notice=s.notice;toast('WorkBuddy 任务已完成')
  }
  label('sky',s.weather?.label||'天气待设置')
  label('source',s.weather?.source||'在电脑管理页选择城市')
  const level=s.volume==null?'不可用':s.volume===0?'静音':s.volume+'%'
  $('output').textContent=level
  volume.title='音量 · '+level
  volume.setAttribute('aria-label',volume.title)
  volume.classList.toggle('mute',s.volume===0)
  for(const button of levels.querySelectorAll('button')){
    button.setAttribute('aria-pressed',Number(button.dataset.volume)===s.volume)
  }
  if(pendingVolume!=null && s.volume===pendingVolume){
    closeMenus()
    pendingVolume=null
  }
  effects.setAttribute('aria-pressed',String(s.effects))
  effects.title=s.effects?(s.weather.effect?'关闭天气特效':'特效开启，等待有效天气或照片'):'启用天气特效'
  el('sky').title=el('source').textContent
  if(!s.image)label('empty','请在管理页添加照片')
  el('empty').hidden=!!s.image
  picture('image',s.image)
  weatherLayer.update()
  const nextDots=s.index+'/'+s.count
  if(nextDots!==dotsKey){
    dotsKey=nextDots
    const dots=el('dots')
    dots.replaceChildren()
    for(let i=0;i<Math.min(7,s.count);i++){
      const dot=document.createElement('i')
      if(i===s.index%7)dot.className='active'
      dots.append(dot)
    }
    dots.title=s.count?(s.index+1)+' / '+s.count:''
  }
  if(oldCard!==JSON.stringify(s.card)){
    oldCard=JSON.stringify(s.card)
    const value=s.card[1]||'请在管理页添加卡片'
    const divider=value.lastIndexOf(' ——')
    const body=divider<0?value:value.slice(0,divider)
    label('type',s.card[0]||'卡片库为空')
    label('quote',body)
    label('by',divider<0?'':value.slice(divider+3))
    el('by').hidden=divider<0
    el('quote').classList.toggle('long',body.length>28)
    el('quote').scrollTop=0
    if(!weatherLayer.motion.matches)$('.card').animate([{opacity:.45},{opacity:1}],420)
  }
  const t=s.track
  picture('cover',s.cover?t.id:'')
  label('title',t.title||'等待播放')
  label('artist',[t.artist,t.app,t.id&&!t.playing?'已暂停':''].filter(Boolean).join(' · ')||'Spotify · 网易云音乐')
  $('.bars').hidden=!t.playing
  $('.progress').hidden=!t.id
  if(!t.id){
    label('elapsed','')
    label('position','')
    $('progress').value=0
  }
  const key=JSON.stringify([t.id,s.lyric,t.pos==null,!t.duration])
  if(key!==lyricKey||changed){
    lyricKey=key;line=null
    const list=el('lines')
    list.replaceChildren();list.style.transform=''
    el('lyrics').scrollTop=0
    const plain=t.pos==null||!t.duration||!s.lyric.lines?.length
    el('lyrics').classList.toggle('static',plain)
    if(plain)list.textContent=s.lyric.plain||s.lyric.lines?.map(x=>x[1]).join('\n')||
      (!t.id?'播放后自动同步歌词':s.lyric.instrumental?'纯音乐':t.pos==null?'同步不可用':'暂无歌词')
    else for(const [,text] of s.lyric.lines){
      const div=document.createElement('div');div.textContent=text;list.append(div)
    }
  }
  tick()
}
const stamp=v=>Math.floor(v/60)+':'+String(Math.floor(v%60)).padStart(2,'0')
function tick(){
  if(!state || document.hidden || !state.track.id)return
  const t=state.track
  $('progress').hidden=t.pos==null||!t.duration
  if(t.pos==null||!t.duration){
    label('elapsed','')
    return label('position',t.id?'同步不可用':'')
  }
  const age=Math.max(0,state.sent-t.sampled)+(performance.now()-received)/1000
  const pos=Math.min(t.duration,t.pos+(t.playing?age*(t.rate??1):0))
  $('progress').value=pos/t.duration
  label('elapsed',stamp(pos));label('position',stamp(t.duration))
  const lines=state.lyric.lines
  if(!lines?.length)return
  let lo=0, hi=lines.length
  while(lo<hi){
    const mid=(lo+hi)>>>1
    if(lines[mid][0]<=pos)lo=mid+1
    else hi=mid
  }
  const i=lo-1
  if(i===line)return
  const jump=line==null||Math.abs(i-line)>1
  line=i
  const list=el('lines'), cur=list.children[Math.max(i,0)]
  list.querySelector('.now')?.classList.remove('now')
  if(i>=0)cur.classList.add('now')
  if(jump)cur.scrollTop=0
  const panel=el('lyrics')
  panel.style.setProperty('--room',panel.clientHeight+'px')
  const overflow=cur.scrollHeight>panel.clientHeight
  panel.classList.toggle('multiline',overflow)
  panel.scrollTop=0
  list.style.transitionDuration=jump?'0s':''
  list.style.transform='translateY('+(Math.max(0,(panel.clientHeight-cur.offsetHeight)/2)-cur.offsetTop)+'px)'
}
setInterval(tick,150)
const recenter=()=>{
  line=null
  tick()
}
new ResizeObserver(recenter).observe(el('lyrics'))
onresize=recenter
function syncVisible(){
  if(document.hidden||stopped||!ws)return
  if(ws.readyState===WebSocket.OPEN){
    if(state && performance.now()-received>5000){
      disconnect(false)
      connect()
    }else send('sync')
  }else if(ws.readyState===WebSocket.CLOSED)connect()
}
document.onvisibilitychange=()=>{
  if(document.hidden){weatherLayer.stop();closeMenus()}
  else {line=null;syncVisible()}
}
addEventListener('online',syncVisible)
addEventListener('pagehide',()=>{
  clearTimeout(retry)
  if(stopped)return
  const current=ws
  ws=null
  current?.close()
  disconnect(false)
})
addEventListener('pageshow',e=>{if(e.persisted&&!stopped&&!ws)connect()})
const weatherLayer=new WeatherLayer($('canvas'),()=>state)
if(document.prerendering)document.addEventListener('prerenderingchange',()=>connect(),{once:true})
else connect()

for (let i=0; i<17; i++) {
  const path = document.createElementNS('http://www.w3.org/2000/svg','path')
  path.setAttribute('d', 'M '+(i*6)+' 195 C 130 '+(135+i*5)+' 122 '+(38+i*10)+' 260 '+(8+i*5))
  $('.waves').append(path)
}
