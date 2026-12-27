// Local layout preview. All controls act on this document only.
const select = selector => document.querySelector(selector)
const two = value => String(value).padStart(2, '0')
function clock() {
  const now = new Date()
  select('time').textContent = two(now.getHours()) + ':' + two(now.getMinutes())
  select('#date').textContent = (now.getMonth()+1)+'月'+now.getDate()+'日  周'+'日一二三四五六'[now.getDay()]
}
clock()
setInterval(clock, 1000)

const volume = select('#volume')
const levels = select('#levels')
let timer
function setOpen(open) {
  clearTimeout(timer)
  levels.hidden = !open
  volume.setAttribute('aria-expanded', String(open))
  if (open) timer = setTimeout(() => setOpen(false), 6000)
}
for (const level of [0,20,40,60,80,100]) {
  const choice = document.createElement('button')
  choice.textContent = level+'%'
  choice.onclick = () => {
    select('output').value = choice.textContent
    for (const item of levels.querySelectorAll('button')) {
      item.setAttribute('aria-pressed',String(item === choice))
    }
    volume.style.opacity = level ? 1 : .55
    setOpen(false)
  }
  levels.append(choice)
}
volume.onclick = () => setOpen(levels.hidden)
document.addEventListener('pointerdown', event => {
  if (!volume.contains(event.target) && !levels.contains(event.target)) setOpen(false)
})
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') setOpen(false)
})

const effects = select('#effects')
effects.onclick = () => {
  const on = effects.getAttribute('aria-pressed') !== 'true'
  effects.setAttribute('aria-pressed',String(on))
  select('.light').hidden = !on
}

const photos = [0, 1, 2, 3, 4, 5]
const dots = photos.map(() => select('#dots').appendChild(document.createElement('i')))
let photo = 0
function showPhoto() {
  select('.photo img').src = '../../assets/images/landscape'+photos[photo]+'.jpg'
  select('.album').style.setProperty('--backdrop','url("'+select('.photo img').src+'")')
  dots.forEach((dot, i) => dot.classList.toggle('active', i === photo))
}
showPhoto()
setInterval(() => {
  photo = (photo + 1) % photos.length
  showPhoto()
}, 30000)

const cards = [
  ['行到水穷处，坐看云起时。','王维 ·《终南别业》'],
  ['星垂平野阔，月涌大江流。','杜甫 ·《旅夜书怀》'],
  ['明月松间照，清泉石上流。','王维 ·《山居秋暝》']
]
let card = 0
setInterval(() => {
  card = (card + 1) % cards.length
  select('.quote').textContent = cards[card][0]
  select('.author').textContent = cards[card][1]
}, 15000)

const lines = ['晚风翻过山的背面','月光停在你的窗前','把远方写成一封信','落在安静的湖面','等最后一盏灯熄灭','星星又亮了一点']
let elapsed = 86
setInterval(() => {
  elapsed = (elapsed + 1) % 228
  select('#elapsed').textContent = two(Math.floor(elapsed/60))+':'+two(elapsed%60)
  select('.progress i').style.width = elapsed / 228 * 100 + '%'
  const index = Math.floor((elapsed + 4) / 9)
  Array.from(select('.lyrics').children).forEach((row,i) => {
    row.textContent = lines[(index+i+2) % lines.length]
  })
}, 1000)

for (let i=0; i<17; i++) {
  const path = document.createElementNS('http://www.w3.org/2000/svg','path')
  path.setAttribute('d', 'M '+(i*6)+' 195 C 130 '+(135+i*5)+' 122 '+(38+i*10)+' 260 '+(8+i*5))
  select('.waves').append(path)
}
