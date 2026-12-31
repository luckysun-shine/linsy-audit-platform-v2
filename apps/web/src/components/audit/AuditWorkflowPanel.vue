<template>
  <div class="workflow-panel">
    <template v-if="action==='projects'">
      <nav class="steps"><button v-for="(item,index) in stepLabels" :key="item" :class="{active:step===index,done:step>index}" @click="step=index"><i>{{ index+1 }}</i><span>{{ item }}</span></button></nav>
      <section v-if="step===0" class="form-grid">
        <Field label="项目名称" wide><el-input v-model="project.name" clearable placeholder="请输入审计项目名称" /></Field>
        <Field label="项目类型">
          <el-select v-model="project.type" filterable style="width: 100%">
            <el-option value="经营管理审计" label="经营管理审计" />
            <el-option value="专项审计" label="专项审计" />
            <el-option value="数据审计" label="数据审计" />
          </el-select>
        </Field>
        <Field label="项目等级">
          <el-select v-model="project.level" filterable style="width: 100%">
            <el-option value="A" label="A 级" />
            <el-option value="B" label="B 级" />
            <el-option value="C" label="C 级" />
          </el-select>
        </Field>
        <Field label="项目来源" wide>
          <el-select v-model="project.source" filterable style="width: 100%">
            <el-option value="年度计划" label="年度计划" />
            <el-option value="领导交办" label="领导交办" />
            <el-option value="风险触发" label="风险触发" />
            <el-option value="临时专项" label="临时专项" />
          </el-select>
        </Field>
      </section>
      <section v-else-if="step===1" class="form-grid"><Field label="覆盖部门" wide><input v-model="project.departments" placeholder="多个部门用顿号分隔" /></Field><Field label="协助部门" wide><input v-model="project.assistDepartments" placeholder="选填" /></Field></section>
      <section v-else-if="step===2" class="form-grid"><Field label="项目负责人"><input v-model="project.owner" /></Field><Field label="项目成员"><input v-model="project.members" placeholder="多个人员用顿号分隔" /></Field></section>
      <section v-else-if="step===3" class="form-grid"><Field label="立项日期"><input v-model="project.startDate" type="date" /></Field><Field label="计划结项日期"><input v-model="project.endDate" type="date" /></Field><Field label="项目概述" wide><textarea v-model="project.summary" rows="5" placeholder="说明审计目标、范围和重点关注事项"></textarea></Field></section>
      <section v-else class="review"><h3>提交前确认</h3><dl><div><dt>项目名称</dt><dd>{{ project.name||'未填写' }}</dd></div><div><dt>类型 / 等级</dt><dd>{{ project.type }} / {{ project.level }}</dd></div><div><dt>组织范围</dt><dd>{{ project.departments||'未填写' }}</dd></div><div><dt>负责人 / 成员</dt><dd>{{ project.owner||'未填写' }} / {{ project.members||'未填写' }}</dd></div><div><dt>计划周期</dt><dd>{{ project.startDate||'未填写' }} 至 {{ project.endDate||'未填写' }}</dd></div></dl><p>提交后会写入当前账号可访问的审计项目库。</p></section>
      <footer><button @click="$emit('close')">取消</button><button v-if="step>0" @click="step--">上一步</button><button v-if="step<4" class="primary" @click="step++">下一步</button><button v-else class="primary" :disabled="busy" @click="submitProject">{{ busy?'校验中…':'校验并创建' }}</button></footer>
    </template>

    <template v-else-if="action==='issues'">
      <div class="tip">
        <b>{{ issueMode==='quick'?'30 秒快速登记':'完整登记（对齐台账）' }}</b>
        <span>{{ issueMode==='quick'?'先记录关键事实，保存后进入“待完善”；可随时切换为完整字段。':'字段口径对齐《审计项目管理系统》问题发现表，一次提交即确认。' }}</span>
        <button type="button" class="mode-switch" @click="issueMode=issueMode==='quick'?'full':'quick'">{{ issueMode==='quick'?'切换完整登记':'切换快速登记' }}</button>
      </div>
      <section class="form-grid compact">
        <Field label="归属项目" wide>
          <el-select v-model="issue.projectCode" filterable placeholder="搜索并选择归属项目" style="width: 100%">
            <el-option v-for="item in projects" :key="item.code" :value="item.code" :label="`${item.code}｜${item.name}`" />
          </el-select>
        </Field>
        <Field label="风险等级">
          <el-select v-model="issue.risk" filterable style="width: 100%">
            <el-option value="H" label="H 高风险" />
            <el-option value="M" label="M 中风险" />
            <el-option value="L" label="L 低风险" />
          </el-select>
        </Field>
        <Field label="问题发现时间">
          <el-date-picker v-model="issue.foundAt" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
        </Field>
        <Field label="问题概要" wide><textarea v-model="issue.summary" maxlength="200" rows="3" placeholder="用一句话说明发现了什么问题"></textarea><small>{{ issue.summary.length }}/200</small></Field>
        <template v-if="issueMode==='full'">
          <Field label="审计人员"><input v-model="issue.auditor" /></Field>
          <Field label="一级风险类型（L1）"><input v-model="issue.riskL1" placeholder="必填" /></Field>
          <Field label="二级风险类型（L2）"><input v-model="issue.riskL2" placeholder="必填" /></Field>
          <Field label="三级风险类型（L3）"><input v-model="issue.riskL3" placeholder="选填" /></Field>
          <Field label="涉及一级部门"><input v-model="issue.departmentL1" placeholder="必填" /></Field>
          <Field label="涉及二级部门"><input v-model="issue.departmentL2" placeholder="选填" /></Field>
          <Field label="损失/不利影响金额（元）"><input v-model.number="issue.loss" type="number" min="0" /></Field>
          <Field label="预计可挽损金额（元）"><input v-model.number="issue.recoverable" type="number" min="0" /></Field>
          <Field label="问题详情" wide><textarea v-model="issue.detail" rows="4" placeholder="说明事实、影响与证据要点" /></Field>
        </template>
      </section>
      <footer><button @click="$emit('close')">取消</button><button class="primary" :disabled="busy" @click="submitIssue">{{ busy?'校验中…':(issueMode==='quick'?'快速登记':'完整登记并确认') }}</button></footer>
    </template>

    <template v-else-if="action==='issueComplete'">
      <div class="entity-summary"><span>{{ selectedIssue?.code }}</span><h3>{{ selectedIssue?.summary }}</h3><p>补齐风险分类、责任部门与金额后，问题进入“已确认”。</p></div>
      <section class="form-grid compact">
        <Field label="审计人员"><input v-model="issueDetail.auditor" /></Field>
        <Field label="一级风险类型（L1）"><input v-model="issueDetail.riskL1" /></Field>
        <Field label="二级风险类型（L2）"><input v-model="issueDetail.riskL2" /></Field>
        <Field label="三级风险类型（L3）"><input v-model="issueDetail.riskL3" placeholder="选填" /></Field>
        <Field label="涉及一级部门"><input v-model="issueDetail.departmentL1" /></Field>
        <Field label="涉及二级部门"><input v-model="issueDetail.departmentL2" placeholder="选填" /></Field>
        <Field label="损失/不利影响金额（元）"><input v-model.number="issueDetail.loss" type="number" min="0" /></Field>
        <Field label="预计可挽损金额（元）"><input v-model.number="issueDetail.recoverable" type="number" min="0" /></Field>
        <Field label="问题详情" wide><textarea v-model="issueDetail.detail" rows="5" /></Field>
        <Field label="备注" wide><textarea v-model="issueDetail.remark" rows="2" placeholder="选填" /></Field>
      </section>
      <footer><button @click="$emit('close')">取消</button><button class="primary" :disabled="busy" @click="submitIssueDetail">{{ busy?'校验中…':'确认问题' }}</button></footer>
    </template>

    <template v-else-if="action==='issueRectification'||action==='task'||action==='rectifications'">
      <div v-if="action==='issueRectification'" class="entity-summary"><span>{{ selectedIssue?.code }} · {{ selectedIssue?.projectName }}</span><h3>{{ selectedIssue?.summary }}</h3><p>整改任务会自动关联当前问题，字段口径对齐整改任务台账。</p></div>
      <div v-else class="tip"><b>独立新增整改任务</b><span>可按项目直接登记；如有归属问题编码可用顿号分隔填写。</span></div>
      <section class="form-grid compact">
        <Field v-if="action!=='issueRectification'" label="归属项目" wide>
          <el-select v-model="standaloneTask.projectCode" filterable placeholder="搜索并选择归属项目" style="width: 100%">
            <el-option v-for="item in projects" :key="item.code" :value="item.code" :label="`${item.code}｜${item.name}`" />
          </el-select>
        </Field>
        <Field label="任务项" wide><el-input v-model="rectification.title" clearable placeholder="整改任务项" /></Field>
        <Field label="业务整改负责人"><el-input v-model="rectification.owner" clearable /></Field>
        <Field label="审计跟进人"><el-input v-model="rectification.auditor" clearable /></Field>
        <Field label="整改协同人" wide><el-input v-model="rectification.collaborators" clearable placeholder="选填，多人用顿号分隔" /></Field>
        <Field label="涉及业务部门一级"><el-input v-model="rectification.departmentL1" clearable /></Field>
        <Field label="涉及业务部门二级及以下"><el-input v-model="rectification.departmentL2" clearable placeholder="选填" /></Field>
        <Field label="整改导向风险类型"><el-input v-model="rectification.rectificationType" clearable placeholder="如：流程整改 / 制度完善" /></Field>
        <Field label="风险等级">
          <el-select v-model="rectification.risk" filterable style="width: 100%">
            <el-option value="H" label="H 高风险" />
            <el-option value="M" label="M 中风险" />
            <el-option value="L" label="L 低风险" />
          </el-select>
        </Field>
        <Field label="紧急类型">
          <el-select v-model="rectification.urgency" filterable clearable value-on-clear="" placeholder="未指定" style="width: 100%">
            <el-option value="" label="未指定" />
            <el-option value="紧急" label="紧急" />
            <el-option value="重要" label="重要" />
            <el-option value="一般" label="一般" />
          </el-select>
        </Field>
        <Field label="预计完成时间">
          <el-date-picker v-model="rectification.dueDate" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
        </Field>
        <Field label="预计直接挽损金额"><input v-model.number="rectification.expectedDirectRecovery" type="number" min="0" /></Field>
        <Field label="预计降本挽损金额"><input v-model.number="rectification.expectedCostRecovery" type="number" min="0" /></Field>
        <Field v-if="action!=='issueRectification'" label="归属问题" wide><input v-model="standaloneTask.issueCodes" placeholder="选填，多个问题编码用顿号分隔" /></Field>
        <Field label="备注" wide><textarea v-model="rectification.notes" rows="2" placeholder="选填" /></Field>
      </section>
      <footer><button @click="$emit('close')">取消</button><button class="primary" :disabled="busy" @click="action==='issueRectification'?submitRectification():submitStandaloneTask()">{{ busy?'校验中…':(action==='issueRectification'?'生成整改任务':'创建整改任务') }}</button></footer>
    </template>

    <template v-else-if="action==='recovery'">
      <div class="tip"><b>挽损成果登记</b><span>登记后先由业务确认，再由审计复核。证据附件可在成果详情中持续补充版本。</span></div>
      <section class="form-grid compact">
        <Field label="归属项目" wide>
          <el-select v-model="recovery.projectCode" filterable placeholder="搜索并选择归属项目" style="width: 100%">
            <el-option v-for="item in projects" :key="item.code" :value="item.code" :label="`${item.code}｜${item.name}`" />
          </el-select>
        </Field>
        <Field label="挽损月份">
          <el-date-picker v-model="recovery.period" type="month" value-format="YYYY-MM" placeholder="选择月份" style="width: 100%" />
        </Field>
        <Field label="成果类型">
          <el-select v-model="recovery.type" filterable style="width: 100%">
            <el-option value="direct" label="直接挽损" />
            <el-option value="cost" label="降本挽损" />
          </el-select>
        </Field>
        <Field label="挽损金额（元）"><input v-model.number="recovery.amount" type="number" min="0" /></Field>
        <Field label="业务确认人"><el-input v-model="recovery.confirmer" clearable /></Field>
        <Field label="审计复核人"><el-input v-model="recovery.auditor" clearable /></Field>
        <Field label="确认依据" wide><el-input v-model="recovery.basis" type="textarea" :rows="4" placeholder="说明挽损口径、计算过程及业务确认依据" /></Field>
      </section>
      <footer><button @click="$emit('close')">取消</button><button class="primary" :disabled="busy" @click="submitRecovery">{{ busy?'校验中…':'登记成果' }}</button></footer>
    </template>

    <template v-else-if="action==='recoveryDetail'">
      <div class="entity-summary"><span>{{ recoveryRecord?.code }} · {{ recoveryRecord?.typeLabel }}</span><h3>{{ recoveryRecord?.projectName }}</h3><p>{{ recoveryRecord?.period }} · ¥{{ Number(recoveryRecord?.amount||0).toLocaleString() }} · {{ recoveryRecord?.basis }}</p><b>{{ recoveryRecord?.status }}</b></div>
      <section class="task-actions"><button v-if="recoveryRecord?.statusCode==='pending_business'" @click="showRecoveryTransition('business_confirm')">业务确认</button><button v-if="recoveryRecord?.statusCode==='pending_audit'" @click="runRecoveryTransition('audit_approve')">审计复核通过</button><button v-if="recoveryRecord?.statusCode==='pending_audit'" @click="showRecoveryTransition('return')">退回补充</button></section>
      <section v-if="recoveryAction" class="transition-form"><Field :label="recoveryAction==='return'?'退回原因':'业务确认说明'" wide><textarea v-model="recoveryNote" rows="3" /></Field><div><button @click="recoveryAction=''">取消</button><button class="primary" :disabled="busy" @click="runRecoveryTransition(recoveryAction)">确认提交</button></div></section>
      <AuditAttachmentPanel v-if="recoveryRecord" object-type="recovery" :object-code="recoveryRecord.code" :attachments="attachments" @uploaded="record=>$emit('submitted',{kind:'attachment',record})" />
      <footer><button @click="$emit('close')">关闭</button></footer>
    </template>

    <template v-else-if="action==='batchTask'">
      <div class="entity-summary"><span>BATCH RECTIFICATION</span><h3>批量处理 {{ selectedTasks.length }} 项整改任务</h3><p>系统逐项校验当前状态；不满足流转条件的任务会单独返回错误，不影响其他任务。</p></div>
      <section class="batch-list"><span v-for="item in selectedTasks" :key="item.code"><b>{{ item.code }}</b>{{ item.title }}<em>{{ item.status }}</em></span></section>
      <section class="form-grid compact">
        <Field label="批量操作">
          <el-select v-model="batch.action" filterable style="width: 100%">
            <el-option value="start" label="开始整改" />
            <el-option value="request_complete" label="申请完成" />
            <el-option value="approve" label="复核通过" />
            <el-option value="return" label="退回整改" />
            <el-option value="extend" label="申请延期" />
          </el-select>
        </Field>
        <Field v-if="batch.action==='extend'" label="延期完成日期">
          <el-date-picker v-model="batch.newDueDate" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
        </Field>
        <Field v-if="['request_complete','return','extend'].includes(batch.action)" :label="batch.action==='extend'?'延期原因':batch.action==='return'?'退回原因':'完成说明'" wide>
          <el-input v-model="batch.note" type="textarea" :rows="3" />
        </Field>
      </section>
      <footer><button @click="$emit('close')">取消</button><button class="primary" :disabled="busy" @click="submitBatch">{{ busy?'逐项校验中…':'执行批量校验' }}</button></footer>
    </template>

    <template v-else-if="action==='taskDetail'||action==='progress'">
      <div class="task-summary"><span>{{ taskRecord?.code }}</span><h3>{{ taskRecord?.title }}</h3><p>{{ taskRecord?.projectName }} · {{ taskRecord?.owner }} · 计划完成 {{ taskRecord?.dueDate }}</p><b>{{ taskRecord?.status }}</b></div>
      <template v-if="editingTask">
        <section class="form-grid compact">
          <Field label="任务项" wide><input v-model="taskEdit.title" /></Field>
          <Field label="业务整改负责人"><input v-model="taskEdit.owner" /></Field>
          <Field label="审计跟进人"><input v-model="taskEdit.auditor" /></Field>
          <Field label="整改协同人" wide><input v-model="taskEdit.collaborators" placeholder="选填，多人用顿号分隔" /></Field>
          <Field label="涉及业务部门一级"><input v-model="taskEdit.departmentL1" /></Field>
          <Field label="涉及业务部门二级及以下"><input v-model="taskEdit.departmentL2" /></Field>
          <Field label="整改导向风险类型"><input v-model="taskEdit.rectificationType" /></Field>
          <Field label="风险等级">
            <el-select v-model="taskEdit.risk" filterable style="width: 100%">
              <el-option value="H" label="H 高风险" />
              <el-option value="M" label="M 中风险" />
              <el-option value="L" label="L 低风险" />
            </el-select>
          </Field>
          <Field label="紧急类型">
            <el-select v-model="taskEdit.urgency" filterable clearable value-on-clear="" placeholder="未指定" style="width: 100%">
              <el-option value="" label="未指定" />
              <el-option value="紧急" label="紧急" />
              <el-option value="重要" label="重要" />
              <el-option value="一般" label="一般" />
            </el-select>
          </Field>
          <Field label="预计完成时间">
            <el-date-picker v-model="taskEdit.dueDate" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
          </Field>
          <Field label="归属问题" wide><input v-model="taskEdit.issueCodes" placeholder="多个问题编码用顿号分隔" /></Field>
          <Field label="预计直接挽损金额"><input v-model.number="taskEdit.expectedDirectRecovery" type="number" min="0" /></Field>
          <Field label="预计降本挽损金额"><input v-model.number="taskEdit.expectedCostRecovery" type="number" min="0" /></Field>
          <Field label="实际直接挽损金额"><input v-model.number="taskEdit.actualDirectRecovery" type="number" min="0" /></Field>
          <Field label="实际降本挽损金额"><input v-model.number="taskEdit.actualCostRecovery" type="number" min="0" /></Field>
          <Field label="挽损月份"><input v-model="taskEdit.recoveryPeriod" type="month" /></Field>
          <Field label="备注" wide><textarea v-model="taskEdit.notes" rows="2" /></Field>
        </section>
        <footer><button @click="editingTask=false">取消编辑</button><button class="primary" :disabled="busy" @click="submitTaskEdit">{{ busy?'保存中…':'保存修改' }}</button></footer>
      </template>
      <template v-else>
        <section class="edit-cta">
          <div>
            <strong>需要改金额、负责人或任务内容？</strong>
            <span>可直接编辑台账字段，保存后立即生效，不影响当前流转状态。</span>
          </div>
          <button type="button" class="edit-btn" @click="startTaskEdit">编辑调整</button>
        </section>
        <section class="money-grid">
          <label><span>预计直接挽损</span><strong>¥{{ Number(taskRecord?.expectedDirectRecovery||0).toLocaleString() }}</strong></label>
          <label><span>预计降本挽损</span><strong>¥{{ Number(taskRecord?.expectedCostRecovery||0).toLocaleString() }}</strong></label>
          <label><span>实际直接挽损</span><strong>¥{{ Number(taskRecord?.actualDirectRecovery||0).toLocaleString() }}</strong></label>
          <label><span>实际降本挽损</span><strong>¥{{ Number(taskRecord?.actualCostRecovery||0).toLocaleString() }}</strong></label>
        </section>
        <section class="task-actions">
          <button v-if="taskStatus==='pending'" @click="runTransition('start')">开始整改</button>
          <button v-if="['in_progress','overdue'].includes(taskStatus)" @click="showTransition('request_complete')">申请完成</button>
          <button v-if="taskStatus==='reviewing'" @click="runTransition('approve')">复核通过</button>
          <button v-if="taskStatus==='reviewing'" @click="showTransition('return')">退回整改</button>
          <button v-if="taskStatus!=='completed'&&taskStatus!=='cancelled'" @click="showTransition('extend')">申请延期</button>
        </section>
        <section v-if="transitionAction" class="transition-form"><Field v-if="transitionAction==='extend'" label="延期完成日期"><input v-model="transition.newDueDate" type="date" /></Field><Field :label="transitionAction==='extend'?'延期原因':transitionAction==='return'?'退回原因':'完成说明'" wide><textarea v-model="transition.note" rows="3" /></Field><div><button @click="transitionAction=''">取消</button><button class="primary" :disabled="busy" @click="runTransition(transitionAction)">确认提交</button></div></section>
        <section class="timeline"><h4>进度时间线</h4><article v-for="item in progressEvents" :key="item.id"><i></i><div><b>{{ item.operator }}</b><time>{{ formatTime(item.createdAt) }}</time><p>{{ item.content }}</p></div></article><div v-if="!progressEvents.length" class="empty">还没有进度记录。每次更新都会追加留痕，不覆盖历史内容。</div></section>
        <section class="progress-form"><label>追加进度说明</label><textarea v-model="progressContent" rows="3" maxlength="500" placeholder="例如：业务已补充第一批底表，审计正在复核差异项。"></textarea><small>{{ progressContent.length }}/500</small></section>
        <AuditAttachmentPanel v-if="taskRecord" object-type="rectification" :object-code="taskRecord.code" :attachments="attachments" @uploaded="record=>$emit('submitted',{kind:'attachment',record})" />
        <footer><button @click="$emit('close')">关闭</button><button class="primary" :disabled="busy" @click="submitProgress">{{ busy?'提交中…':'追加进度' }}</button></footer>
      </template>
    </template>

    <template v-else-if="action==='import'"><AuditWorkbookImport @committed="record=>$emit('submitted',{kind:'import',record})" /><footer><button @click="$emit('close')">关闭</button></footer></template>

    <template v-else-if="action==='closure'">
      <div v-if="closureLoading" class="loading">正在检查项目结项条件…</div>
      <div v-else-if="closure" class="closure"><div :class="closure.canClose?'pass':'blocked'"><strong>{{ closure.canClose?'可以申请结项':'暂不满足结项条件' }}</strong><span>{{ closure.canClose?'未发现阻塞事项':`发现 ${closure.blockerCount} 项阻塞事项` }}</span></div><section><button v-for="item in closure.blockers" :key="item.code" @click="$emit('locate',item)"><em>{{ item.type==='issue'?'问题':'整改' }}</em><span><b>{{ item.code }}</b>{{ item.title }}</span><small>{{ item.reason }}</small></button></section></div>
      <footer><button @click="$emit('close')">关闭</button><button v-if="closure?.canClose" class="primary" disabled>结项申请暂未开放</button></footer>
    </template>

    <template v-else><div class="placeholder"><h3>该操作将在对应业务批次接入</h3><p>当前已完成立项、问题登记与完善、整改流转、进度留痕和结项校验。</p></div><footer><button @click="$emit('close')">关闭</button></footer></template>
    <p v-if="error" class="error">{{ error }}</p>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { auditRepository, type AuditAttachment, type AuditIssue, type AuditRecovery, type AuditTask } from '@/api/audit'
import Field from './AuditWorkflowField.vue'
import AuditWorkbookImport from './AuditWorkbookImport.vue'
import AuditAttachmentPanel from './AuditAttachmentPanel.vue'

type ProjectOption={code:string;name:string}
type TaskOption=Omit<AuditTask,'statusCode'> & {statusCode?:string}
const props=defineProps<{action:string;projects:ProjectOption[];selectedProject:ProjectOption|null;selectedTask:TaskOption|null;selectedTasks:TaskOption[];selectedIssue:AuditIssue|null;selectedRecovery:AuditRecovery|null;attachments:AuditAttachment[]}>()
const emit=defineEmits<{close:[];submitted:[payload:{kind:string;record:any}];locate:[item:{type:string;code:string}]}>()
const today=new Date().toISOString().slice(0,10);const step=ref(0);const busy=ref(false);const error=ref('');const stepLabels=['基本信息','组织范围','人员安排','计划安排','确认提交']
const issueMode=ref<'quick'|'full'>('quick')
const project=reactive({name:'',type:'经营管理审计',level:'A',source:'年度计划',departments:'',assistDepartments:'',owner:'',members:'',startDate:today,endDate:'',summary:''})
const issue=reactive({projectCode:'',risk:'M',foundAt:today,summary:'',auditor:'',riskL1:'',riskL2:'',riskL3:'',departmentL1:'',departmentL2:'',detail:'',loss:0,recoverable:0})
const issueDetail=reactive({auditor:'',riskL1:'',riskL2:'',riskL3:'',departmentL1:'',departmentL2:'',detail:'',loss:0,recoverable:0,remark:''})
const rectification=reactive({title:'',owner:'',auditor:'',dueDate:'',rectificationType:'流程整改',collaborators:'',departmentL1:'',departmentL2:'',urgency:'',risk:'M',expectedDirectRecovery:0,expectedCostRecovery:0,notes:''})
const standaloneTask=reactive({projectCode:'',issueCodes:''})
const taskEdit=reactive({title:'',owner:'',auditor:'',dueDate:'',rectificationType:'流程整改',collaborators:'',departmentL1:'',departmentL2:'',urgency:'',risk:'M',issueCodes:'',expectedDirectRecovery:0,expectedCostRecovery:0,actualDirectRecovery:0,actualCostRecovery:0,recoveryPeriod:'',notes:''})
const editingTask=ref(false)
const recovery=reactive({projectCode:'',period:today.slice(0,7),type:'direct',amount:0,basis:'',confirmer:'',auditor:''})
const recoveryRecord=ref<AuditRecovery|null>(null);const recoveryAction=ref('');const recoveryNote=ref('')
const batch=reactive({action:'start',newDueDate:'',note:''})
const transition=reactive({newDueDate:'',note:''});const transitionAction=ref('');const taskRecord=ref<TaskOption|null>(null)
const progressContent=ref('');const progressEvents=ref<Array<{id:string;operator:string;content:string;createdAt:string}>>([])
const closure=ref<null|{canClose:boolean;blockerCount:number;blockers:Array<{type:string;code:string;title:string;reason:string}>}>(null);const closureLoading=ref(false)
const taskStatus=computed(()=>taskRecord.value?.statusCode||({待开始:'pending',整改跟进:'in_progress',进行中:'in_progress',待复核:'reviewing',已逾期:'overdue',整改闭环:'completed',已完成:'completed',整改中止:'cancelled'}[taskRecord.value?.status||'']||''))
function defaultProjectCode(){return props.selectedProject?.code||props.projects[0]?.code||''}
function message(e:any){return e?.response?.data?.message||e?.message||'操作失败，请检查填写内容'}
async function submitProject(){busy.value=true;error.value='';try{const result=await auditRepository.validateProject({...project});emit('submitted',{kind:'project',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
async function submitIssue(){busy.value=true;error.value='';try{const payload=issueMode.value==='full'?{...issue,complete:true,department:issue.departmentL1}:{projectCode:issue.projectCode,risk:issue.risk,foundAt:issue.foundAt,summary:issue.summary};const result=await auditRepository.quickIssue(payload);emit('submitted',{kind:'issue',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
async function submitIssueDetail(){if(!props.selectedIssue)return;busy.value=true;error.value='';try{const result=await auditRepository.confirmIssue(props.selectedIssue.code,{...issueDetail,department:issueDetail.departmentL1});emit('submitted',{kind:'issueConfirmed',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
async function submitRectification(){if(!props.selectedIssue)return;busy.value=true;error.value='';try{const result=await auditRepository.issueToRectification(props.selectedIssue.code,{...rectification});emit('submitted',{kind:'rectification',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
async function submitStandaloneTask(){busy.value=true;error.value='';try{const result=await auditRepository.createRectification({...rectification,projectCode:standaloneTask.projectCode,issueCodes:standaloneTask.issueCodes});emit('submitted',{kind:'rectification',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
async function submitRecovery(){busy.value=true;error.value='';try{const result=await auditRepository.validateRecovery({...recovery});emit('submitted',{kind:'recovery',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
function showRecoveryTransition(action:string){recoveryAction.value=action;recoveryNote.value=''}
async function runRecoveryTransition(action:string){if(!recoveryRecord.value)return;busy.value=true;error.value='';try{const result=await auditRepository.transitionRecovery(recoveryRecord.value.code,{...recoveryRecord.value,action,currentStatus:recoveryRecord.value.statusCode,note:recoveryNote.value});recoveryRecord.value=result.data.record;recoveryAction.value='';emit('submitted',{kind:'recoveryTransition',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
async function submitBatch(){busy.value=true;error.value='';try{const result=await auditRepository.batchTransition({action:batch.action,newDueDate:batch.newDueDate,note:batch.note,reason:batch.note,items:props.selectedTasks.map(item=>({code:item.code,currentStatus:item.statusCode||({待开始:'pending',整改跟进:'in_progress',进行中:'in_progress',待复核:'reviewing',已逾期:'overdue',整改闭环:'completed',已完成:'completed',整改中止:'cancelled'}[item.status]||'')}))});emit('submitted',{kind:'taskBatch',record:result.data})}catch(e){error.value=message(e)}finally{busy.value=false}}
async function submitProgress(){if(!taskRecord.value)return;busy.value=true;error.value='';try{const result=await auditRepository.addProgress({taskCode:taskRecord.value.code,content:progressContent.value});progressEvents.value.unshift(result.data.record);progressContent.value='';emit('submitted',{kind:'progress',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
function showTransition(action:string){transitionAction.value=action;transition.note='';transition.newDueDate=''}
async function runTransition(action:string){if(!taskRecord.value)return;busy.value=true;error.value='';try{const result=await auditRepository.transitionRectification(taskRecord.value.code,{action,currentStatus:taskStatus.value,newDueDate:transition.newDueDate,reason:transition.note,note:transition.note});taskRecord.value=result.data.record;transitionAction.value='';emit('submitted',{kind:'taskTransition',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
function startTaskEdit(){const item=taskRecord.value;if(!item)return;Object.assign(taskEdit,{title:item.title||'',owner:item.owner||'',auditor:item.auditor||'',dueDate:item.dueDate||'',rectificationType:item.rectificationType||'流程整改',collaborators:item.collaborators||'',departmentL1:item.departmentL1||'',departmentL2:item.departmentL2||'',urgency:item.urgency||'',risk:item.risk||'M',issueCodes:(item.issueCodes||[]).join('、'),expectedDirectRecovery:Number(item.expectedDirectRecovery||0),expectedCostRecovery:Number(item.expectedCostRecovery||0),actualDirectRecovery:Number(item.actualDirectRecovery||0),actualCostRecovery:Number(item.actualCostRecovery||0),recoveryPeriod:item.recoveryPeriod||'',notes:(item as any).notes||''});editingTask.value=true;transitionAction.value='';error.value=''}
async function submitTaskEdit(){if(!taskRecord.value)return;busy.value=true;error.value='';try{const result=await auditRepository.updateRectification(taskRecord.value.code,{...taskEdit});taskRecord.value=result.data.record;editingTask.value=false;emit('submitted',{kind:'taskUpdated',record:result.data.record})}catch(e){error.value=message(e)}finally{busy.value=false}}
async function checkClosure(){if(!props.selectedProject)return;closureLoading.value=true;error.value='';try{const result=await auditRepository.closureCheck(props.selectedProject.code);closure.value=result.data}catch(e){error.value=message(e)}finally{closureLoading.value=false}}
function fillIssue(){const item=props.selectedIssue;if(!item)return;Object.assign(issueDetail,{auditor:item.auditor||'',riskL1:item.riskL1==='待完善'?'':item.riskL1||'',riskL2:item.riskL2==='待完善'?'':item.riskL2||'',riskL3:item.riskL3||'',departmentL1:item.departmentL1&&item.departmentL1!=='待完善'?item.departmentL1:(item.department==='待完善'?'':(item.department||'').split(/[、,，]/)[0]||''),departmentL2:item.departmentL2||'',detail:item.detail||'',loss:item.loss||0,recoverable:item.recoverable||0,remark:''});Object.assign(rectification,{title:`${item.summary}整改`,owner:'',auditor:item.auditor||'',dueDate:'',rectificationType:'流程整改',collaborators:'',departmentL1:item.departmentL1&&item.departmentL1!=='待完善'?item.departmentL1:'',departmentL2:item.departmentL2||'',urgency:'',risk:item.risk||'M',expectedDirectRecovery:0,expectedCostRecovery:0,notes:''})}
function resetIssueForm(){Object.assign(issue,{projectCode:defaultProjectCode(),risk:'M',foundAt:today,summary:'',auditor:'',riskL1:'',riskL2:'',riskL3:'',departmentL1:'',departmentL2:'',detail:'',loss:0,recoverable:0});issueMode.value='quick'}
function resetRectificationForm(){Object.assign(rectification,{title:'',owner:'',auditor:'',dueDate:'',rectificationType:'流程整改',collaborators:'',departmentL1:'',departmentL2:'',urgency:'',risk:'M',expectedDirectRecovery:0,expectedCostRecovery:0,notes:''});standaloneTask.projectCode=defaultProjectCode();standaloneTask.issueCodes=''}
function formatTime(value:string){return new Date(value).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'})}
watch(()=>props.action,value=>{error.value='';editingTask.value=false;taskRecord.value=props.selectedTask?{...props.selectedTask}:null;recoveryRecord.value=props.selectedRecovery?{...props.selectedRecovery}:null;if(value==='issues')resetIssueForm();if(value==='recovery')recovery.projectCode=defaultProjectCode();if(value==='task'||value==='rectifications')resetRectificationForm();if(value==='issueComplete'||value==='issueRectification')fillIssue();if(value==='closure')checkClosure()},{immediate:true})
</script>

<style scoped>
.workflow-panel{position:relative}.steps{display:flex;padding:18px 24px 4px}.steps button{position:relative;flex:1;border:0;color:#8a999b;background:transparent}.steps button:after{content:'';position:absolute;top:15px;right:50%;left:-50%;height:2px;background:#dfe9e7}.steps button:first-child:after{display:none}.steps i{position:relative;z-index:1;width:30px;height:30px;display:grid;margin:auto;place-items:center;border:2px solid #dfe9e7;border-radius:50%;font-style:normal;background:white}.steps span{display:block;margin-top:6px;font-size:12px}.steps .active i,.steps .done i{border-color:var(--linsy-vitality-strong);color:white;background:var(--linsy-immersive)}.steps .done:after,.steps .active:after{background:var(--linsy-vitality-strong)}.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:15px;padding:22px 24px;min-height:290px}.form-grid.compact{min-height:auto}.review{padding:22px 24px;min-height:290px}.review dl{display:grid;grid-template-columns:1fr 1fr;gap:10px}.review dl div{padding:11px;border-radius:10px;background:white}.review dt{color:var(--color-text-tertiary);font-size: 12px}.review dd{margin:6px 0 0;font-size:13px}.review p,.tip{color:#96681f;background:#fff4df}.review p{padding:10px;border-radius:9px}.tip{display:flex;gap:10px;align-items:flex-start;margin:20px 24px 0;padding:12px;border-radius:10px}.tip span{flex:1;font-size:12px}.mode-switch{flex:0 0 auto;padding:6px 10px;border:1px solid rgba(150,104,31,.25);border-radius:8px;color:#96681f;font-size: 12px;background:rgba(255,255,255,.7);cursor:pointer}.workflow-panel footer{display:flex;justify-content:flex-end;gap:8px;padding:14px 20px;border-top:1px solid var(--color-border);background:white}.workflow-panel footer button,.task-actions button,.transition-form button{padding:9px 14px;border:1px solid var(--color-border);border-radius:9px;background:white}.primary{border-color:var(--linsy-immersive)!important;color:white;background:var(--linsy-immersive)!important}.workflow-panel button:disabled{opacity:.55}.entity-summary,.task-summary{padding:20px 24px 8px}.entity-summary span,.task-summary span{color:var(--linsy-vitality-strong);font-size:12px}.entity-summary h3,.task-summary h3{margin:6px 0}.entity-summary p,.task-summary p{color:var(--color-text-secondary);font-size:12px}.entity-summary>b,.task-summary b{display:inline-block;padding:4px 8px;border-radius:7px;color:var(--linsy-immersive);font-size: 12px;background:var(--linsy-vitality-soft)}.edit-cta{display:flex;align-items:center;justify-content:space-between;gap:14px;margin:8px 24px 12px;padding:14px 16px;border:1px solid rgba(0,88,109,.14);border-radius:12px;background:linear-gradient(135deg,#f3fffc,#e8f8f4)}.edit-cta strong,.edit-cta span{display:block}.edit-cta strong{color:var(--linsy-immersive-deep);font-size:13px}.edit-cta span{margin-top:4px;color:var(--color-text-secondary);font-size:12px;line-height:1.5}.edit-btn{flex:0 0 auto;min-width:112px;height:40px;padding:0 16px;border:0;border-radius:10px;color:white;font-weight:700;background:var(--linsy-immersive);box-shadow:0 8px 18px rgba(0,88,109,.18);cursor:pointer}.edit-btn:hover{filter:brightness(1.05)}.money-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:4px 24px 10px}.money-grid label{padding:10px;border-radius:10px;background:white}.money-grid span,.money-grid strong{display:block}.money-grid span{color:var(--color-text-tertiary);font-size: 12px}.money-grid strong{margin-top:6px;font-size:13px}.task-actions{display:flex;flex-wrap:wrap;gap:8px;padding:8px 24px 14px}.task-actions button{color:var(--linsy-immersive)}.batch-list{display:grid;gap:6px;max-height:150px;overflow:auto;margin:8px 24px;padding:10px;border-radius:10px;background:white}.batch-list span{display:grid;grid-template-columns:110px 1fr auto;gap:8px;padding:7px;border-bottom:1px solid var(--color-border);font-size: 12px}.batch-list em{font-style:normal;color:var(--linsy-immersive)}.transition-form{display:grid;grid-template-columns:1fr 2fr;gap:12px;margin:0 24px 14px;padding:14px;border:1px solid #bce8df;border-radius:12px;background:#f2fffb}.transition-form>div{grid-column:1/-1;display:flex;justify-content:flex-end;gap:8px}.timeline{max-height:190px;overflow:auto;margin:0 24px;padding:15px;border-radius:12px;background:white}.timeline h4{margin:0 0 13px}.timeline article{display:flex;gap:11px}.timeline article>i{width:8px;height:8px;margin-top:6px;border-radius:50%;background:var(--linsy-vitality-strong)}.timeline article div{flex:1;padding-bottom:13px;border-left:1px solid #dce7e5}.timeline b,.timeline time{margin-left:10px}.timeline time{color:var(--color-text-tertiary);font-size: 12px}.timeline p{margin:6px 0 0 10px}.empty{padding:16px;color:var(--color-text-tertiary);text-align:center}.progress-form{padding:13px 24px}.progress-form label{display:block;margin-bottom:6px;font-size:12px}.progress-form textarea{width:100%;padding:10px;border:1px solid var(--color-border);border-radius:9px}.progress-form small{float:right;color:var(--color-text-tertiary)}.loading,.placeholder{padding:70px 24px;text-align:center}.closure,.import-schema{padding:22px 24px}.closure>div{display:flex;justify-content:space-between;padding:16px;border-radius:12px}.closure .pass{color:#087f6d;background:#e2fbf5}.closure .blocked{color:#a6651a;background:#fff1dc}.closure section{display:grid;gap:8px;margin-top:13px}.closure section button{display:grid;grid-template-columns:48px 1fr auto;align-items:center;gap:9px;padding:11px;border:1px solid var(--color-border);border-radius:10px;text-align:left;background:white}.closure em{padding:4px;border-radius:6px;text-align:center;font-size: 12px;font-style:normal;background:var(--linsy-immersive-soft)}.closure span b{display:block}.closure small{color:#a6651a}.error{position:sticky;right:20px;bottom:62px;left:20px;margin:0 20px;padding:9px 12px;border-radius:8px;color:#b63843;background:#ffecef}.placeholder p{color:var(--color-text-secondary)}
@media(max-width:700px){.steps span{display:none}.form-grid,.review dl,.transition-form,.money-grid{grid-template-columns:1fr}.edit-cta{align-items:flex-start;flex-direction:column}.edit-btn{width:100%}}
</style>
