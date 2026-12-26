<script setup lang="ts">
import {ref,onMounted} from 'vue'
import {Bot} from 'lucide-vue-next'
const props=defineProps<{api:(path:string,body?:object,method?:string)=>Promise<any>}>()
type Settings={ready:boolean,custom:boolean,enabled:boolean,has_key:boolean,endpoint:string,model:string,vision:string,tutor:boolean}
const saved=ref<Settings>(),form=ref<Settings>(),key=ref('')
const msg=ref(''),busy=ref(false),error=ref(false),dirty=ref(false)
async function run(action:'load'|'save'|'test'){
 if(busy.value)return
 busy.value=true;msg.value='';error.value=false
 try{
  if(action==='test'){
   await props.api('admin/ai/test',{})
   msg.value='连接成功，文本模型已返回有效 JSON。'
   return
  }
  if(action==='save'&&form.value){
   const {endpoint,model,vision,enabled,tutor}=form.value
   await props.api('admin/ai',{endpoint,model,vision,enabled,tutor,key:key.value},'PUT')
   key.value=''
   msg.value=enabled?'已保存并启用，可测试文本模型。':'已停用外部模型，保留本机构配置。'
  }
  const data:Settings=await props.api('admin/ai')
  saved.value=data
  form.value={...data,tutor:data.custom&&data.tutor}
  dirty.value=false
 }catch(e){msg.value=(e as Error).message;error.value=true}
 finally{busy.value=false}
}
onMounted(()=>run('load'))
</script>
<template>
<section class="ai">
 <details>
  <summary><Bot :size="20"/> AI 助教 · 模型与 API 设置
   <span>{{saved?.ready?saved.custom?'机构模型已启用':'使用服务器配置':saved?.custom?'未启用':'使用本地功能'}}</span>
  </summary>
  <form v-if="form&&saved" @submit.prevent="run('save')" @input="dirty=true">
   <p>适用于兼容 OpenAI Chat Completions 的服务。试卷整理、讲稿、批改建议和学习计划共用本机构配置。</p>
   <fieldset :disabled="busy">
    <label>API 接口地址<input required type="url" v-model.trim="form.endpoint" placeholder="https://api.example.com/v1/chat/completions"></label>
    <small>填写完整的公网 HTTPS 接口地址，使用默认端口。更换地址时需重新填写密钥。</small>
    <label>API Key<input type="password" autocomplete="new-password" :required="!saved.has_key||form.endpoint!==saved.endpoint" v-model.trim="key" :placeholder="saved.has_key?'已加密保存，留空保留原密钥':'填写本机构密钥，不含 Bearer 前缀'"></label>
    <div class="models">
     <label>文本模型<input required maxlength="90" v-model.trim="form.model" placeholder="服务商提供的模型 ID"></label>
     <label>视觉模型（选填）<input maxlength="90" v-model.trim="form.vision" placeholder="留空时照片批改使用文本模型"></label>
    </div>
    <label class="toggle"><input type="checkbox" v-model="form.enabled">启用本机构外部模型</label>
    <label class="toggle"><input type="checkbox" v-model="form.tutor" :disabled="!form.enabled">允许 AI 为学生选择学习提示</label>
    <small>开启学生提示后，学生问题和当前课文会发给服务商。学生只看到系统预设提示，AI 不能直接给答案。启用前请核实数据授权。</small>
    <div class="actions">
     <button class="primary" :disabled="!dirty">保存配置</button>
     <button type="button" :disabled="dirty||!saved.ready" @click="run('test')">测试文本模型</button>
    </div>
    <small>{{dirty?'请先保存再测试。':''}}测试仅发送固定文本，可能产生模型费用。</small>
   </fieldset>
  </form>
  <button v-else-if="!busy" @click="run('load')">重新加载</button>
  <p v-if="msg||busy" role="status" :class="{error}">{{busy?'正在处理…':msg}}</p>
 </details>
</section>
</template>
<style scoped>
.ai{margin:14px 0;padding:18px;overflow-wrap:anywhere}
summary{cursor:pointer;font-weight:600;color:#006953}
summary svg{vertical-align:middle;margin-right:5px}
summary span{display:inline-block;border-radius:14px;background:#e1f6ed;font-size:13px;padding:4px 10px;margin-left:6px}
fieldset{min-width:0;margin:0;padding:0;border:0}
label{display:block;margin:12px 0 5px}
input:not([type=checkbox]){display:block;width:100%;padding:12px;border:1px solid #c8dcd6;border-radius:9px;font:inherit;margin-top:6px}
.models{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:0 14px}
.toggle,.actions{display:flex;align-items:center;gap:8px}
.toggle input{width:18px;height:18px;flex:none}
.actions{flex-wrap:wrap;margin:16px 0 8px}
button:not(.primary){background:#e1f6ed}
.error{color:#af2525}
</style>
