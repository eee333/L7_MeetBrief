/// <reference types="vite/client" />
import {FFmpeg,FFFSType} from '@ffmpeg/ffmpeg'
import coreURL from '@ffmpeg/core?url'
import wasmURL from '@ffmpeg/core/wasm?url'
import {createSHA256} from 'hash-wasm'

export async function digest(file:File){
 const hash=await createSHA256()
 for(let i=0;i<file.size;i+=4194304){
   hash.update(new Uint8Array(await file.slice(i,i+4194304).arrayBuffer()))
 }
 return hash.digest('hex')
}

export async function extract(file:File,minimum:number,maximum:number){
 const ff=new FFmpeg()
 let duration=0,video=false
 ff.on('log',({message})=>{
   const match=message.match(/Duration: (\d+):(\d+):([\d.]+)/)
   if(match)duration=Number(match[1])*3600+Number(match[2])*60+Number(match[3])
   if(message.includes('Video:'))video=true
 })
 const header=new TextDecoder().decode(await file.slice(0,4096).arrayBuffer())
 const format=header.slice(4,8)==='ftyp'?'mov':header.includes('webm')?'matroska':''
 if(!format)throw Error('Поддерживаются только MP4 и WebM.')
 try{
   await ff.load({coreURL:new URL(coreURL,location.origin).href,wasmURL:new URL(wasmURL,location.origin).href})
   await ff.createDir('/media')
   await ff.mount(FFFSType.WORKERFS,{blobs:[{name:'video',data:file}]},'/media')
   const args=['-f',format,'-i','/media/video']
   const status=await ff.exec([...args,'-map','0:a:0','-vn','-t',String(maximum+1),'-ac','1','-ar','16000','-b:a','48k','audio.mp3'])
   if(status||!video)throw Error('Проверьте формат видео и наличие звука.')
   if(!duration){
     ff.on('log',({message})=>{
       const m=message.match(/time=(\d+):(\d+):([\d.]+)/)
       if(m)duration=Math.max(duration,+m[1]*3600 + +m[2]*60 + +m[3])
     })
     await ff.exec([...args,'-t',String(maximum+1),'-c','copy','-f','null','-'])
   }
   if(duration<minimum||duration>maximum)throw Error('Допустимая длительность от '+minimum+' до '+maximum+' сек.')
   const bytes=await ff.readFile('audio.mp3') as Uint8Array
   const body=new FormData()
   body.append('file',new Blob([new Uint8Array(bytes)],{type:'audio/mpeg'}),'audio.mp3')
   return {duration,body}
 }finally{ff.terminate()}
}
