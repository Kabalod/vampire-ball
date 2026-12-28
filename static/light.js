// Живой свет поверх иллюстрации зала. Координаты в пикселях исходника 1536×1024.
// При замене static/hall.webp обновите свечи, окно и лучи.
const flames=[[34,287,1],[57,264,1],[78,290,1],[179,213,1],[201,188,1],[222,213,1],[323,223,.8],[337,210,.8],[352,223,.8],
 [387,283,.8],[402,270,.9],[426,298,.6],[556,288,.9],[632,300,.7],[647,281,.9],[662,300,.7],[873,300,.7],[887,298,.7],[904,281,.9],
 [973,302,.7],[987,284,.9],[1000,302,.7],[1143,283,.8],[1168,277,.9],[1205,223,.8],[1218,210,.8],[1232,223,.8],
 [1449,366,1.1],[1465,396,.8],[1465,287,1],[1487,264,1],[1509,287,1]]
// Тёплые пятна на блестящем полу под группами свечей
const pools=[[60,470,260],[330,440,170],[560,440,170],[770,450,200],[985,440,170],[1220,440,170],[1450,470,260]]
const beams=[[700,300,420,900],[850,300,700,980],[450,300,300,760],[1100,300,1010,800]]

function startLight(map){
 const canvas=document.createElement('canvas'),W=768,H=512
 canvas.width=W;canvas.height=H;canvas.className='light';canvas.setAttribute('aria-hidden','true');map.append(canvas)
 const c=canvas.getContext('2d'),still=matchMedia('(prefers-reduced-motion:reduce)').matches
 const glow=(r,g,b)=>{
  const s=document.createElement('canvas');s.width=s.height=128
  const x=s.getContext('2d'),q=x.createRadialGradient(64,64,0,64,64,64)
  q.addColorStop(0,`rgba(${r},${g},${b},1)`);q.addColorStop(.25,`rgba(${r},${g},${b},.42)`);q.addColorStop(.6,`rgba(${r},${g},${b},.1)`);q.addColorStop(1,`rgba(${r},${g},${b},0)`)
  x.fillStyle=q;x.fillRect(0,0,128,128);return s
 }
 const warm=glow(255,158,66),cold=glow(150,170,255),spark=glow(255,226,170)
 const put=(s,x,y,w,h,a)=>{c.globalAlpha=Math.max(0,Math.min(1,a));c.drawImage(s,x-w/2,y-h/2,w,h)}
 // Луч собирается из вложенных полос, поэтому у него мягкие края.
 const rays=document.createElement('canvas');rays.width=W;rays.height=H
 {
  const x=rays.getContext('2d');x.scale(.5,.5);x.globalCompositeOperation='lighter'
  for(const [tx,ty,bx,by] of beams){
   const q=x.createLinearGradient(0,ty-150,0,by);q.addColorStop(0,'rgba(150,170,255,0)');q.addColorStop(.3,'rgba(150,170,255,.018)');q.addColorStop(1,'rgba(150,170,255,0)')
   x.fillStyle=q
   for(let i=1;i<=9;i++){const a=8*i,b=17*i;x.beginPath();x.moveTo(tx-a,ty-150);x.lineTo(tx+a,ty-150);x.lineTo(bx+b,by);x.lineTo(bx-b,by);x.fill()}
  }
 }
 const seed=n=>Math.abs(Math.sin(n*127.1)*43758.5)%1
 const dust=Array.from({length:38},(_,i)=>({x:seed(i+1),y:seed(i+50),v:.004+seed(i+90)*.008,s:3+seed(i+130)*5,p:seed(i+170)*9}))
 function bat(x,y,size,wing){
  c.save();c.translate(x,y);c.scale(size,size);c.beginPath();c.moveTo(0,1)
  for(const k of [1,-1]){c.moveTo(0,1.4);c.quadraticCurveTo(3*k,-1-wing*3,8*k,-wing*5);c.quadraticCurveTo(6*k,1-wing,4.5*k,1.2-wing);c.quadraticCurveTo(2.5*k,1,0,2.6)}
  c.fill();c.beginPath();c.ellipse(0,.8,1.1,2,0,0,7);c.fill();c.restore()
 }
 let last=0
 function draw(ms){
  if(!canvas.isConnected)return
  if(!still)requestAnimationFrame(draw)
  if(ms-last<40)return // 25 кадров в секунду достаточно и берегут батарею
  last=ms
  const t=still?3:ms/1000
  c.globalCompositeOperation='source-over';c.clearRect(0,0,W,H)
  // Летучие мыши пролетают мимо луны раз в 24 секунды
  const fly=(t%24)/9
  if(fly<1){
   c.save();c.beginPath();c.rect(316,38,138,112);c.clip();c.globalAlpha=.9;c.fillStyle='#120b22'
   for(let i=0;i<5;i++)bat(300+fly*190-i*13+Math.sin(i*9)*6,96-fly*44+Math.sin(t*1.7+i*2)*5+i%3*8,.62+i%2*.22,Math.sin(t*15+i*1.7))
   c.restore()
  }
  c.globalCompositeOperation='lighter'
  put(cold,411,52,170,170,.24+Math.sin(t*.5)*.05)
  c.globalAlpha=.8+Math.sin(t*.35)*.2;c.drawImage(rays,0,0)
  flames.forEach(([x,y,s],i)=>{
   const f=.78+.13*Math.sin(t*7.3+i*2.1)+.09*Math.sin(t*12.7+i*4.7)+.06*Math.sin(t*2.1+i)
   put(warm,x/2,y/2,64*s,64*s,.36*f);put(spark,x/2,y/2-1,11*s,17*s*(.8+.3*f),.85*f)
  })
  pools.forEach(([x,y,w],i)=>put(warm,x/2,y/2,w/2*1.5,w/2*.62,.17+.04*Math.sin(t*3.1+i*2)+.025*Math.sin(t*7.7+i)))
  for(const d of dust){
   const y=1-((d.y+t*d.v)%1),x=d.x+Math.sin(t*.25+d.p)*.02
   put(spark,x*W,(.22+y*.72)*H,d.s,d.s,Math.sin(y*Math.PI)*(.32+.22*Math.sin(t*1.3+d.p)))
  }
 }
 requestAnimationFrame(draw)
}
