<template>
  <article class="import-wizard">
    <input ref="fileInput" class="file-input" type="file" accept=".xlsx,.csv" @change="selectFile"/>
    <div v-if="!batch" class="picker">
      <el-icon><UploadFilled /></el-icon>
      <h2>{{ title || '导入业务明细' }}</h2>
      <p>{{ description || '选择旧项目 Excel 或 CSV 明细。系统会先识别表头并校验全部记录，预检不会写入业务数据。' }}</p>
      <button class="primary" :disabled="loading" @click="fileInput?.click()">{{ loading?'正在预检…':'选择文件并预检' }}</button>
      <small>文件上限 20 MB · 最多 10,000 行 · 公式单元格需先粘贴为值</small>
    </div>
    <div v-else class="result">
      <header>
        <div><small>IMPORT PREFLIGHT</small><h2>{{ batch.originalName }}</h2><p>{{ batch.sheetName }} · 表头第 {{ batch.headerRow }} 行</p></div>
        <em :class="batch.status">{{ statusLabel }}</em>
      </header>
      <div class="counts">
        <span><b>{{ batch.totalCount }}</b><small>读取明细</small></span>
        <span class="valid"><b>{{ batch.validCount }}</b><small>校验通过</small></span>
        <span :class="{invalid:batch.errorCount}"><b>{{ batch.errorCount }}</b><small>错误明细</small></span>
      </div>
      <p v-if="batch.failureMessage" class="failure">{{ batch.failureMessage }}</p>
      <div v-if="errorSamples.length" class="errors">
        <strong>需要修正的内容</strong>
        <ul><li v-for="(item,index) in errorSamples.slice(0,5)" :key="index"><b>第 {{ item.row }} 行</b><span>{{ item.column||item.field }}：{{ item.message }}</span></li></ul>
        <small v-if="errorSamples.length>5">仅展示前 5 项，批次详情保留完整错误定位。</small>
      </div>
      <footer>
        <button @click="reset">重新选择</button>
        <button v-if="batch.status==='ready'" class="primary" :disabled="loading||!canCommit" @click="commit">{{ loading?'正在入库…':commitLabel }}</button>
        <button v-if="batch.status==='committed'" class="danger" :disabled="loading" @click="rollback">回滚本批次</button>
      </footer>
      <p v-if="batch.status==='ready'&&!canCommit" class="hint">{{ commitHint }}</p>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { UploadFilled } from '@element-plus/icons-vue'
import { importRepository, type ImportBatch } from '@/api/imports'

const props=withDefaults(defineProps<{templateCode:string;targetVersionId?:string;context?:Record<string,unknown>;title?:string;description?:string;commitText?:string;requireTargetVersion?:boolean;commitHint?:string}>(),{commitText:'确认入库',requireTargetVersion:false,commitHint:'请先补齐入库所需条件。'})
const emit=defineEmits<{completed:[batch:ImportBatch];rolledBack:[batch:ImportBatch]}>()
const fileInput=ref<HTMLInputElement>();const loading=ref(false);const batch=ref<ImportBatch|null>(null)
const errorSamples=computed(()=>batch.value?.summary?.errorSamples||[])
const canCommit=computed(()=>!props.requireTargetVersion||Boolean(props.targetVersionId))
const commitLabel=computed(()=>props.commitText)
const statusLabel=computed(()=>({ready:'预检通过',preflight_failed:'预检未通过',committed:'已入库',rolled_back:'已回滚'}[batch.value?.status||'']||batch.value?.status))
async function selectFile(event:Event){const file=(event.target as HTMLInputElement).files?.[0];if(!file)return;loading.value=true;try{batch.value=(await importRepository.preflight(file,props.templateCode,{...(props.context||{}),...(props.targetVersionId?{targetVersionId:props.targetVersionId}:{})})).data}finally{loading.value=false}}
async function commit(){if(!batch.value)return;loading.value=true;try{batch.value=(await importRepository.commit(batch.value.id)).data;emit('completed',batch.value)}finally{loading.value=false}}
async function rollback(){if(!batch.value)return;loading.value=true;try{batch.value=(await importRepository.rollback(batch.value.id)).data;emit('rolledBack',batch.value)}finally{loading.value=false}}
function reset(){batch.value=null;if(fileInput.value)fileInput.value.value=''}
</script>

<style scoped>
.import-wizard{min-height:300px;border:1px dashed #b9d8d2;border-radius:12px;background:linear-gradient(145deg,#fff,#f6fbfa)}.file-input{display:none}.picker{min-height:300px;display:flex;align-items:center;justify-content:center;flex-direction:column;padding:24px;text-align:center}.picker>.el-icon{color:#08b99c;font-size:44px}.picker h2{margin:11px 0 5px;font-size:20px}.picker p{max-width:470px;margin:0;color:#6d8589;font-size:13px;line-height:1.7}.picker button{margin:18px 0 11px}.picker small{color:#91a2a4;font-size:11px}.primary,.result footer button{padding:10px 14px;border:1px solid #d7e5e2;border-radius:8px;background:#fff}.primary{border-color:#00586d!important;color:#fff;background:#00586d!important}.primary:disabled{cursor:not-allowed;opacity:.45}.result{padding:20px}.result header{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}.result header small{color:#00a991;font-size:10px;letter-spacing:.08em}.result h2{margin:5px 0;font-size:18px}.result header p{margin:0;color:#819598;font-size:11px}.result header em{padding:6px 9px;border-radius:7px;color:#9b651d;font-size:10px;font-style:normal;background:#fff1dc}.result header em.ready,.result header em.committed{color:#087f6d;background:#dff7f0}.result header em.preflight_failed{color:#b84d52;background:#ffe9ea}.counts{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:18px 0}.counts span{padding:12px;border-radius:9px;background:#f0f6f5}.counts b,.counts small{display:block}.counts b{color:#294950;font-size:21px}.counts small{margin-top:4px;color:#829699;font-size:10px}.counts .valid b{color:#078f78}.counts .invalid b{color:#c15257}.failure{padding:9px 11px;border-radius:8px;color:#a74a4f;font-size:11px;background:#fff0f1}.errors{margin-top:12px}.errors>strong{font-size:11px}.errors ul{margin:8px 0;padding:0;list-style:none}.errors li{display:grid;grid-template-columns:65px 1fr;gap:7px;padding:6px 0;border-bottom:1px solid #edf2f1;font-size:10px}.errors li b{color:#b24f54}.errors li span{color:#637e83}.errors>small,.hint{color:#91a2a4;font-size:10px}.result footer{display:flex;justify-content:flex-end;gap:8px;margin-top:16px;padding-top:14px;border-top:1px solid #edf2f1}.result footer .danger{color:#b84d52;background:#fff0f1}.hint{text-align:right}
</style>
