/// <reference types="vite/client" />
import initSqlJs, {Database} from 'sql.js'
import sqliteURL from 'sql.js/dist/sql-wasm-browser.wasm?url'
import {get,set} from 'idb-keyval'

const key='meetbrief.sqlite'
const sqlite=initSqlJs({locateFile:()=>sqliteURL})
const schema='CREATE TABLE IF NOT EXISTS meetings(id INTEGER PRIMARY KEY AUTOINCREMENT,digest TEXT UNIQUE NOT NULL,record TEXT NOT NULL)'
export const exclusive=<T>(action:()=>Promise<T>)=>navigator.locks.request('meetbrief-job',action)

async function access<T>(fn:(db:Database)=>T,write=false){
 return navigator.locks.request(key,async()=>{
   const SQL=await sqlite
   const db=new SQL.Database(await get<Uint8Array>(key))
   try{
     db.run(schema)
     const result=fn(db)
     if(write)await set(key,db.export())
     return result
   }finally{db.close()}
 })
}

function records(db:Database){
 return (db.exec('SELECT id,record FROM meetings ORDER BY id DESC')[0]?.values||[])
   .map(([id,text])=>({...JSON.parse(String(text)),id}))
}
export const list=()=>access(records)
export const remove=(id:number)=>access(db=>{db.run('DELETE FROM meetings WHERE id=?',[id])},true)
export const save=(meeting:any)=>access(db=>{
 db.run('INSERT INTO meetings(digest,record) VALUES (?,?) ON CONFLICT(digest) DO UPDATE SET record=excluded.record',
        [meeting.digest,JSON.stringify(meeting)])
 return Number(db.exec('SELECT id FROM meetings WHERE digest=?',[meeting.digest])[0].values[0][0])
},true)

export function download(blob:Blob,name:string){
 const anchor=document.createElement('a')
 anchor.href=URL.createObjectURL(blob)
 anchor.download=name
 anchor.click()
 setTimeout(()=>URL.revokeObjectURL(anchor.href),30000)
}
export async function backup(){
 const bytes=await access(db=>db.export())
 download(new Blob([new Uint8Array(bytes)]),'MeetBrief-'+new Date().toISOString().slice(0,10)+'.sqlite')
}

export async function restore(file:File){
 const SQL=await sqlite
 const source=new SQL.Database(new Uint8Array(await file.arrayBuffer()))
 try{
   source.run('PRAGMA trusted_schema=OFF; PRAGMA query_only=ON')
   const rows=records(source)
   for(const m of rows){
     if(!/^[a-f0-9]{64}$/.test(m.digest)||typeof m.title!=='string'||typeof m.transcript!=='string'||
        !['Ошибка','Готово'].includes(m.status)||!Number.isFinite(m.duration)||
        (m.summary&&(!['questions','tasks','decisions','topics'].every(k=>Array.isArray(m.summary[k]))||
        typeof m.summary.overview!=='string')))throw Error('Файл повреждён.')
   }
   await exclusive(()=>access(db=>{
     for(const m of rows.reverse())db.run('INSERT OR IGNORE INTO meetings(digest,record) VALUES (?,?)',[m.digest,JSON.stringify(m)])
   },true))
 }finally{source.close()}
}
