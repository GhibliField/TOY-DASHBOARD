// These normalized positions are reused across photos and canvas resizes.
class WeatherLayer {
  constructor(canvas, snapshot) {
    this.canvas=canvas
    this.snapshot=snapshot
    this.ctx=canvas.getContext('2d')
    this.motion=matchMedia('(prefers-reduced-motion: reduce)')
    this.motion.onchange=()=>this.update()
    this.drops=Array.from({length:100},(_,i)=>({
      x:(i*.61803399)%1, y:(i*.35127)%1, speed:.55+(i%11)*.06, radius:1+i%4
    }))
    this.frame=0
    this.frameTime=40
    this.slowFrames=0
    this.resizeObserver=new ResizeObserver(()=>this.resize())
    this.resizeObserver.observe(canvas.parentElement)
  }
  resize(){
    const limit=Math.max(1,this.canvas.clientWidth,this.canvas.clientHeight)
    const scale=Math.min(1,1100/limit)
    this.canvas.width=Math.round(this.canvas.clientWidth*scale)
    this.canvas.height=Math.round(this.canvas.clientHeight*scale)
  }
  stop(){
    cancelAnimationFrame(this.frame)
    this.frame=0
    this.canvas.hidden=true
  }
  update(){
    const s=this.snapshot()
    if(!this.ctx || !s?.effects || !s.weather.effect || document.hidden ||
       this.motion.matches || document.getElementById('image').hidden)return this.stop()
    if(this.frame)return
    this.canvas.hidden=false
    this.resize()
    this.last=0
    this.frame=requestAnimationFrame(this.draw)
  }
  draw=now=>{
    this.frame=requestAnimationFrame(this.draw)
    if(now-this.last<this.frameTime)return
    if(this.last && now-this.last>85){
      if(++this.slowFrames>=6)this.frameTime=65
    }else this.slowFrames=0
    this.last=now
    const ctx=this.ctx, w=this.canvas.width, h=this.canvas.height
    if(!w || !h)return
    const {effect,day}=this.snapshot().weather
    const t=now*.001
    ctx.clearRect(0,0,w,h)
    if(effect==='sun'||effect==='moon'){
      ctx.save()
      ctx.scale(w,h)
      const x=.68+.12*Math.sin(t*.22)
      const light=ctx.createRadialGradient(x,.14,.01,x,.14,.78)
      light.addColorStop(0,day?'#ffebaf99':'#c5deff73')
      light.addColorStop(1,'#ffe1bf00')
      ctx.fillStyle=light
      ctx.fillRect(0,0,1,1)
      ctx.transform(1,0,-.38,1,x,0)
      for(const shift of [-.12,0,.18]){
        const beam=ctx.createLinearGradient(shift,0,shift+.14,0)
        beam.addColorStop(0,'transparent')
        beam.addColorStop(.55,day?'#ffebc323':'#c8deff22')
        beam.addColorStop(1,'transparent')
        ctx.fillStyle=beam
        ctx.fillRect(shift,0,.14,1)
      }
      ctx.restore()
      return
    }
    if(['cloud','overcast','mist'].includes(effect)){
      for(let i=0;i<3;i++){
        const x=w*(.5+.65*Math.sin(t*.11+i*2))
        const y=h*(.16+i*.3)
        const haze=ctx.createRadialGradient(x,y,0,x,y,w*.53)
        haze.addColorStop(0,effect==='mist'?'#eef8ff68':effect==='overcast'?'#10213666':'#1c253d42')
        haze.addColorStop(1,'transparent')
        ctx.fillStyle=haze
        ctx.fillRect(0,0,w,h)
      }
      return
    }
    const snow=effect==='snow'
    ctx.fillStyle=effect==='storm'?'#06112640':day?'#effaff10':'#0c1b382a'
    ctx.fillRect(0,0,w,h)
    for(const {x,y,speed,radius} of this.drops){
      if(snow){
        ctx.fillStyle=radius>2?'#ffffffe0':'#ffffff90'
        ctx.beginPath()
        ctx.arc(x*w+10*Math.sin(t*speed+y*10),((y+t*.12*speed)%1)*h,radius*.73,0,Math.PI*2)
        ctx.fill()
      }else{
        if(effect!=='storm' && radius===4)continue
        const px=x*w, py=((y+t*speed)%1)*h
        ctx.strokeStyle='#d3edff76'
        ctx.lineWidth=radius*.38
        ctx.beginPath()
        ctx.moveTo(px,py)
        ctx.lineTo(px-3,py+13)
        ctx.stroke()
        if(radius===2){
          const age=(x+t*.38)%1
          ctx.strokeStyle='rgba(220,244,255,'+(.7*(1-age))+')'
          ctx.beginPath()
          ctx.ellipse(px,y*h+Math.max(0,age-.38)**2*90,2+Math.min(age,.25)*15,3+age*4,0,0,Math.PI*2)
          ctx.stroke()
        }
      }
    }
  }
}
