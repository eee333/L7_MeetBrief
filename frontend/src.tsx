import React,{useState,useEffect,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {AudioLines,Plus,Search,Settings,Monitor,Cloud,Upload,ShieldCheck,History,Download,Copy,Trash2,X,LoaderCircle,Link2,Sparkles,FileText,Video,Menu,ChevronDown} from 'lucide-react'
import './style.css'

const api='/api/meetings'
async function ask(url:string,opts?:RequestInit){
 const r=await fetch(url,opts)
 if(r.status===401&&url!='/api/login')window.dispatchEvent(new Event('login-required'))
 if(!r.ok) throw Error(r.status===413?'Файл слишком большой':(await r.json().catch(()=>({}))).detail||'Сервер не ответил. Проверьте историю и повторите попытку.')
 return r.json()
}
const done=(m:any)=>['Готово','Ошибка'].includes(m.status)
const date=(x:string)=>new Date(x).toLocaleString('ru',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})
function App(){
 const [locked,setLocked]=useState(false)
 const [error,setError]=useState('')
 useEffect(()=>{
   const lock=()=>setLocked(true)
   window.addEventListener('login-required',lock)
   return ()=>window.removeEventListener('login-required',lock)
 },[])
 if(!locked)return <Workspace/>
 return <section className="max-w-md"><article><h1>MeetBrief</h1>
 <form onSubmit={async e=>{
   e.preventDefault()
   const body=String(new FormData(e.currentTarget).get('password'))
   try{await ask('/api/login',{method:'POST',body});setError('');setLocked(false)}
   catch(err:any){setError(err.message)}
 }}>
 <input className="border rounded-lg my-5 px-3" name="password" autoComplete="current-password" type="password" placeholder="Пароль MeetBrief" required/>
 {error&&<p role="alert">{error}</p>}<button className="primary w-full">Войти</button>
 </form></article></section>
}
function Workspace(){
 const [list,L]=useState<any[]>([]),[id,I]=useState(0),[m,M]=useState<any>(),[cfg,C]=useState<any>({}),[settings,S]=useState<any>(),[q,Q]=useState(''),[cloud,D]=useState(false),[busy,B]=useState(''),[error,E]=useState(''),[drag,G]=useState(false),[link,U]=useState(''),[tab,T]=useState(false),[menu,H]=useState(false),[content,K]=useState('full'),[side,A]=useState(false),[copy,P]=useState(false)
 const input=useRef<HTMLInputElement>(null)
 const [progress,setProgress]=useState('')
 async function importVideo(){
   if(busy)return
   const token=crypto.randomUUID()
   let active=true
   const timer=cfg.hosted?undefined:setInterval(async()=>{
     try{
       const {size,total}=await ask('/api/imports/'+token)
       const mb=(n:number)=>(n/1048576).toFixed(1)
       if(active&&size)setProgress(mb(size)+(total?' из '+mb(total):'')+' МБ')
     }catch{}
   },1500)
   try{
     await run('/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:link.trim(),token})},cfg.hosted?'Скачивание и анализ видео…':'Скачивание видео с диска')
   }finally{active=false;clearInterval(timer);setProgress('')}
 }
 function open(n=0){I(n);if(n!==id)M(null);T(false);E('');H(false);A(false);U('');K('full')}
 useEffect(()=>{ask('/api/health').then(C).catch(e=>E(e.message))},[])
 useEffect(()=>{
 let active=true,t:number
 async function update(){
 try{
 const rows=await ask(api)
 if(!active)return
 L(rows)
 if(id){
 const data=await ask(api+'/'+id)
 if(active)M(data)
 }
 if(active&&rows.some((x:any)=>!done(x)))t=window.setTimeout(update,1500)
 }catch(e:any){if(active)E(e.message)}
 }
 update()
 return ()=>{active=false;clearTimeout(t)}
 },[id,busy])
 async function run(path:string,opts:RequestInit,label:string){
 if(busy)return
 B(label);E('')
 try{const data=await ask(api+path,opts);open(data.id||0)}catch(e:any){E(e.message)}finally{B('')}
 }
 async function upload(f?:File){
 if(!f||busy||!cfg.size)return
 if(!/\.(mp4|webm)$/i.test(f.name)||f.size>cfg.size*1048576)return E('Выберите MP4 или WebM в пределах лимита')
 if(cfg.hosted){
   const url='/api/uploads/'+crypto.randomUUID(),chunk=3*1024*1024
   B('Загрузка видео');E('')
   try{
     for(let start=0;start<f.size;start+=chunk){
       await ask(url+'/'+start/chunk,{method:'PUT',body:f.slice(start,start+chunk)})
       setProgress(Math.min(100,Math.floor(100*(start+chunk)/f.size))+'%')
     }
     B('Распознавание и анализ видео…');setProgress('')
     const result=await ask(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:f.name,size:f.size})})
     open(result.id)
   }catch(err:any){E(err.message);fetch(url,{method:'DELETE'}).catch(()=>{})}
   finally{B('');setProgress('')}
   return
 }
 const body=new FormData();body.append('file',f)
 run('/upload',{method:'POST',body},'Загрузка и проверка видео')
 }
 const s=m?.summary
 const transcript=tab||!s
 const url=api+'/'+id+'/export?content='
 return <div className="flex min-h-screen">
 {side&&<div className="fixed inset-0 bg-black/30 z-10" onClick={()=>A(false)}/>}
 <aside className={side?'show':''}>
 <div className="flex gap-3 items-center font-bold text-[23px] tracking-tight mb-8"><i><AudioLines size={24}/></i>MeetBrief</div>
 <button className="primary" onClick={()=>{open();D(false)}}><Plus/>Новая встреча</button>
 <h4>История встреч</h4>
 <label className="flex items-center gap-2 px-3"><Search/><input placeholder="Поиск встреч" value={q} onChange={e=>Q(e.target.value)}/></label>
 <div className="flex-1 overflow-auto mt-4">
 {!list.length&&<div className="text-center text-[#969eb6] mt-10 text-[13px]"><History className="mx-auto mb-3" size={26}/>Здесь появятся ваши<br/>встречи</div>}
 {list.filter(x=>x.title.toLowerCase().includes(q.toLowerCase())).map(x=><button key={x.id} className={'row '+(x.id===id?'selected':'')} onClick={()=>open(x.id)}><span className="truncate">{x.title}</span><small>{date(x.date)} · {x.status}</small></button>)}
 </div>
 <button className="justify-start border-t border-white/10 rounded-none pt-5" onClick={async()=>{S({});A(false);try{S(await ask('/api/settings'))}catch{S({state:'Сервер недоступен'})}}}><Settings/>Настройки</button>
 {cfg.hosted&&<button onClick={async()=>{await ask('/api/logout',{method:'POST'});location.reload()}}>Выйти</button>}
 </aside>
 <main className="flex-1 min-w-0">
 <header><button className="md:hidden" onClick={()=>A(true)}><Menu/></button><Video/> {id?'Встреча':'Новая встреча'}<span className="ml-auto text-xs flex items-center gap-2 font-normal"><b className="bg-emerald-500 rounded-full w-2 h-2"/>{cfg.hosted?'Облачный режим':'Локальный режим'}</span></header>
 <section>
 {error&&<p role="alert" className="bg-red-50 text-red-700 p-4 rounded-xl mb-5">{error}</p>}
 {busy||id&&!m?<article><LoaderCircle className="animate-spin mx-auto"/><center>{busy||'Загрузка'}<p>{progress}</p></center></article>:!id?<div className="text-center">
 <h1>Новая встреча</h1>
 <p className="mt-2 mb-8 text-base">Добавьте видеозапись, чтобы получить AI-конспект и расшифровку</p>
 <article>
 <nav><button className={!cloud?'active':''} onClick={()=>{D(false);E('')}}><Monitor/>С компьютера</button><button className={cloud?'active':''} onClick={()=>{D(true);E('')}}><Cloud/>Яндекс Диск и Google Диск</button></nav>
 {cloud?<form className="zone px-4" onSubmit={e=>{
   e.preventDefault()
   importVideo()
 }}>
 <Link2 size={34}/><h2>Публичная ссылка на видео</h2>
 <p className="mb-4">Вставьте ссылку на один файл, доступный для скачивания без входа в аккаунт.</p>
 <input required type="url" aria-label="Ссылка на видео" className="border rounded-lg max-w-md p-3 bg-white" placeholder="https://disk.yandex.ru/… или https://drive.google.com/…" value={link} onChange={e=>U(e.target.value)}/>
 <button className="primary">Импортировать</button></form>:
 <div className={'zone '+(drag?'drag':'')} onDragOver={e=>{e.preventDefault();G(true)}} onDragLeave={()=>G(false)} onDrop={e=>{e.preventDefault();G(false);upload(e.dataTransfer.files[0])}}>
 <div className="art"><Sparkles/><div>▶</div><Sparkles/></div>
 <h2>Перетащите видео сюда</h2><p>или выберите файл на компьютере</p>
 <button className="primary" onClick={()=>input.current?.click()}><Upload/>Выбрать файл</button>
 <input hidden type="file" ref={input} accept=".mp4,.webm" onChange={e=>{upload(e.target.files?.[0]);e.target.value=''}}/>
 </div>}
 <p className="mt-5 text-[13px]">MP4, WebM　 •　 до {cfg.size} МБ　 •　 до {cfg.seconds/60} мин</p>
 </article>
 <div className="flex justify-center gap-2 mt-6 text-[13px] text-slate-500"><ShieldCheck className="shrink-0" size={18}/><p>Аудио и расшифровка передаются в OpenAI для анализа.<br/>{cfg.hosted?'Видео временно загружается в облако. Результаты хранятся в PostgreSQL.':'Результаты хранятся только на этом компьютере.'}</p></div>
 </div>:<>
 <h1>{m.title}</h1><p className="my-4">{date(m.date)} · {Math.round(m.duration)} сек · {m.source} · {m.status}</p>
 {!done(m)?<LoaderCircle className="animate-spin"/>:<>
 <div className="flex flex-wrap gap-2 mb-4 relative">
 {m.transcript&&<><button onClick={async()=>{try{await navigator.clipboard.writeText(await (await fetch(url+(transcript?'transcript':'summary')+'&format=txt')).text());P(true);setTimeout(()=>P(false),1800)}catch{E('Нет доступа к буферу обмена')}}}><Copy/>{copy?'Скопировано':'Копировать'}</button>
 <button className="primary" onClick={()=>H(!menu)}><Download/>Скачать<ChevronDown/></button>
 {menu&&<article className="absolute top-full right-0 z-10"><select className="border p-2 mb-2" value={s?content:'transcript'} onChange={e=>K(e.target.value)}>{s&&<option value="full">Конспект и расшифровка</option>}{s&&<option value="summary">AI-конспект</option>}<option value="transcript">Расшифровка</option></select>{['md','txt','pdf'].map(f=><a className="block p-2 hover:bg-gray-100" key={f} onClick={()=>H(false)} href={url+(s?content:'transcript')+'&format='+f}>{f==='md'?'Markdown':f.toUpperCase()}</a>)}</article>}</>}
 <button aria-label="Удалить" className="ml-auto" onClick={()=>confirm('Удалить встречу?')&&run('/'+id,{method:'DELETE'},'Удаление')}><Trash2/></button></div>
 {m.error&&<p className="text-red-600 mb-4">{m.error}{m.transcript?<button onClick={()=>run('/'+id+'/retry',{method:'POST'},'Повтор анализа')}>Повторить анализ</button>:<button onClick={()=>open()}>Загрузить заново</button>}</p>}
 {m.transcript&&<article><nav><button disabled={!s} className={!transcript?'active':''} onClick={()=>T(false)}><Sparkles/>AI-конспект</button><button className={transcript?'active':''} onClick={()=>T(true)}><FileText/>Расшифровка</button></nav>
 {transcript?<div className="whitespace-pre-wrap">{m.transcript}</div>:['Краткое содержание','Ключевые темы','Принятые решения','Задачи и поручения','Открытые вопросы'].map((title,j)=>{
 const v=[s.overview,s.topics,s.decisions,s.tasks,s.questions][j]
 return <div key={title}><h2>{title}</h2>{!j?v:v.length?v.map((x:any,k:number)=><li key={k}>{j===3?x.description+' · '+(x.owner||'Ответственный не указан')+' · '+(x.deadline||'Срок не указан'):x}</li>):'Не зафиксировано'}</div>})}</article>}
 </>}</>}
 </section></main>
 {settings&&<div className="fixed inset-0 z-30 bg-slate-950/40 grid place-items-center p-4" onClick={()=>S(null)}><article className="w-full max-w-md" onClick={e=>e.stopPropagation()}><button className="float-right" onClick={()=>S(null)}><X/></button><h2>Настройки</h2>OpenAI · {settings.state||'Проверка…'}<p>Распознавание · {settings.speech}<br/>Анализ · {settings.model}<br/>{cfg.size} МБ · {cfg.seconds} сек</p><h2>База данных</h2>{settings.db}<p className="mt-4">{cfg.hosted?'Настройки задаются в Vercel.':'Для изменения параметров отредактируйте .env и перезапустите MeetBrief.'}</p></article></div>}
 </div>
}
createRoot(document.getElementById('root')!).render(<App/>)
