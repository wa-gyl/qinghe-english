<script setup lang="ts">
import {onMounted,ref} from 'vue'
import {AudioLines} from 'lucide-vue-next'
const props=defineProps<{api:(path:string,body?:object,method?:string)=>Promise<any>}>()
const form=ref({region:'',key:'',enabled:false}),saved=ref(false),dirty=ref(false),busy=ref(false),note=ref(''),failed=ref(false)
async function run(action:'read'|'save'|'test'){
 busy.value=true;note.value='';failed.value=false
 try{
  if(action==='test'){
   await props.api('admin/speech/test',{})
   note.value='语音密钥和区域验证成功。请用学生账号实测录音。'
   return
  }
  if(action==='save')await props.api('admin/speech',form.value,'PUT')
  const data=await props.api('admin/speech')
  form.value={region:data.region,key:'',enabled:data.enabled}
  dirty.value=false;saved.value=data.has_key
  if(action==='save')note.value='语音设置已保存。'
 }catch(e){failed.value=true;note.value=(e as Error).message}
 finally{busy.value=false}
}
onMounted(()=>run('read'))
</script>
<template>
<details class="speech">
 <summary><AudioLines/> 学生语音服务 · Azure Speech</summary>
 <form @submit.prevent="run('save')" @input="dirty=true"><fieldset :disabled="busy">
 <label>语音资源区域<input required v-model.trim="form.region" placeholder="例如 eastasia" pattern="[a-z][a-z0-9]{1,39}"></label>
 <label>语音 API Key<input type="password" v-model.trim="form.key" autocomplete="new-password" :placeholder="saved?'密钥已保存，同区域留空保留':'填写 Azure Speech 密钥'"></label>
 <label class="toggle"><input type="checkbox" v-model="form.enabled">授权学生使用云端识别与发音评测</label>
 <p>开启前请确认监护人授权及数据处理范围。英文录音和评测原句将发往所选区域。启用学生 AI 后，口语陪练模型可接收对话文字。机构模型总开关关闭时暂停学生云端语音。</p>
 <button class="primary" :disabled="!dirty">保存语音设置</button>
 <button type="button" :disabled="dirty||!saved" @click="run('test')">验证密钥与区域</button>
 <p role="status" :class="{failed}">{{busy?'处理中…':note}}</p>
 </fieldset></form>
</details>
</template>
<style scoped>
.speech{border:1px solid var(--edge);padding:16px;margin:12px 0;border-radius:16px;background:var(--wash)}
summary,.toggle{display:flex;align-items:center;gap:10px;cursor:pointer;font-weight:600}
fieldset{border:0;padding:0;min-width:0}
label{display:block;margin-top:14px}
.toggle input{width:18px;height:18px;flex:none}
p{font-size:14px;line-height:1.7}
.failed{color:#ab2730}
</style>
