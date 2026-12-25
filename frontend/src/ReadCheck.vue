<script setup lang="ts">
import {onBeforeUnmount,ref} from 'vue'
import {matchReading} from './reading'
const props=defineProps<{text:string,accent:string}>()
const phrases=props.text.split(/[.!?。！？\n]+/).map(x=>x.trim()).filter(x=>/^[A-Za-z’',;: -]+$/.test(x)&&/[A-Za-z]/.test(x))
const target=ref(phrases[0]),listening=ref(false),note=ref(''),score=ref<number|null>(null)
type Recognizer={
 processLocally:boolean,lang:string,start:()=>void,abort:()=>void,
 onresult:(e:{results:{0:{0:{transcript:string}}}})=>void,
 onerror:()=>void,onend:()=>void
}
type Engine={new():Recognizer,available?:(options:{langs:string[],processLocally:boolean})=>Promise<string>}
const browser=window as Window & {SpeechRecognition?:Engine,webkitSpeechRecognition?:Engine}
const Engine=browser.SpeechRecognition??browser.webkitSpeechRecognition
let active:Recognizer|undefined,timer:number|undefined
const unavailable='当前设备未提供该口音的离线识别，请使用录音试听。'
function stop(){
 const rec=active
 active=undefined;listening.value=false;clearTimeout(timer)
 rec?.abort()
}
onBeforeUnmount(stop)
async function start(){
 score.value=null;note.value=''
 if(!Engine?.available){note.value=unavailable;return}
 try{
  const rec=new Engine()
  if(!('processLocally' in rec)){note.value=unavailable;return}
  rec.processLocally=true;rec.lang=props.accent
  active=rec;listening.value=true
  const state=await Engine.available({langs:[props.accent],processLocally:true})
  if(active!==rec)return
  if(state!=='available'||rec.processLocally!==true){note.value=unavailable;stop();return}
  rec.onresult=e=>{
   if(active!==rec)return
   score.value=matchReading(target.value,e.results[0][0].transcript)
   note.value=score.value===null?'没有识别到英文，请再试一次。':score.value===100?'单词和顺序一致，再注意重音和停顿。':'放慢语速，再听一遍，留意漏读或多读的词。'
   stop()
  }
  rec.onerror=()=>{if(active===rec){note.value='识别失败，请检查麦克风权限和离线语言包。';stop()}}
  rec.onend=()=>{if(active===rec){note.value='未识别到完整语句，请重试。';stop()}}
  rec.start()
  timer=window.setTimeout(()=>{note.value='练习超时，请重试。';stop()},30000)
 }catch{if(listening.value){note.value=unavailable;stop()}}
}
</script>
<template>
<div v-if="phrases.length" class="check-reading">
 <b>短句跟读 · 设备离线识别</b>
 <select aria-label="跟读短句" v-model="target" :disabled="listening" @change="score=null;note=''">
  <option v-for="(phrase,i) in phrases" :key="i">{{phrase}}</option>
 </select>
 <p>{{target}}</p>
 <button v-if="listening" @click="stop">停止评测</button>
 <button v-else @click="start">开始跟读评测</button>
 <div role="status"><strong v-if="score!==null">文本匹配度 {{score}}%　</strong>{{note}}</div>
 <small>只比较识别出的单词和顺序，不评判口音，不上传录音，不计入成绩。</small>
</div>
</template>
<style scoped>
.check-reading{margin-top:16px;padding:16px;background:#eef8f5;border-radius:14px;min-width:0}
b{font-size:16px}select{max-width:100%}button{margin-bottom:10px}small{display:block;margin-top:8px}
</style>
