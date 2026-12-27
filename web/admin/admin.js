const $=s=>document.querySelector(s), make=t=>document.createElement(t)
let csrf,rows=[],edit=null,limit=30,timer
function note(s){
  const out=$('output')
  out.hidden=false;out.textContent=s
  clearTimeout(timer);timer=setTimeout(()=>out.hidden=true,4500)
}
onunhandledrejection=e=>note(e.reason.message||'请求失败')
async function api(path,data,method='POST'){
  const opt=data===undefined?{}:{method,headers:{'X-CSRF':csrf},body:data}
  if(data!==undefined&&!(data instanceof File)){
    opt.headers['Content-Type']='application/json'
    opt.body=JSON.stringify(data)
  }
  const r=await fetch('/'+path,opt)
  if(!r.ok)throw Error((await r.json().catch(()=>null))?.detail||'操作失败，请刷新页面重试')
  return r.json()
}
document.querySelectorAll('nav button').forEach((btn,i)=>btn.onclick=()=>{
  document.querySelectorAll('section').forEach((s,j)=>s.hidden=i!==j)
  $('nav .active')?.classList.remove('active')
  btn.classList.add('active')
})
$('nav button').click()
async function settings(){
  const data=await api('settings')
  csrf=data.csrf
  $('#open').href='http://127.0.0.1:'+data.port
  for(const k of ['photo','card','city','lat','lon'])$('[name='+k+']').value=data.config[k]
  $('[name=effects]').checked=data.config.effects
  $('[name=effects]').dataset.saved=String(data.config.effects)
}
for(const id of ['config','location']){
  $('#'+id).onsubmit=async e=>{
    e.preventDefault()
    const data=Object.fromEntries(new FormData(e.target))
    for(const field of e.target.querySelectorAll('input[type=number][name]')){
      data[field.name]=field.valueAsNumber
    }
    if(id==='config'){
      const effect=$('[name=effects]')
      delete data.effects
      if(String(effect.checked)!==effect.dataset.saved)data.effects=effect.checked
    }
    await api(id,data)
    await settings();note('已保存')
  }
}
let searchId=0
const cityInput=$('[name=city]'), select=$('#cities')
cityInput.oninput=()=>{
  searchId++
  select.hidden=true
  select.replaceChildren()
  $('[name=lat]').value=$('[name=lon]').value=''
}
$('#search').onclick=async()=>{
  const id=++searchId
  const list=await api('city?q='+encodeURIComponent(cityInput.value))
  if(id!==searchId)return
  select.hidden=false;select.replaceChildren(new Option('选择城市并核对坐标',''))
  if(!list.length)note('无匹配城市，可直接输入经纬度')
  list.forEach((c,i)=>select.add(new Option(c.label,i)))
  select.onchange=()=>{
    const c=list[select.value]
    if(c)for(const k of ['city','lat','lon'])$('[name='+k+']').value=c[k]
  }
}
function button(text,fn){
  const b=make('button');b.textContent=text;b.className='muted';b.onclick=fn;return b
}
async function library(){
  const res=await api('library')
  rows=res.rows
  $('#count').textContent=res.images.length+' 张'
  $('#total').textContent=rows.length+' 条'
  $('#images').replaceChildren()
  $('#tags').replaceChildren(...[...new Set(rows.map(r=>r[0]))].map(t=>new Option(t,t)))
  for(const key of res.images){
    const div=make('div'),img=make('img')
    img.loading='lazy';img.src='/image/'+key
    div.append(img,button('删除',async()=>{
      if(confirm('从图库移除这张原图？')){await api('image/'+key,{},'DELETE');await library()}
    }))
    $('#images').append(div)
  }
  cards()
}
const editor=$('#editor')
function cards(){
  const box=$('#cards')
  box.replaceChildren()
  let count=0
  rows.forEach((row,i)=>{
    if(!row.join(' ').includes($('#filter').value)||++count>limit)return
    const div=make('div'),span=make('span')
    div.className='entry';span.textContent=row.join(' · ')
    div.append(span,button('编辑',()=>{
      edit=i
      editor.elements.category.value=row[0];editor.elements.content.value=row[1]
      $('#save').textContent='保存更改';editor.scrollIntoView();editor.elements.content.focus()
    }),button('删除',async()=>{
      if(confirm('删除这条卡片？')){await api('edit',{index:i,old:row});editor.reset();await library()}
    }))
    box.append(div)
  })
  $('#more').hidden=count<=limit
}
$('#filter').oninput=()=>{limit=30;cards()}
$('#more').onclick=()=>{limit+=30;cards()}
editor.onreset=()=>{edit=null;$('#save').textContent='添加卡片'}
editor.onsubmit=async e=>{
  e.preventDefault()
  await api('edit',{index:edit,old:rows[edit],row:[editor.elements.category.value,editor.elements.content.value]})
  editor.reset();$('#filter').value='';await library();note('已保存卡片')
}
for(const id of ['upload','import'])$('#'+id).onchange=async e=>{
  try{
    if(id==='import'){
      const file=e.target.files[0]
      if(!file)return
      const check=await api('inspect',file)
      const heading='有效 '+check.valid+' 条，重复 '+check.duplicates.length+' 条，格式错误 '+check.errors.length+' 条'
      if(check.duplicates.length||check.errors.length){
        const issues=check.errors.slice(0,5)
        if(check.duplicates.length)issues.unshift('重复行 '+check.duplicates.slice(0,10).join('、'))
        alert([heading,...issues,'原卡片库已保留'].join('\n'))
        return
      }
      const action=check.valid?'整库替换为 '+check.valid+' 条':'清空全部卡片'
      if(!confirm(heading+'。当前有 '+check.existing+' 条，确认'+action+'？'))return
    }
    for(const file of e.target.files)await api(id==='upload'?'image':'import',file)
    note('已保存')
  }finally{e.target.value='';editor.reset();await library()}
}
settings().then(library)
document.addEventListener('visibilitychange',async()=>{
  const input=$('[name=effects]')
  if(document.hidden||String(input.checked)!==input.dataset.saved)return
  const saved=(await api('settings')).config.effects
  if(String(input.checked)===input.dataset.saved){
    input.checked=saved
    input.dataset.saved=String(saved)
  }
})
