<script setup lang="ts">
import {computed,onUnmounted,ref} from 'vue'
const props=defineProps<{mode?:'idle'|'talk'|'listen'|'think'|'success'}>()
const lines=['Hi! 今天一起学英语吧！','先听一遍，再跟着读。','慢慢来，一次读一句。','Give me five! 击个掌！']
const index=ref(-1),wave=ref(false)
let timer:number
const interactive=computed(()=>!props.mode||props.mode==='idle')
function greet(){
 if(!interactive.value)return
 index.value=(index.value+1)%lines.length
 wave.value=true
 clearTimeout(timer)
 timer=window.setTimeout(()=>wave.value=false,2700)
}
onUnmounted(()=>clearTimeout(timer))
</script>
<template>
<div class="buddy" :class="[mode,{wave:wave&&interactive}]">
 <button type="button" :disabled="!interactive" aria-label="和小禾打招呼" @click="greet">
  <svg viewBox="0 0 144 132" aria-hidden="true">
   <ellipse cx="71" cy="121" rx="51" ry="6" fill="#0e4431" opacity=".13"/>
   <g class="tail">
    <path d="M87 114Q114 119 110 96Q104 70 138 65Q127 82 136 94Q144 130 87 114" fill="#f28a29"/>
    <path d="M109 86Q114 68 138 65Q129 77 133 89L124 83L122 90L115 84Z" fill="#fff2d5"/>
   </g>
   <g fill="#da6821"><ellipse cx="51" cy="116" rx="14" ry="7"/><ellipse cx="88" cy="116" rx="14" ry="7"/></g>
   <path d="M38 109Q38 73 69 73Q103 73 102 109Q70 125 38 109" fill="#f58b26"/>
   <ellipse cx="70" cy="99" rx="21" ry="17" fill="#ffefd2"/>
   <g class="head">
    <g class="ears" fill="#fa8a2a">
     <path d="M25 53Q12 -23 58 32L110 53Q127 -23 81 32Z"/>
     <path fill="#743e31" d="M28 44Q21 9 46 32ZM109 44Q116 9 92 32Z"/>
    </g>
    <path d="M20 60C20 3 118 3 118 60" stroke="#18846a" stroke-width="10" fill="none"/>
    <path d="M20 65C20 10 113 7 118 65Q106 91 69 91Q33 91 20 65" fill="#ff982e"/>
    <path d="M19 59Q49 51 69 71Q91 50 119 59Q109 90 69 91Q31 90 19 59" fill="#fff5e2"/>
    <g class="eyes" fill="#392922">
     <ellipse cx="48" cy="55" rx="5" ry="7"/><ellipse cx="90" cy="55" rx="5" ry="7"/>
     <g fill="white"><circle cx="49" cy="52" r="1.8"/><circle cx="91" cy="52" r="1.8"/></g>
    </g>
    <g fill="#ffb49a"><ellipse cx="39" cy="67" rx="8" ry="4"/><ellipse cx="99" cy="67" rx="8" ry="4"/></g>
    <path d="M63 63Q69 59 75 63Q69 74 63 63" fill="#352523"/>
    <path class="mouth" d="M61 71Q69 75 77 71Q69 84 61 71" fill="#76372f"/>
    <g fill="#8ce0bf" stroke="#10755e" stroke-width="3">
     <rect x="10" y="44" width="17" height="32" rx="8"/><rect x="111" y="44" width="17" height="32" rx="8"/>
    </g>
   </g>
   <path d="M36 87Q50 85 69 93Q87 85 102 87V114Q85 113 69 120Q50 113 36 114Z" fill="#0c8461" stroke="#07654e" stroke-width="3"/>
   <path d="M69 95V116M43 94L61 98M43 100L56 103" stroke="#a7ebcc" stroke-width="2"/>
   <ellipse cx="99" cy="102" rx="9" ry="7" fill="#ffac49"/>
   <g class="paw"><ellipse cx="36" cy="102" rx="10" ry="9" fill="#ffad4a"/><path d="M33 98v4m5-4v4" stroke="#db7528" stroke-width="2" stroke-linecap="round"/></g>
   <path v-if="mode==='success'||wave" class="spark" fill="#ffc02e" d="M13 12L16 21L25 24L16 27L13 36L10 27L1 24L10 21ZM130 8l3 7 7 3-7 3-3 7-3-7-7-3 7-3Z"/>
   <g v-if="mode==='think'" fill="#09865c"><circle v-for="i in 3" :key="i" :cx="49+i*10" cy="9" r="3" :style="{animationDelay:i*.16+'s'}"/></g>
  </svg>
 </button>
 <span role="status">{{mode==='success'?'提交成功，给你一个击掌！':interactive&&wave?lines[index]:''}}</span>
</div>
</template>
<style scoped>
.buddy{display:flex;gap:10px;align-items:center;max-width:100%;width:fit-content}
.buddy button{border:0;background:none;display:block;padding:0;flex:none;width:94px;max-width:100%;margin:0;opacity:1;filter:none}
.buddy button:disabled{cursor:default}
.buddy svg{display:block;width:100%;height:auto;overflow:visible}
span:not(:empty){background:#fff9e4;color:#664219;border-radius:16px;padding:10px 14px;font-weight:600;font-size:14px;line-height:1.5;box-shadow:0 3px 14px #52380912}
.eyes,.mouth,.spark{transform-box:fill-box;transform-origin:center}
.head{transform-origin:69px 84px}.paw{transform-origin:40px 109px}.tail{transform-origin:91px 114px}
@media(prefers-reduced-motion:no-preference){
 .eyes{animation:blink 4.6s infinite}
 .tail{animation:wag 2.5s ease-in-out infinite alternate}
 .wave .paw,.success .paw{animation:wave .42s ease-in-out 5 alternate}
 .wave .head,.listen .head{transform:rotate(-9deg);transition:transform .28s}
 .talk .mouth{animation:chat .22s ease-in-out infinite alternate}
 .talk .head,.listen .ears,.think circle{animation:nod .48s ease-in-out infinite alternate}
 .success .spark,.wave .spark{animation:pop .65s 3}
 @keyframes blink{0%,91%,96%,100%{transform:scaleY(1)}94%{transform:scaleY(.06)}}
 @keyframes wag{to{transform:rotate(-13deg)}}
 @keyframes wave{from{transform:translate(-16px,-17px) rotate(-18deg)}to{transform:translate(-19px,-25px) rotate(23deg)}}
 @keyframes chat{from{transform:scaleY(.25)}to{transform:scaleY(1.7)}}
 @keyframes nod{to{transform:translateY(-3px)}}
 @keyframes pop{50%{transform:scale(1.18)}}
}
</style>
