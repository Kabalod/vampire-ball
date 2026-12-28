const $=s=>document.querySelector(s), stage=$('#stage'), modal=$('#modal')
const options={race:['Раса','Вампир','Лунный эльф','Человек'],hair:['Причёска','Тёмные волны','Серебряное каре','Медный вихор'],outfit:['Наряд','Алое платье','Синий фрак','Чёрный костюм'],shoes:['Обувь','Сапоги','Туфли','Ботильоны']}
let me,isHost=false,guests=[],offset=0,timer,frame,follow=true
const escapeText=t=>{let n=document.createElement('span');n.textContent=t;return n.innerHTML}
async function api(url,data){
 const r=await fetch('/api/'+url,data?{method:'POST',body:data,headers:{'X-Ball':'1'}}:{})
 if(!r.ok)throw Error(r.status===413?'Файлы должны занимать до 40 МБ':r.headers.get('content-type')?.startsWith('text/html')?'Доступ закрыт. Обновите страницу.':await r.text())
 return data?null:r.json()
}
function submit(handler){
 const f=$('form')
 f.onsubmit=async e=>{
  e.preventDefault()
  const b=f.querySelector('.primary');b.disabled=true
  try{await handler(f,new FormData(f))}catch(err){f.querySelector('.error').textContent=err.message}finally{b.disabled=false}
 }
}
function login(register=true){
 stage.innerHTML=`<form><em>Приглашение　 /　18+</em><h1>Алый бал</h1>
 <div id="credentials"><div class="sub">${register?'Выберите имя, которое увидят гости.':'С возвращением в лунный зал.'}</div>
 <label>Имя<input name="name" required minlength="2" maxlength="24" autocomplete="username"></label>
 <label>Пароль<input name="password" type="password" required minlength="8" maxlength="128" placeholder="От 8 символов" autocomplete="${register?'new':'current'}-password"></label>
 <label><input name="adult" type="checkbox" required> Мне исполнилось 18 лет</label></div>
 <div id="invitation" hidden><label>Код приглашения<input name="code" disabled required autocomplete="off"></label></div>
 <p class="error" role="alert"></p><button class="primary">Продолжить　→</button>
 <button type="button" class="link">${register?'Уже есть персонаж? Войти':'Впервые на балу? Регистрация'}</button></form>`
 let step=1
 $('.link').onclick=()=>login(step===1?!register:register)
 submit(async(f,d)=>{
  if(step===1){
   step=2;$('#credentials').hidden=true;$('#invitation').hidden=false
   f.elements.code.disabled=false;f.elements.code.focus()
   $('.primary').textContent=register?'Создать аккаунт':'Войти в зал';$('.link').textContent='Назад';return
  }
  d.set('mode',register?'new':'login');await api('enter',d);await load()
 })
}
function doll({race,hair,outfit,shoes}){
 const skin=['#f1d0ca','#ccb5e5','#ba785c'][race], locks=['#321c30','#d8ccdc','#a83c25'][hair],cloth=['#a61c45','#24356a','#282434'][outfit], boot=['#2e1728','#cd9451','#692143'][shoes]
 return `<svg viewBox="0 0 100 156" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
 <ellipse cx="50" cy="147" rx="33" ry="5" fill="#160c1999"/>
 <g stroke="#281528" stroke-width="1.5" stroke-linejoin="round">
 <path fill="${locks}" d="M25 42Q12 4 49 5T75 42L${hair==0?'84 95Q45 80 14 95':'75 55L22 55'}Z"/>
 <path fill="#481635" d="M32 56L12 42Q25 88 8 130L48 119L92 130Q75 88 88 42L68 56Z"/>
 ${[0,1].map(i=>`<g transform="translate(${i?54:31} 0)"><g class="leg leg${i+1}"><rect y="98" width="15" height="44" rx="5" fill="#241b32"/><path fill="${boot}" d="M0 141V${[117,137,129][shoes]}H15V140Q25 148 15 148H0Z"/></g></g>`).join('')}
 <path fill="${cloth}" d="M31 55H69L64 84${outfit==0?'Q86 107 89 128Q50 141 11 128Q14 107 36 84':'L76 112L50 102L24 112L36 84'}Z"/>
 <path fill="#fff0d4" d="M36 55L50 81L64 55Z"/><path fill="#e1ae65" d="M35 83L50 87L65 83V89L50 94L35 89Z"/>
 <path fill="#da3751" stroke="#f8c46e" d="M50 59l5 6-5 7-5-7Z"/>
 <path stroke="#e9b367" fill="none" d="M30 62L42 82L29 108M70 62L58 82L71 108"/>
 ${[0,1].map(i=>`<g transform="${i?'':'translate(100 0) scale(-1 1)'}"><g class="${i?'arm':''}"><circle cx="77" cy="96" r="6" fill="${skin}"/>${i?'<text class="treat" x="68" y="115" font-size="18" stroke="none" transform="rotate(-85 77 103)"></text>':''}<path fill="${cloth}" d="M62 64Q68 46 77 65L84 91L70 93Z"/><path stroke="#ffcd84" d="M70 89L82 87"/></g></g>`).join('')}
 ${race==1?'<path fill="#cab7dd" d="M32 32L9 24L28 46H72L91 24L68 32Z"/>':''}
 <rect x="26" y="12" width="48" height="47" rx="22" fill="${skin}"/>
 <path fill="${locks}" d="${['M23 39Q13 1 51 4Q81 5 76 41Q61 35 55 18Q44 32 23 39Z','M21 50V26Q23 3 50 4T79 26V50L70 44V28L33 27V45Z','M25 36L16 15L33 18L29 3L49 10L63 2L60 9Q85 12 73 36L59 20Q48 31 25 36Z'][hair]}"/>
 <path d="M33 35L43 36M57 36L67 35" stroke-width="2"/>
 <g fill="${['#d01b42','#449686','#62371d'][race]}"><ellipse cx="39" cy="40" rx="3" ry="4"/><ellipse cx="61" cy="40" rx="3" ry="4"/></g>
 <path fill="#76253c" d="M44 48Q50 51 56 48Q50 55 44 48Z"/>
 ${race==0?'<path fill="white" stroke="none" d="M45 49h4l-2 5ZM51 49h4l-2 5Z"/>':''}
 <circle cx="73" cy="47" r="2.6" fill="#fac76a"/></g></svg>`
}
function editor(){
 stage.innerHTML=`<form class="editor"><em>01　 /　Образ</em><h2>Кто вы этой ночью?</h2>
 <div class="look"><div class="portrait"></div><div>${Object.entries(options).map(([k,[name,...list]])=>`<label>${name}<select name="${k}">${list.map((v,i)=>`<option value="${i}">${v}</option>`).join('')}</select></label>`).join('')}</div></div>
 <em>02　 /　Анкета</em><label>О себе<textarea rows="3" required maxlength="1000" name="bio" placeholder="Как с вами познакомиться?"></textarea></label>
 <label>Анкета в Telegram · необязательно<input name="link" type="url" placeholder="https://t.me/…"></label>
 <label>До 10 фото · JPEG, PNG или WebP<input type="file" name="photos" multiple accept="image/jpeg,image/png,image/webp"></label>
 <small>Тестовая версия. Используйте вымышленные данные. Герой останется в зале после выхода. Образ пока нельзя изменить. Анкету и фото можно удалить в любой момент в разделе «Мои данные».</small>
 <label><input type="checkbox" name="share" required> Разрешаю гостям видеть мою анкету и фото</label><p class="error" role="alert"></p><button class="primary">Войти в лунный зал</button></form>`
 const draw=()=>$('.portrait').innerHTML=doll(Object.fromEntries(new FormData($('form'))))
 draw();$('form').onchange=draw
 submit(async(f,d)=>{
  if(f.elements.photos.files.length>10)throw Error('Можно выбрать до 10 фото')
  await api('hero',d);await load()
 })
}
function openDialog(html){
 modal.innerHTML='<button id="close" aria-label="Закрыть">×</button>'+html
 $('#close').onclick=()=>modal.close()
 if(!modal.open)modal.showModal()
}
async function show(id){
 try{
  const p=await api('hero/'+id),own=id===me,hero=guests.find(x=>x.id===id)
  openDialog(`${hero?'<em>'+options.race[1+hero.race]+'</em>':''}<h2>${escapeText(p.name)}</h2><p>${escapeText(p.bio)}</p>${p.link?'<a rel="noopener noreferrer" target="_blank" href="'+p.link+'">Анкета в Telegram ↗</a>':''}${p.photos.map(n=>'<div class="photo"><img alt="Фото гостя" src="/api/photo/'+n+'">'+(own?'<button class="danger" data-photo="'+n+'">Удалить фото</button>':'')+'</div>').join('')}${own?'':'<div class="actions"><button id="report">Пожаловаться</button></div>'}`)
  modal.querySelectorAll('[data-photo]').forEach(b=>b.onclick=()=>{
   if(confirm('Удалить это фото? Вернуть его будет нельзя.'))act('photo/'+b.dataset.photo+'/delete',{},()=>show(id))
  })
  if(!own)$('#report').onclick=()=>complain(id,p.name)
 }catch{openDialog('<p>Анкета недоступна</p>')}
}
// Отправляет действие из окна и показывает ошибку там же.
async function act(url,fields,done){
 const data=new FormData()
 for(const [k,v] of Object.entries(fields))data.set(k,v)
 try{await api(url,data);await done()}catch(err){openDialog('<p role="alert">'+escapeText(err.message)+'</p>')}
}
function complain(id,name){
 openDialog(`<h2>Жалоба</h2><p>Её увидит только ведущий. ${escapeText(name)} о ней не узнает.</p><label>Что случилось<textarea id="reason" rows="4" maxlength="500"></textarea></label><button class="primary" id="send">Отправить ведущему</button>`)
 $('#send').onclick=()=>{
  const reason=$('#reason').value.trim()
  if(!reason)return $('#reason').focus()
  act('report/'+id,{reason},()=>openDialog('<h2>Отправлено</h2><p>Ведущий увидит жалобу в своём разделе.</p>'))
 }
}
function cabinet(ended=false){
 const hero=guests.some(g=>g.id===me)
 openDialog(`<h2>Мои данные</h2><p>На сервере хранятся имя, пароль в виде хеша, образ, анкета и фото.</p>
 <div class="actions">${hero&&!ended?'<button id="own">Моя анкета и фото</button>':''}${isHost?'':'<button class="danger" id="forget">Удалить всё и выйти</button>'}</div>`)
 if($('#own'))$('#own').onclick=()=>show(me)
 if($('#forget'))$('#forget').onclick=()=>{
  if(confirm('Удалить аккаунт, анкету и все фото? Вернуть их будет нельзя.'))act('forget',{},()=>location.reload())
 }
}
async function panel(){
 try{
  const d=await api('host/overview')
  openDialog(`<h2>Ведущий</h2><h3>Жалобы · ${d.reports.length}</h3>${d.reports.map(r=>`<div class="row"><span><b>${escapeText(r.target_name)}</b>: ${escapeText(r.reason)}<br><small>от ${escapeText(r.author_name)}</small></span><button data-resolve="${r.id}">Закрыть</button></div>`).join('')||'<small>Жалоб нет</small>'}
  <h3>Гости · ${d.guests.length}</h3>${d.guests.map(g=>`<div class="row"><span>${escapeText(g.name)}<br><small>${g.host?'ведущий':g.blocked?'вход закрыт':g.hero?'в зале':'без персонажа'}</small></span>${g.host?'':`<button data-block="${g.id}" data-value="${g.blocked?0:1}">${g.blocked?'Впустить':'Закрыть вход'}</button>`}</div>`).join('')}
  <div class="actions">${d.ended?'<small>Бал завершён. Анкеты и фото гостям не показываются.</small>':'<button class="danger" id="finish">Завершить бал</button>'}</div>`)
  const refresh=async()=>{await load();await panel()}
  modal.querySelectorAll('[data-resolve]').forEach(b=>b.onclick=()=>act('host/resolve/'+b.dataset.resolve,{},refresh))
  modal.querySelectorAll('[data-block]').forEach(b=>b.onclick=()=>act('host/block/'+b.dataset.block,{blocked:b.dataset.value},refresh))
  if($('#finish'))$('#finish').onclick=()=>{
   if(confirm('Завершить бал для всех? Открыть зал снова из игры нельзя.'))act('host/finish',{},refresh)
  }
 }catch{openDialog('<p>Раздел ведущего недоступен</p>')}
}
function hall(){
 document.body.className='play'
 stage.innerHTML='<div class="bar"><button id="follow">Найти себя</button><small>Нажмите на героя</small><button id="list"></button></div><div class="scroll"><div class="map"></div></div>'
 $('#list').onclick=()=>{
  openDialog('<h2>Гости бала</h2>'+guests.map(g=>'<button class="roster" data-id="'+g.id+'">'+escapeText(g.name)+'</button>').join(''))
  modal.querySelectorAll('.roster').forEach(b=>b.onclick=()=>show(+b.dataset.id))
 }
 startLight($('.map'))
 const s=$('.scroll')
 s.addEventListener('pointerdown',()=>follow=false)
 s.addEventListener('wheel',()=>follow=false)
 $('#follow').onclick=()=>follow=true
 animate()
}
// Маршрут определяется только временем сервера и номером героя.
function point(id,n){
 const rand=k=>Math.abs(Math.sin(id*72+n*11+k)*4519)%1
 if(n%6===1)return [21,54+rand(2)*10,'🍇']
 if(n%6===4)return [79,54+rand(2)*10,'🍷']
 return [24+rand(1)*52,56+rand(2)*34,'']
}
function animate(){
 const t=Date.now()/1000+offset
 for(const g of guests){
  const z=(t+g.id*17.39)/11,n=Math.floor(z),k=Math.min(1,(z-n)*1.6)
  const [a,b]=point(g.id,n),[x,y,icon]=point(g.id,n+1)
  const el=g.el,h=b+(y-b)*k,action=k===1?icon:''
  const position=(a+(x-a)*k)/100
  if(g.id===me&&follow){
   const scroll=$('.scroll')
   scroll.scrollLeft=position*scroll.scrollWidth-scroll.clientWidth/2
  }
  el.style.left=position*100+'%';el.style.top=h+'%';el.style.zIndex=Math.round(h*100)
  el.style.width=(6+h*.04)+'%'
  if(el.dataset.state!==(k<1?'walk':action)){
   el.dataset.state=k<1?'walk':action
   el.classList.toggle('walk',k<1);el.classList.toggle('sip',!!action)
   el.querySelector('.treat').textContent=action;el.querySelector('span').textContent=g.name
  }
 }
 frame=requestAnimationFrame(animate)
}
async function load(){
 clearTimeout(timer)
 const data=await api('state')
 me=data.uid;isHost=!!data.host
 $('#exit').hidden=$('#mine').hidden=!me
 $('#host').hidden=!isHost
 $('#host').textContent='Ведущий'+(data.reports?' · '+data.reports:'')
 if(!me||data.ended){
  cancelAnimationFrame(frame);if(modal.open)modal.close();guests=[]
  document.body.className=''
  if(data.ended){
   stage.innerHTML='<section class="panel"><em>mi scusi</em><h2>Бал завершён</h2><p>Спасибо за эту ночь.</p>'+(me?'':'<button class="link" id="back">Войти, чтобы удалить свои данные</button>')+'</section>'
   if($('#back'))$('#back').onclick=()=>login(false)
   return
  }
  return login()
 }
 if(!data.heroes.some(g=>g.id===me))return editor()
 offset=data.clock-Date.now()/1000
 if(!$('.map'))hall()
 guests=guests.filter(g=>data.heroes.some(h=>h.id===g.id)||g.el.remove())
 for(const g of data.heroes){
  if(guests.some(h=>h.id===g.id))continue
  const el=document.createElement('button')
  el.className='avatar'+(g.id===me?' mine':'')
  el.innerHTML=doll(g)+'<span></span>';el.onclick=()=>show(g.id)
  el.setAttribute('aria-label',g.name);$('.map').append(el)
  guests.push({...g,el})
 }
 $('#list').textContent='Гости · '+guests.length
 timer=setTimeout(poll,5000)
}
// Короткий обрыв связи на телефоне не выбрасывает из зала.
function poll(){load().catch(()=>{timer=setTimeout(poll,5000)})}
$('#exit').onclick=async()=>{await api('exit',new FormData());location.reload()}
$('#mine').onclick=()=>cabinet(!$('.map'))
$('#host').onclick=()=>panel()
load().catch(()=>stage.textContent='Не удалось подключиться к залу. Обновите страницу.')
