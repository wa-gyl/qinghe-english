<script lang="ts">
export type ReviewTopic={
 id:string,name:string,skill:string,ready:number|boolean,due:string|null,level:number,passed:number,
 lost:number,mistakes:number,last:number|null,learners:number,completed:number,repeat:number
}
</script>
<script setup lang="ts">
import {computed,ref} from 'vue'
import {CalendarCheck,ChevronDown} from 'lucide-vue-next'
import PracticeSet from './PracticeSet.vue'
const props=defineProps<{role:string,group:boolean,items:ReviewTopic[],base:string,api:(path:string,body?:object)=>Promise<any>}>()
const emit=defineEmits<{finished:[]}>()
const expanded=ref(false)
const due=computed(()=>props.items.filter(t=>t.ready).length)
const levels=['需要回顾','正在练习','独立巩固','间隔复习完成']
const family:Record<string,string>={
 词汇:'一起找三个身边的物品，让孩子说出英文，再用其中一个造句。',
 语法:'请孩子换一个主语或时间再说一遍，听听动词哪里变了。',
 阅读:'请孩子说出段落大意，再指给你看是哪句话支持了这个想法。',
 听力:'一起听两遍短录音，先说发生了什么，再听一个细节。',
 口语:'轮流扮演两个角色，每人说一句，再交换角色。',
 写作:'请孩子读两句自己写的话，找一处可以说得更清楚的地方。'
}
</script>
<template>
<section class="reviewPlan" :class="role">
 <header><b><CalendarCheck :size="20"/>{{group?'班级复习安排':role==='parent'?'家庭复习日历':role==='teacher'?'个人复习进度':'小禾 · 今日复习'}}</b>
 <strong>{{due?'到期 '+due+' 项':'暂无到期任务'}}</strong></header>
 <small>按全部已公布成绩安排 · 含逾期项 · 北京时间</small>
 <div class="reviewGrid">
  <article v-for="(t,i) in items" v-show="expanded||i<3" :key="t.id">
   <div class="topicHead"><b>{{t.name}}</b><span :class="{due:t.ready}">{{group?t.ready+' 人到期':t.ready?'今天复习':t.due?'下次 '+t.due:'已完成'}}</span></div>
   <template v-if="group">
    <p>{{t.learners}} 人有失分 · {{t.repeat}} 人反复失误 · {{t.completed}} 人完成周期</p>
    <progress :value="t.completed" :max="t.learners"/>
    <p>{{t.repeat?'先让学生讲出判断依据，再换情境做一道同类题。':t.ready?'安排一次三题小测，看看哪些步骤仍需要提示。':'按计划分散练习，切换到个人报告可查看下次复习日期。'}}</p>
   </template>
   <template v-else>
    <p>{{levels[t.level]}} · 已通过 {{t.passed}} / 5 轮</p>
    <progress :value="t.passed" max="5"/>
    <small>正式失分 {{t.lost}} 次 · {{t.last===null?'还未专项练习':'最近一组答对 '+t.last+'/3'}}{{t.mistakes?' · '+t.mistakes+' 组未全对':''}}</small>
    <p v-if="role==='parent'">{{family[t.skill]}}</p>
    <p v-else-if="role==='teacher'">{{t.mistakes>=2&&!t.passed?'多次练习仍有失误，建议单独示范关键步骤。':t.ready?'请学生独立完成一组练习，再口述判断依据。':'下次用不同例句检查能否迁移。'}}</p>
    <PracticeSet v-else :topic="t.id" :days="0" :api="api" :base="base" @finished="expanded=true;emit('finished')"/>
   </template>
  </article>
 </div>
 <button v-if="items.length>3" :aria-expanded="expanded" @click="expanded=!expanded"><ChevronDown :size="16"/>{{expanded?'收起':'查看全部 '+items.length+' 项'}}</button>
 <details><summary>复习进度怎么算？</summary><p>每个知识点从最近一次公布失分的次日开始，到期后每组 3 题全对才通过一轮。间隔依次为 1、3、7、14、30 天。提前做对不加轮次，有错题则明天重新开始。专项练习不改变正式成绩。</p></details>
</section>
</template>
<style scoped>
.reviewPlan{--ink:#096954;--wash:#edf9f3;background:var(--wash);border:1px solid color-mix(in srgb,var(--ink) 12%,white);padding:18px;border-radius:20px;margin:16px 0;overflow-wrap:anywhere}
.student{--ink:#235c93;--wash:#eff7ff}.parent{--ink:#514a97;--wash:#f3f2ff}
header,header b,.topicHead,button{display:flex;align-items:center;gap:8px;flex-wrap:wrap;color:var(--ink)}
header,.topicHead{justify-content:space-between}header b{font-size:18px}
strong,.topicHead span{font-size:13px;padding:5px 10px;background:white;border-radius:16px}
.topicHead span{background:var(--wash)}.topicHead .due{background:#fff0d9;color:#874614}
.reviewGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(255px,100%),1fr));gap:12px;margin:12px 0}
article{background:white;border-radius:15px;padding:15px;min-width:0}
p,small{display:block;font-size:14px;line-height:1.65;margin:6px 0}small{color:#506477}
progress{width:100%;height:9px;accent-color:var(--ink)}
button,summary{cursor:pointer;color:var(--ink);font-weight:600;font-size:14px}button{background:white;min-height:44px;padding:8px 12px}summary{padding:9px 0}
@media(max-width:560px){.reviewPlan{padding:12px}article{padding:12px}}
</style>
