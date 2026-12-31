<template>
  <div class="audit-page">
    <header class="audit-hero">
      <div>
        <p>AUDIT PROJECT WORKSPACE</p>
        <h1>{{ pageTitle }}</h1>
        <span>{{ pageDescription }}</span>
      </div>
      <div class="hero-actions">
        <button v-if="canWrite" type="button" @click="openAction('import')"><el-icon><Upload /></el-icon>导入原台账</button>
        <button v-if="canWrite" class="primary" type="button" @click="openAction(mode)"><el-icon><Plus /></el-icon>{{ actionLabel }}</button>
      </div>
    </header>

    <div class="data-notice" :class="{ warning: dataNoticeTone === 'warning' }">
      <span>{{ dataNotice }}</span>
      <small>{{ workspaceScope === 'self' ? '当前账号仅展示本人负责或参与的审计项目' : '当前账号可查看全部审计项目' }}{{ liveSummary ? ` · ${liveSummary.projectCount} 个项目` : '' }}</small>
    </div>

    <nav class="module-tabs" aria-label="审计业务模块">
      <button v-for="tab in tabs" :key="tab.mode" type="button" :class="{ active: mode === tab.mode }" @click="goMode(tab.path)">
        <el-icon><component :is="tab.icon" /></el-icon><span>{{ tab.label }}</span><b>{{ tab.count }}</b>
      </button>
    </nav>

    <section class="audit-kpis">
      <article v-for="metric in displayMetrics" :key="metric.label">
        <span>{{ metric.label }}</span><strong>{{ metric.value }}</strong><small>{{ metric.note }}</small><i :class="metric.tone"></i>
      </article>
    </section>

    <div v-if="inheritedFilterText" class="data-notice">
      <span>{{ inheritedFilterText }}</span>
      <button type="button" @click="clearInheritedFilters">清除看板条件</button>
    </div>

    <section v-if="mode !== 'projects'" class="context-bar">
      <div>
        <span>当前项目</span>
        <el-select
          :model-value="contextProjectCode"
          filterable
          clearable
          placeholder="搜索或选择全部项目"
          style="width: 320px"
          @change="(val: string | undefined) => onContextProjectChange(val || '')"
        >
          <el-option label="全部项目" value="" />
          <el-option
            v-for="project in projects"
            :key="project.code"
            :label="`${project.code} · ${project.name}`"
            :value="project.code"
          />
        </el-select>
        <em v-if="selectedProject">负责人 {{ displayPersonName(selectedProject.owner) || '未指定' }} · {{ selectedProject.status }}</em>
      </div>
      <div>
        <button v-if="contextProjectCode" type="button" @click="goMode('/audit/projects')">进入项目工作台</button>
        <button v-if="contextProjectCode" type="button" @click="clearProjectContext">查看全部</button>
      </div>
    </section>

    <template v-if="mode === 'projects'">
      <section class="workbench-grid">
        <div class="project-browser">
          <div class="section-head">
            <div><h2>审计项目</h2><p>以项目定位，再办理问题、整改与挽损</p></div>
            <el-input v-model="query" clearable :prefix-icon="Search" placeholder="搜索编码/名称/负责人" style="width: 220px" />
          </div>
          <div class="project-filters">
            <button v-for="item in projectFilterOptions" :key="item" type="button" :class="{ active: projectFilter === item }" @click="projectFilter = item">{{ item }}</button>
          </div>
          <div class="project-list">
            <button
              v-for="project in filteredProjects"
              :key="project.code"
              type="button"
              :class="{ active: selectedProject?.code === project.code }"
              @click="selectProject(project)"
            >
              <span class="project-top"><b>{{ project.code }}</b><em :class="statusClass(project.status)">{{ project.status }}</em></span>
              <strong>{{ project.name }}</strong>
              <span class="project-meta">{{ project.type || '未分类' }} · {{ project.level || '-' }}级 · 问题 {{ project.issueCount }} · 整改逾期 {{ overdueTaskCount(project.code) }}</span>
              <span class="progress"><i><em :style="{ width: `${project.progress}%` }"></em></i><b>{{ project.progress }}%</b></span>
              <span class="project-foot"><i>{{ displayPersonInitials(project.owner) }}</i>{{ displayPersonName(project.owner) || '未指定' }}<em>{{ project.endDate || '未排期' }}</em></span>
            </button>
            <div v-if="!filteredProjects.length" class="empty-state">没有匹配的项目，试试调整筛选条件。</div>
          </div>
        </div>

        <article v-if="selectedProject" class="project-detail">
          <header>
            <div>
              <span>{{ selectedProject.code }}</span>
              <h2>{{ selectedProject.name }}</h2>
              <p>{{ selectedProject.summary || '暂无项目概述' }}</p>
            </div>
            <div>
              <button v-if="canWrite && selectedProject.statusCode === 'draft'" type="button" @click="changeProjectStatus('activate', '启动项目')">启动项目</button>
              <button v-if="canWrite && selectedProject.statusCode === 'active'" type="button" @click="changeProjectStatus('submit_close', '提交结项')">提交结项</button>
              <button v-if="canWrite && selectedProject.statusCode === 'closing'" type="button" @click="changeProjectStatus('approve_close', '批准结项')">批准结项</button>
              <button type="button" @click="openAction('closure')">结项检查</button>
              <button v-if="canWrite && !['closed', 'cancelled'].includes(selectedProject.statusCode)" type="button" @click="toggleEdit"><el-icon><Edit /></el-icon>{{ editing ? '退出编辑' : '在线编辑' }}</button>
              <button v-if="canWrite" class="primary" type="button" @click="openAction('issues')"><el-icon><Tickets /></el-icon>登记问题</button>
            </div>
          </header>
          <div class="project-facts">
            <label><span>项目负责人</span><input v-if="editing" v-model="selectedProject.owner" /><strong v-else>{{ displayPersonName(selectedProject.owner) || '未指定' }}</strong></label>
            <label><span>项目成员</span><input v-if="editing" v-model="selectedProject.members" /><strong v-else>{{ displayPersonName(selectedProject.members) || '未指定' }}</strong></label>
            <label><span>覆盖部门</span><input v-if="editing" v-model="selectedProject.departments" /><strong v-else>{{ selectedProject.departments || '未指定' }}</strong></label>
            <label><span>计划结项</span><input v-if="editing" v-model="selectedProject.endDate" type="date" /><strong v-else>{{ selectedProject.endDate || '未排期' }}</strong></label>
          </div>
          <div v-if="editing" class="editing-bar"><span>正在编辑项目主档，保存后将记录修改人和时间。</span><button type="button" :disabled="saving" @click="saveInline">{{ saving ? '正在保存…' : '保存修改' }}</button></div>

          <nav class="detail-tabs">
            <button v-for="item in detailTabs" :key="item" type="button" :class="{ active: detailTab === item }" @click="setDetailTab(item)">{{ item }}</button>
          </nav>

          <div v-if="detailTab === '项目概览'" class="detail-overview">
            <section>
              <div class="section-head"><div><h3>执行进度</h3><p>项目任务和问题闭环情况</p></div><b>{{ selectedProject.progress }}%</b></div>
              <div class="milestones">
                <span v-for="(step, index) in ['立项', '方案确认', '现场实施', '问题确认', '报告出具', '结项归档']" :key="step" :class="{ done: index < selectedProject.stage, current: index === selectedProject.stage }">
                  <i>{{ index + 1 }}</i><em>{{ step }}</em>
                </span>
              </div>
              <div class="todo-strip">
                <article><span>待完善问题</span><strong>{{ projectIssues.filter(i => i.status === 'pending_detail').length }}</strong></article>
                <article><span>整改逾期</span><strong>{{ overdueTaskCount(selectedProject.code) }}</strong></article>
                <article><span>整改跟进中</span><strong>{{ projectTasks.filter(t => t.statusCode === 'in_progress').length }}</strong></article>
                <article><span>本项目挽损</span><strong>¥{{ Number(selectedProject.directRecovery || 0).toLocaleString() }}</strong></article>
              </div>
            </section>
            <section class="value-panel">
              <h3>项目成果</h3>
              <div>
                <span><small>问题总数</small><strong>{{ selectedProject.issueCount }}</strong></span>
                <span><small>整改任务</small><strong>{{ selectedProject.taskCount }}</strong></span>
                <span><small>实际直接挽损</small><strong>¥{{ selectedProject.directRecovery }}</strong></span>
                <span><small>实际降本挽损</small><strong>¥{{ selectedProject.costRecovery }}</strong></span>
              </div>
            </section>
          </div>

          <div v-else-if="detailTab === '关联问题'" class="linked-list">
            <div class="inline-toolbar">
              <div class="mini-filters">
                <button type="button" :class="{ active: issueRiskFilter === 'all' }" @click="issueRiskFilter = 'all'">全部</button>
                <button type="button" :class="{ active: issueRiskFilter === 'H' }" @click="issueRiskFilter = 'H'">高风险</button>
                <button type="button" :class="{ active: issueRiskFilter === 'pending' }" @click="issueRiskFilter = 'pending'">待完善</button>
              </div>
              <button class="primary" type="button" @click="openAction('issues')">登记问题</button>
            </div>
            <button v-for="issue in visibleProjectIssues" :key="issue.code" type="button" @click="openIssueInContext(issue)">
              <em :class="issue.risk === 'H' ? 'high' : 'medium'">{{ issue.risk }}</em>
              <span><strong>{{ issue.summary }}</strong><small>{{ issue.code }} · {{ issue.department || '未标明部门' }} · {{ issueStatusLabel(issue) }}</small></span>
              <el-icon><ArrowRight /></el-icon>
            </button>
            <div v-if="!visibleProjectIssues.length" class="empty-state">该项目暂无匹配问题。</div>
          </div>

          <div v-else-if="detailTab === '整改任务'" class="linked-list">
            <div class="inline-toolbar">
              <div class="mini-filters">
                <button type="button" :class="{ active: taskStatusFilter === 'all' }" @click="taskStatusFilter = 'all'">全部</button>
                <button type="button" :class="{ active: taskStatusFilter === 'overdue' }" @click="taskStatusFilter = 'overdue'">已逾期</button>
                <button type="button" :class="{ active: taskStatusFilter === 'in_progress' }" @click="taskStatusFilter = 'in_progress'">整改跟进</button>
                <button type="button" :class="{ active: taskStatusFilter === 'completed' }" @click="taskStatusFilter = 'completed'">整改闭环</button>
              </div>
              <button class="primary" type="button" @click="openAction('task')">新增整改</button>
            </div>
            <button v-for="task in visibleProjectTasks" :key="task.code" type="button" @click="selectedTask = task; openAction('taskDetail')">
              <em class="task">{{ task.status.slice(0, 1) }}</em>
              <span><strong>{{ task.title }}</strong><small>{{ task.code }} · {{ displayPersonName(task.owner) || '未指定' }} · {{ task.dueDate || '未排期' }} · {{ taskRecoveryLabel(task) }}</small></span>
              <b>{{ task.status }}</b>
            </button>
            <div v-if="!visibleProjectTasks.length" class="empty-state">该项目暂无匹配整改任务。</div>
          </div>

          <div v-else-if="detailTab === '挽损成果'" class="linked-list">
            <div class="inline-toolbar">
              <span class="hint">本项目挽损 {{ projectRecoveries.length }} 笔</span>
              <button class="primary" type="button" @click="openAction('recovery')">登记挽损</button>
            </div>
            <button v-for="item in projectRecoveries" :key="item.code" type="button" @click="selectedRecovery = item; openAction('recoveryDetail')">
              <em class="task">挽</em>
              <span><strong>{{ item.typeLabel }} · ¥{{ Number(item.amount).toLocaleString() }}</strong><small>{{ item.code }} · {{ item.period || '未分月' }} · {{ item.status }}</small></span>
              <el-icon><ArrowRight /></el-icon>
            </button>
            <div v-if="!projectRecoveries.length" class="empty-state">该项目暂无挽损记录。</div>
          </div>

          <AuditAttachmentPanel v-else-if="detailTab === '文档与底稿'" object-type="project" :object-code="selectedProject.code" :attachments="attachments" @uploaded="handleAttachment" />
          <div v-else class="document-area"><el-icon :size="34"><FolderOpened /></el-icon><h3>操作记录</h3><p>立项、问题确认、整改流转、成果复核和附件版本操作会统一形成审计日志。</p></div>
        </article>
        <article v-else class="project-detail empty-panel"><div class="empty-state">请选择左侧项目开始办理。</div></article>
      </section>
    </template>

    <template v-else-if="mode === 'issues'">
      <section class="issue-workbench">
        <div class="issue-list-panel">
          <div class="section-head">
            <div><h2>问题清单</h2><p>共 {{ filteredIssues.length }} 条{{ contextProjectCode ? '（已按项目过滤）' : '' }}</p></div>
            <label><el-icon><Search /></el-icon><input v-model="query" placeholder="搜索问题/部门/人员" /></label>
          </div>
          <div class="mini-filters padded">
            <button type="button" :class="{ active: peopleView === 'all' }" @click="peopleView = 'all'">全部人员</button>
            <button type="button" :class="{ active: peopleView === 'mine' }" @click="peopleView = 'mine'">我参与</button>
            <button type="button" :class="{ active: issueRiskFilter === 'H' }" @click="issueRiskFilter = issueRiskFilter === 'H' ? 'all' : 'H'">高风险</button>
            <button type="button" :class="{ active: issueRiskFilter === 'pending' }" @click="issueRiskFilter = issueRiskFilter === 'pending' ? 'all' : 'pending'">待完善</button>
            <button type="button" :class="{ active: issueLinkFilter === 'linked' }" @click="issueLinkFilter = issueLinkFilter === 'linked' ? 'all' : 'linked'">已关联整改</button>
            <button type="button" :class="{ active: issueLinkFilter === 'unlinked' }" @click="issueLinkFilter = issueLinkFilter === 'unlinked' ? 'all' : 'unlinked'">未关联整改</button>
          </div>
          <button v-for="issue in filteredIssues" :key="issue.code" type="button" :class="{ active: selectedIssue?.code === issue.code }" @click="selectedIssue = issue; syncIssueRoute(issue)">
            <em :class="issue.risk === 'H' ? 'high' : 'medium'">{{ issue.risk }}</em>
            <span><strong>{{ issue.summary }}</strong><small>{{ issue.projectName }}</small><i>{{ issue.department }} · {{ issue.auditor }}</i></span>
          </button>
          <div v-if="!filteredIssues.length" class="empty-state">没有匹配问题。</div>
        </div>
        <article v-if="selectedIssue" class="issue-detail">
          <header>
            <div><span>{{ selectedIssue.code }} · {{ selectedIssue.projectCode }}</span><h2>{{ selectedIssue.summary }}</h2></div>
            <div class="issue-actions">
              <button type="button" class="ghost" @click="focusProject(selectedIssue.projectCode)"><el-icon><FolderOpened /></el-icon>定位项目</button>
              <button v-if="canWrite && selectedIssue.status === 'pending_detail'" type="button" class="soft" @click="openAction('issueComplete')"><el-icon><Edit /></el-icon>完善问题</button>
              <button v-if="canWrite && selectedIssue.status === 'closed'" type="button" class="soft" @click="changeIssueStatus('reopen', '重新打开')"><el-icon><RefreshRight /></el-icon>重新打开</button>
              <button v-else-if="canWrite && selectedIssue.status !== 'pending_detail'" type="button" class="warn" title="确认无需继续跟进时关闭；若有未完成整改任务，系统会拦截" @click="changeIssueStatus('close', '关闭问题')"><el-icon><CircleClose /></el-icon>办结关闭</button>
              <button v-if="canWrite" class="primary" type="button" @click="openAction('issueRectification')"><el-icon><Plus /></el-icon>生成整改任务</button>
            </div>
          </header>
          <p class="issue-action-hint">「办结关闭」表示该问题已确认完毕、无需继续跟进；关联整改必须先闭环或中止。关闭后可随时重新打开。</p>
          <div class="issue-tags">
            <b>{{ selectedIssue.risk === 'H' ? '高风险' : selectedIssue.risk === 'L' ? '低风险' : '中风险' }}</b>
            <span>{{ issueStatusLabel(selectedIssue) }}</span>
            <span>{{ selectedIssue.riskL1 }}</span>
            <span>{{ selectedIssue.riskL2 }}</span>
            <span>{{ selectedIssue.department }}</span>
          </div>
          <section><h3>问题详情</h3><textarea v-model="selectedIssue.detail" :readonly="!canWrite || selectedIssue.status === 'closed'"></textarea></section>
          <div class="issue-amounts">
            <label><span>损失 / 不利影响金额</span><input v-model="selectedIssue.loss" type="number" :readonly="!canWrite || selectedIssue.status === 'closed'" /><em>元</em></label>
            <label><span>预计可挽损金额</span><input v-model="selectedIssue.recoverable" type="number" :readonly="!canWrite || selectedIssue.status === 'closed'" /><em>元</em></label>
          </div>
          <footer>
            <button v-if="canWrite && selectedIssue.status !== 'closed'" type="button" :disabled="saving" @click="saveIssueDraft">{{ saving ? '正在保存…' : '保存修改' }}</button>
            <button v-if="canWrite" class="primary" type="button" @click="openAction('issueComplete')">校验并确认</button>
          </footer>
        </article>
      </section>
    </template>

    <template v-else-if="mode === 'rectifications'">
      <section class="kanban-head">
        <div>
          <h2>整改任务看板</h2>
          <p>{{ contextProjectCode ? `当前聚焦项目 ${contextProjectCode}` : '跨项目督办视图；建议先选项目再办理。' }}</p>
        </div>
        <div>
          <div class="mini-filters">
            <button type="button" :class="{ active: peopleView === 'all' }" @click="peopleView = 'all'">全部人员</button>
            <button type="button" :class="{ active: peopleView === 'follow' }" @click="peopleView = 'follow'">我跟进</button>
            <button type="button" :class="{ active: peopleView === 'mine' }" @click="peopleView = 'mine'">我负责</button>
            <button type="button" :class="{ active: taskRiskFilter === 'H' }" @click="taskRiskFilter = taskRiskFilter === 'H' ? 'all' : 'H'">高风险</button>
            <button type="button" :class="{ active: taskStatusFilter === 'overdue' }" @click="taskStatusFilter = taskStatusFilter === 'overdue' ? 'all' : 'overdue'">仅逾期</button>
            <button type="button" :class="{ active: taskLinkFilter === 'linked' }" @click="taskLinkFilter = taskLinkFilter === 'linked' ? 'all' : 'linked'">已关联问题</button>
            <button type="button" :class="{ active: taskLinkFilter === 'unlinked' }" @click="taskLinkFilter = taskLinkFilter === 'unlinked' ? 'all' : 'unlinked'">未关联问题</button>
          </div>
          <button type="button" :class="{ selected: batchMode }" @click="batchMode = !batchMode">{{ batchMode ? '退出批量' : '批量处理' }}</button>
          <button v-if="selectedTaskCodes.length" class="primary" type="button" @click="openAction('batchTask')">处理已选 {{ selectedTaskCodes.length }} 项</button>
          <button class="primary" type="button" @click="openAction('task')"><el-icon><Plus /></el-icon>新增整改任务</button>
        </div>
      </section>
      <section class="kanban">
        <article v-for="column in taskColumns" :key="column.statusCode">
          <header><span><i :class="column.tone"></i>{{ column.status }}</span><b>{{ filteredTasks.filter(t => t.statusCode === column.statusCode).length }}</b></header>
          <div>
            <button
              v-for="task in filteredTasks.filter(t => t.statusCode === column.statusCode)"
              :key="task.code"
              type="button"
              :class="{ checked: selectedTaskCodes.includes(task.code) }"
              @click="batchMode ? toggleTask(task.code) : (selectedTask = task, openAction('taskDetail'))"
            >
              <input v-if="batchMode" type="checkbox" :checked="selectedTaskCodes.includes(task.code)" tabindex="-1" />
              <span>{{ task.code }}</span>
              <strong>{{ task.title }}</strong>
              <small>{{ task.projectName }}</small>
              <small class="money">{{ taskRecoveryLabel(task) }}</small>
              <em><i>{{ displayPersonInitials(task.owner) }}</i>{{ displayPersonName(task.owner) || '未指定' }}<b>{{ task.dueDate || '未排期' }}</b></em>
              <label><i :style="{ width: `${task.progress}%` }"></i></label>
            </button>
            <button class="add-card" type="button" @click="openAction('task')"><el-icon><Plus /></el-icon>添加任务</button>
          </div>
        </article>
      </section>
    </template>

    <template v-else>
      <section class="recovery-grid">
        <article class="recovery-chart">
          <div class="section-head"><div><h2>月度挽损趋势</h2><p>直接挽损与降本挽损</p></div><button type="button">2026年度</button></div>
          <div class="recovery-bars">
            <span v-for="item in recoveryMonths" :key="item.month">
              <i><em :style="{ height: barHeight(item.direct) }"></em><b :style="{ height: barHeight(item.cost) }"></b></i>
              <small>{{ monthLabel(item.month) }}</small>
            </span>
          </div>
        </article>
        <article class="recovery-rank">
          <h2>项目成果排名</h2>
          <button v-for="(p, index) in rankedProjects" :key="p.code" type="button" @click="focusProject(p.code)">
            <b>{{ index + 1 }}</b>
            <span><strong>{{ p.name }}</strong><small>{{ displayPersonName(p.owner) || '未指定' }} · {{ p.code }}</small></span>
            <em>¥{{ Number(p.directRecovery).toLocaleString() }}</em>
          </button>
        </article>
      </section>
      <section class="recovery-table">
        <div class="section-head">
          <div><h2>挽损记录明细</h2><p>{{ contextProjectCode ? `已按项目 ${contextProjectCode} 过滤` : '业务确认、审计复核与证据版本统一留痕' }}</p></div>
          <button class="primary" type="button" @click="openAction('recovery')"><el-icon><Plus /></el-icon>登记挽损</button>
        </div>
        <table>
          <thead><tr><th>成果编号</th><th>项目名称</th><th>月份</th><th>成果类型</th><th>金额</th><th>确认依据</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="item in filteredRecoveries" :key="item.code">
              <td>{{ item.code }}</td><td>{{ item.projectName }}</td><td>{{ item.period }}</td><td>{{ item.typeLabel }}</td>
              <td>¥{{ Number(item.amount).toLocaleString() }}</td><td><span class="file-chip">{{ item.basis }}</span></td>
              <td><b class="recovery-status">{{ item.status }}</b></td>
              <td><button type="button" @click="selectedRecovery = item; openAction('recoveryDetail')">办理 / 查看</button></td>
            </tr>
          </tbody>
        </table>
        <div v-if="!filteredRecoveries.length" class="empty-state">没有匹配的挽损记录。</div>
      </section>
    </template>

    <Teleport to="body">
      <Transition name="modal">
        <div v-if="modalOpen" class="modal-layer">
          <button class="modal-mask" type="button" @click="modalOpen = false"></button>
          <section class="action-modal" role="dialog" aria-modal="true" aria-labelledby="audit-action-title">
            <header>
              <div><span>AUDIT ONLINE ACTION</span><h2 id="audit-action-title">{{ modalTitle }}</h2><p>在线办理结果将实时写入审监平台并完整留痕</p></div>
              <button type="button" @click="modalOpen = false"><el-icon><Close /></el-icon></button>
            </header>
            <AuditWorkflowPanel
              :action="actionType"
              :projects="projects"
              :selected-project="contextProject || selectedProject || projects[0] || null"
              :selected-task="selectedTask"
              :selected-tasks="selectedTasks"
              :selected-issue="selectedIssue"
              :selected-recovery="selectedRecovery"
              :attachments="attachments"
              @close="modalOpen = false"
              @submitted="onWorkflowSubmitted"
              @locate="locateBlocker"
            />
          </section>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, CircleCheck, CircleClose, Close, Coin, DataAnalysis, Document, Edit, FolderOpened, List, Plus, RefreshRight, Search, Tickets, Upload } from '@element-plus/icons-vue'
import { auditRepository, type AuditAttachment, type AuditIssue, type AuditProject, type AuditRecovery, type AuditSummary, type AuditTask } from '@/api/audit'
import AuditWorkflowPanel from '@/components/audit/AuditWorkflowPanel.vue'
import AuditAttachmentPanel from '@/components/audit/AuditAttachmentPanel.vue'
import { authStore } from '@/stores/auth'
import { confirmAction, notifyMessage } from '@/utils/feedback'
import { useDialogEsc } from '@/composables/useDialogEsc'
import { displayPersonInitials, displayPersonName } from '@/utils/personName'
import { ElMessageBox } from 'element-plus'

type AuditMode = 'projects' | 'issues' | 'rectifications' | 'recoveries'
type PeopleView = 'all' | 'mine' | 'follow'
type IssueRiskFilter = 'all' | 'H' | 'M' | 'L' | 'pending'
type LinkFilter = 'all' | 'linked' | 'unlinked'
type TaskStatusFilter = 'all' | 'overdue' | 'in_progress' | 'completed'
type TaskRiskFilter = 'all' | 'H'

const props = defineProps<{ mode: AuditMode }>()
const router = useRouter()
const route = useRoute()

const query = ref('')
const projectFilter = ref('全部项目')
const peopleView = ref<PeopleView>('all')
const issueRiskFilter = ref<IssueRiskFilter>('all')
const issueLinkFilter = ref<LinkFilter>('all')
const taskStatusFilter = ref<TaskStatusFilter>('all')
const taskRiskFilter = ref<TaskRiskFilter>('all')
const taskLinkFilter = ref<LinkFilter>('all')
const detailTab = ref('项目概览')
const editing = ref(false)
const saving = ref(false)
const canWrite = computed(() => authStore.can('audit:workspace:write'))
const projectSnapshot = ref<{ owner: string; members: string; departments: string; endDate: string } | null>(null)
const modalOpen = ref(false)
const modalTitle = ref('新增记录')
const actionType = ref('')
const toast = ref('')
const batchMode = ref(false)
const selectedTaskCodes = ref<string[]>([])
let toastTimer: number | undefined

const dataNotice = ref('正在加载审计业务数据…')
const dataNoticeTone = ref('normal')
const workspaceScope = ref<'all' | 'self'>('all')
const liveSummary = ref<AuditSummary | null>(null)
const tabs = shallowRef([
  { mode: 'projects', label: '审计项目列表', path: '/audit/projects', count: 0, icon: Document },
  { mode: 'issues', label: '审计问题列表', path: '/audit/issues', count: 0, icon: Tickets },
  { mode: 'rectifications', label: '审计整改台账', path: '/audit/rectifications', count: 0, icon: List },
  { mode: 'recoveries', label: '审计挽损台账', path: '/audit/recoveries', count: 0, icon: Coin },
  { mode: 'dashboard', label: '审计管理看板', path: '/audit/dashboard', count: 0, icon: DataAnalysis },
])

const projects = ref<AuditProject[]>([])
const issues = ref<AuditIssue[]>([])
const tasks = ref<AuditTask[]>([])
const recoveries = ref<AuditRecovery[]>([])
const attachments = ref<AuditAttachment[]>([])
const selectedProject = ref<AuditProject | null>(null)
const selectedIssue = ref<AuditIssue | null>(null)
const selectedTask = ref<AuditTask | null>(null)
const selectedRecovery = ref<AuditRecovery | null>(null)
const recoveryMonths = ref<Array<{ month: string; direct: number; cost: number }>>([])

const projectFilterOptions = ['全部项目', '我负责', '我参与', '进行中', '临期逾期', '已结项']
const detailTabs = ['项目概览', '关联问题', '整改任务', '挽损成果', '文档与底稿', '操作记录']
const taskColumns = [
  { status: '待开始', statusCode: 'pending', tone: 'gray' },
  { status: '整改跟进', statusCode: 'in_progress', tone: 'blue' },
  { status: '待复核', statusCode: 'reviewing', tone: 'orange' },
  { status: '已逾期', statusCode: 'overdue', tone: 'orange' },
  { status: '整改闭环', statusCode: 'completed', tone: 'green' },
  { status: '整改中止', statusCode: 'cancelled', tone: 'gray' },
]

const currentUserName = computed(() => authStore.state.user?.name || '')
const today = computed(() => new Date().toISOString().slice(0, 10))
const contextProjectCode = computed(() => {
  if (typeof route.query.project === 'string' && route.query.project) return route.query.project
  if (route.query.scope === 'all' || props.mode !== 'projects') return ''
  return selectedProject.value?.code || ''
})
const contextProject = computed(() => projects.value.find(item => item.code === contextProjectCode.value) || null)
const selectedTasks = computed(() => tasks.value.filter(item => selectedTaskCodes.value.includes(item.code)))
const linkedIssueCodes = computed(() => {
  const codes = new Set<string>()
  tasks.value.forEach((task) => (task.issueCodes || []).forEach(code => codes.add(code)))
  return codes
})
const recoveryScale = computed(() => Math.max(1, ...recoveryMonths.value.flatMap(item => [Number(item.direct) || 0, Number(item.cost) || 0])))
const rankedProjects = computed(() => projects.value.slice().sort((a, b) => Number(b.directRecovery) - Number(a.directRecovery)).slice(0, 5))

const pageTitle = computed(() => ({ projects: '审计项目列表', issues: '审计问题列表', rectifications: '审计整改台账', recoveries: '审计挽损台账' }[props.mode]))
const pageDescription = computed(() => ({
  projects: '先定位项目，再在项目内办理问题、整改、挽损和底稿。',
  issues: '默认查看当前权限范围内的全部问题；可按项目缩小范围。',
  rectifications: '整改状态口径对齐现用台账：整改跟进 / 整改闭环 / 整改中止。',
  recoveries: '按项目查看和登记直接挽损、降本挽损及确认依据。',
}[props.mode]))
const actionLabel = computed(() => ({ projects: '新建审计项目', issues: '登记审计问题', rectifications: '新增整改任务', recoveries: '登记挽损' }[props.mode]))

const displayMetrics = computed(() => {
  const s = liveSummary.value
  if (!s) {
    return [
      { label: '项目总数', value: String(projects.value.length), note: '当前权限范围', tone: 'blue' },
      { label: '问题总数', value: String(issues.value.length), note: '可按项目过滤', tone: 'orange' },
      { label: '整改任务', value: String(tasks.value.length), note: '跟进/闭环口径', tone: 'green' },
      { label: '挽损记录', value: String(recoveries.value.length), note: '直接与降本', tone: 'purple' },
    ]
  }
  const recovery = ((s.directRecovery + s.costRecovery) / 10000).toFixed(1)
  if (props.mode === 'projects') {
    return [
      { label: '项目总数', value: String(s.projectCount), note: `进行中 ${s.activeProjectCount} 项`, tone: 'blue' },
      { label: '问题总数', value: String(s.issueCount), note: `高风险 ${s.highRiskIssueCount} 项`, tone: 'orange' },
      { label: '整改任务', value: String(s.taskCount), note: `逾期 ${s.overdueTaskCount} 项`, tone: 'green' },
      { label: '累计挽损', value: `${recovery}万`, note: '直接与降本合计', tone: 'purple' },
    ]
  }
  if (props.mode === 'issues') {
    return [
      { label: '问题总数', value: String(filteredIssues.value.length), note: contextProjectCode.value ? '当前项目' : `覆盖 ${s.projectCoverageCount} 个项目`, tone: 'blue' },
      { label: '高风险问题', value: String(filteredIssues.value.filter(i => i.risk === 'H').length), note: `待完善 ${filteredIssues.value.filter(i => i.status === 'pending_detail').length} 项`, tone: 'orange' },
      { label: '已关联整改', value: String(filteredIssues.value.filter(issue => linkedIssueCodes.value.has(issue.code)).length), note: contextProjectCode.value ? '当前列表' : '当前权限范围', tone: 'green' },
      { label: '项目范围', value: String(s.projectCount), note: '按账号数据权限', tone: 'purple' },
    ]
  }
  if (props.mode === 'rectifications') {
    return [
      { label: '整改任务', value: String(filteredTasks.value.length), note: contextProjectCode.value ? '当前项目' : '当前权限范围', tone: 'blue' },
      { label: '已逾期', value: String(filteredTasks.value.filter(t => t.statusCode === 'overdue').length), note: '需优先跟进', tone: 'orange' },
      { label: '整改跟进', value: String(filteredTasks.value.filter(t => t.statusCode === 'in_progress').length), note: '推进中', tone: 'purple' },
      { label: '整改闭环率', value: `${s.taskCompletionRate}%`, note: '按任务数量计算', tone: 'green' },
    ]
  }
  return [
    { label: '累计直接挽损', value: `${(s.directRecovery / 10000).toFixed(1)}万`, note: '已确认金额', tone: 'blue' },
    { label: '累计降本挽损', value: `${(s.costRecovery / 10000).toFixed(1)}万`, note: '已确认金额', tone: 'green' },
    { label: '当前列表', value: String(filteredRecoveries.value.length), note: contextProjectCode.value ? '当前项目' : '全部项目', tone: 'orange' },
    { label: '数据范围', value: String(s.projectCount), note: '个审计项目', tone: 'purple' },
  ]
})

const inheritedPeriod = computed(() => queryText('period'))
const inheritedOwner = computed(() => queryText('owner'))
const inheritedSubject = computed(() => queryText('subject'))
const inheritedAttention = computed(() => queryText('attention'))
const inheritedFilterText = computed(() => [inheritedPeriod.value ? `期间：${inheritedPeriod.value}` : '', inheritedOwner.value ? `人员：${inheritedOwner.value}` : '', inheritedSubject.value ? `项目：${inheritedSubject.value}` : '', inheritedAttention.value ? `口径：${inheritedAttention.value}` : '', issueRiskFilter.value === 'M' ? '风险：中风险' : '', issueRiskFilter.value === 'L' ? '风险：低风险' : ''].filter(Boolean).join(' · '))

function queryText(key: string) {
  const value = route.query[key]
  return typeof value === 'string' ? value : ''
}
function pad(n: number) {
  return String(n).padStart(2, '0')
}
function iso(d: Date) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
function periodBounds(label: string) {
  const today = new Date()
  const y = today.getFullYear()
  const m = today.getMonth()
  if (label === '本月') return { start: iso(new Date(y, m, 1)), end: iso(new Date(y, m + 1, 0)), months: [`${y}-${pad(m + 1)}`] }
  if (label === '本季度') {
    const qStart = Math.floor(m / 3) * 3
    const months: string[] = []
    for (let i = qStart; i <= m; i += 1) months.push(`${y}-${pad(i + 1)}`)
    return { start: iso(new Date(y, qStart, 1)), end: iso(today), months }
  }
  const months: string[] = []
  for (let i = 0; i <= m; i += 1) months.push(`${y}-${pad(i + 1)}`)
  return { start: `${y}-01-01`, end: iso(today), months }
}
function inRange(value: string | undefined, start: string, end: string) {
  const day = String(value || '').slice(0, 10)
  return Boolean(day) && day >= start && day <= end
}
function monthKey(value: string) {
  const matched = String(value || '').match(/^(\d{4})-(\d{2})/)
  return matched ? `${matched[1]}-${matched[2]}` : ''
}
function matchesInheritedProject(project: AuditProject) {
  if (inheritedSubject.value && project.name !== inheritedSubject.value && project.code !== inheritedSubject.value) return false
  if (inheritedOwner.value && !involves(project.owner, inheritedOwner.value) && !involves(project.members, inheritedOwner.value)) return false
  if (inheritedAttention.value === '仅看本人负责' && currentUserName.value && !involves(project.owner, currentUserName.value)) return false
  if (inheritedPeriod.value) {
    const bounds = periodBounds(inheritedPeriod.value)
    const touched = inRange(project.startDate, bounds.start, bounds.end) || inRange(project.endDate, bounds.start, bounds.end) || (project.statusCode === 'active' && (!project.endDate || project.endDate >= bounds.start))
    if (!touched && project.startDate) return false
  }
  if (inheritedAttention.value === '仅看需关注') return project.statusCode === 'active' && (Number(project.progress) < 60 || Boolean(project.endDate && project.endDate < today.value))
  return true
}
const inheritedProjectCodes = computed(() => new Set(projects.value.filter(matchesInheritedProject).map(item => item.code)))

const filteredProjects = computed(() => {
  const name = currentUserName.value
  return projects.value.filter((project) => {
    if (!matchesInheritedProject(project)) return false
    const text = `${project.name}${project.owner}${project.members}${project.code}`
    if (query.value && !text.includes(query.value)) return false
    if (projectFilter.value === '我负责') return involves(project.owner, name)
    if (projectFilter.value === '我参与') return involves(project.owner, name) || involves(project.members, name)
    if (projectFilter.value === '进行中') return project.status === '进行中' || project.statusCode === 'active'
    if (projectFilter.value === '已结项') return project.status.includes('结项') || project.statusCode === 'closed'
    if (projectFilter.value === '临期逾期') {
      if (project.statusCode === 'closed' || project.statusCode === 'cancelled') return false
      return Boolean(project.endDate) && project.endDate <= addDays(today.value, 7)
    }
    return true
  })
})

const projectIssues = computed(() => issues.value.filter(item => item.projectCode === selectedProject.value?.code))
const projectTasks = computed(() => tasks.value.filter(item => item.projectCode === selectedProject.value?.code))
const projectRecoveries = computed(() => recoveries.value.filter(item => item.projectCode === selectedProject.value?.code))

const visibleProjectIssues = computed(() => projectIssues.value.filter((issue) => {
  if (['H', 'M', 'L'].includes(issueRiskFilter.value) && issue.risk !== issueRiskFilter.value) return false
  if (issueRiskFilter.value === 'pending' && issue.status !== 'pending_detail') return false
  return true
}))

const visibleProjectTasks = computed(() => projectTasks.value.filter((task) => {
  if (taskStatusFilter.value === 'all') return true
  return task.statusCode === taskStatusFilter.value
}))

function matchesInheritedIssue(issue: AuditIssue) {
  if (inheritedSubject.value && issue.projectName !== inheritedSubject.value && issue.projectCode !== inheritedSubject.value && !inheritedProjectCodes.value.has(issue.projectCode)) return false
  if (inheritedOwner.value && !involves(issue.auditor, inheritedOwner.value)) return false
  if (inheritedAttention.value === '仅看本人负责' && currentUserName.value && !involves(issue.auditor, currentUserName.value)) return false
  if (inheritedPeriod.value) {
    const bounds = periodBounds(inheritedPeriod.value)
    if (!(inRange(issue.date, bounds.start, bounds.end) || (!issue.date && inheritedProjectCodes.value.has(issue.projectCode)))) return false
  }
  if (inheritedAttention.value === '仅看需关注' && issue.risk !== 'H' && issue.status !== 'pending_detail') return false
  return true
}
function matchesInheritedTask(task: AuditTask) {
  if (inheritedSubject.value && task.projectName !== inheritedSubject.value && task.projectCode !== inheritedSubject.value && !inheritedProjectCodes.value.has(task.projectCode)) return false
  if (inheritedOwner.value && !involves(task.owner, inheritedOwner.value) && !involves(task.auditor, inheritedOwner.value)) return false
  if (inheritedAttention.value === '仅看本人负责' && currentUserName.value && !involves(task.owner, currentUserName.value) && !involves(task.auditor, currentUserName.value)) return false
  if (inheritedPeriod.value) {
    const bounds = periodBounds(inheritedPeriod.value)
    if (!(inRange(task.dueDate, bounds.start, bounds.end) || inRange(task.lastProgressAt, bounds.start, bounds.end) || task.statusCode === 'overdue' || (!task.dueDate && inheritedProjectCodes.value.has(task.projectCode)))) return false
  }
  if (inheritedAttention.value === '仅看需关注' && !['overdue', 'in_progress', 'reviewing'].includes(task.statusCode)) return false
  return true
}
function matchesInheritedRecovery(item: AuditRecovery) {
  if (inheritedSubject.value && item.projectName !== inheritedSubject.value && item.projectCode !== inheritedSubject.value && !inheritedProjectCodes.value.has(item.projectCode)) return false
  if (inheritedOwner.value && !involves(item.auditor, inheritedOwner.value) && !involves(item.confirmer, inheritedOwner.value)) return false
  if (inheritedPeriod.value) {
    const key = monthKey(item.period)
    if (!(key ? periodBounds(inheritedPeriod.value).months.includes(key) : inheritedProjectCodes.value.has(item.projectCode))) return false
  }
  if (inheritedAttention.value === '仅看需关注' && item.statusCode === 'confirmed') return false
  return true
}

const filteredIssues = computed(() => {
  const name = currentUserName.value
  return issues.value.filter((issue) => {
    if (!matchesInheritedIssue(issue)) return false
    if (contextProjectCode.value && issue.projectCode !== contextProjectCode.value) return false
    if (peopleView.value === 'mine' && !involves(issue.auditor || '', name)) return false
    if (['H', 'M', 'L'].includes(issueRiskFilter.value) && issue.risk !== issueRiskFilter.value) return false
    if (issueRiskFilter.value === 'pending' && issue.status !== 'pending_detail') return false
    if (issueLinkFilter.value === 'linked' && !linkedIssueCodes.value.has(issue.code)) return false
    if (issueLinkFilter.value === 'unlinked' && linkedIssueCodes.value.has(issue.code)) return false
    if (query.value && !`${issue.summary}${issue.projectName}${issue.department}${issue.auditor}${issue.code}`.includes(query.value)) return false
    return true
  })
})

const filteredTasks = computed(() => {
  const name = currentUserName.value
  return tasks.value.filter((task) => {
    if (!matchesInheritedTask(task)) return false
    if (contextProjectCode.value && task.projectCode !== contextProjectCode.value) return false
    if (peopleView.value === 'follow' && !involves(task.auditor || '', name)) return false
    if (peopleView.value === 'mine' && !involves(task.owner || '', name)) return false
    if (taskRiskFilter.value === 'H' && task.risk !== 'H') return false
    if (taskStatusFilter.value === 'overdue' && task.statusCode !== 'overdue') return false
    const linked = Boolean((task.issueCodes || []).length)
    if (taskLinkFilter.value === 'linked' && !linked) return false
    if (taskLinkFilter.value === 'unlinked' && linked) return false
    return true
  })
})

const filteredRecoveries = computed(() => recoveries.value.filter(item => matchesInheritedRecovery(item) && (!contextProjectCode.value || item.projectCode === contextProjectCode.value)))

function involves(field: string, name: string) {
  if (!name) return false
  return String(field || '').split(/[,，、;/|]/).some(part => part.trim() && (part.trim() === name || part.includes(name)))
}
function addDays(base: string, days: number) {
  const date = new Date(`${base}T00:00:00`)
  date.setDate(date.getDate() + days)
  return date.toISOString().slice(0, 10)
}
function overdueTaskCount(projectCode: string) {
  return tasks.value.filter(item => item.projectCode === projectCode && item.statusCode === 'overdue').length
}
function moneyText(value?: number) {
  return `¥${Number(value || 0).toLocaleString()}`
}
function taskRecoveryLabel(task: AuditTask) {
  const actualDirect = Number(task.actualDirectRecovery || 0)
  const actualCost = Number(task.actualCostRecovery || 0)
  const expectedDirect = Number(task.expectedDirectRecovery || 0)
  const expectedCost = Number(task.expectedCostRecovery || 0)
  if (actualDirect || actualCost) return `实际 直接 ${moneyText(actualDirect)} / 降本 ${moneyText(actualCost)}`
  if (expectedDirect || expectedCost) return `预计 直接 ${moneyText(expectedDirect)} / 降本 ${moneyText(expectedCost)}`
  return '暂无挽损金额'
}
function barHeight(value: number) { return `${Math.max(0, Math.min(100, (Number(value) || 0) / recoveryScale.value * 100))}%` }
function monthLabel(value: string) {
  const matched = String(value || '').match(/^(\d{4})-(\d{2})/)
  return matched ? `${matched[1].slice(2)}年${Number(matched[2])}月` : value || '未分月'
}
function statusClass(status: string) { return status === '进行中' ? 'running' : 'done' }
function issueStatusLabel(issue: AuditIssue) {
  return ({ pending_detail: '待完善', closed: '已关闭', rectifying: '整改中', confirmed: '已确认' } as Record<string, string>)[issue.status || ''] || '已确认'
}
function notify(message: string) { notifyMessage(message) }
function replaceByCode<T extends { code: string }>(items: T[], record: T) {
  const index = items.findIndex(item => item.code === record.code)
  if (index >= 0) items.splice(index, 1, record)
  else items.unshift(record)
}
function syncRoute(patch: Record<string, string | undefined>) {
  const next = { ...route.query } as Record<string, string>
  Object.entries(patch).forEach(([key, value]) => {
    if (!value) delete next[key]
    else next[key] = value
  })
  router.replace({ query: next })
}
function selectProject(project: AuditProject) {
  selectedProject.value = project
  syncRoute({ project: project.code, tab: detailTab.value === '项目概览' ? undefined : detailTab.value, code: undefined })
}
function setDetailTab(tab: string) {
  detailTab.value = tab
  if (selectedProject.value) syncRoute({ project: selectedProject.value.code, tab: tab === '项目概览' ? undefined : tab })
}
function inheritedRouteQuery() {
  const next: Record<string, string> = {}
  ;['period', 'owner', 'subject', 'attention', 'risk'].forEach((key) => {
    const value = queryText(key)
    if (value) next[key] = value
  })
  return next
}
function goMode(path: string) {
  const project = selectedProject.value?.code || String(route.query.project || '')
  router.push({ path, query: { ...inheritedRouteQuery(), ...(project ? { project } : {}) } })
}
function clearInheritedFilters() {
  issueRiskFilter.value = issueRiskFilter.value === 'M' || issueRiskFilter.value === 'L' ? 'all' : issueRiskFilter.value
  syncRoute({ period: undefined, owner: undefined, subject: undefined, attention: undefined, risk: issueRiskFilter.value === 'H' ? 'H' : undefined })
}
function clearProjectContext() {
  selectedProject.value = null
  syncRoute({ project: undefined, tab: undefined, scope: 'all' })
}
function onContextProjectChange(code: string) {
  if (!code) {
    clearProjectContext()
    return
  }
  const project = projects.value.find(item => item.code === code)
  if (project) selectProject(project)
  else syncRoute({ project: code })
}
function focusProject(code: string) {
  const project = projects.value.find(item => item.code === code)
  if (project) selectedProject.value = project
  router.push({ path: '/audit/projects', query: { project: code } })
}
function openIssueInContext(issue: AuditIssue) {
  selectedIssue.value = issue
  router.push({ path: '/audit/issues', query: { project: issue.projectCode, code: issue.code } })
}
function syncIssueRoute(issue: AuditIssue) {
  syncRoute({ project: contextProjectCode.value || undefined, scope: contextProjectCode.value ? undefined : 'all', code: issue.code, risk: ['H', 'M', 'L'].includes(issueRiskFilter.value) ? issueRiskFilter.value : undefined })
}
function openAction(type: string) {
  const normalized = type === 'rectifications' ? 'task' : type === 'recoveries' ? 'recovery' : type
  actionType.value = normalized
  modalTitle.value = normalized === 'projects' ? '新建审计项目'
    : normalized === 'issues' ? '登记审计问题'
      : normalized === 'issueComplete' ? '完善并确认问题'
        : normalized === 'issueRectification' ? '由问题生成整改任务'
          : normalized === 'task' ? '新增整改任务'
            : normalized === 'batchTask' ? '批量处理整改任务'
              : normalized === 'recovery' ? '登记挽损成果'
                : normalized === 'recoveryDetail' ? '挽损成果确认与复核'
                  : normalized === 'progress' ? '追加整改进度'
                    : normalized === 'closure' ? '项目结项检查'
                      : normalized === 'import' ? '审计台账导入预检'
                        : '整改任务详情'
  modalOpen.value = true
}
function toggleEdit() {
  if (!selectedProject.value) return
  if (editing.value) {
    if (projectSnapshot.value) Object.assign(selectedProject.value, projectSnapshot.value)
    editing.value = false
    return
  }
  projectSnapshot.value = { owner: selectedProject.value.owner, members: selectedProject.value.members, departments: selectedProject.value.departments, endDate: selectedProject.value.endDate }
  editing.value = true
}
async function saveInline() {
  if (!selectedProject.value || saving.value) return
  saving.value = true
  try {
    const result = await auditRepository.updateProject(selectedProject.value.code, {
      owner: selectedProject.value.owner,
      members: selectedProject.value.members,
      departments: selectedProject.value.departments,
      endDate: selectedProject.value.endDate,
    })
    replaceByCode(projects.value, result.data.record)
    selectedProject.value = result.data.record
    editing.value = false
    notify('项目主档已保存')
  } catch (e: any) {
    notify(e?.response?.data?.message || '项目主档保存失败')
  } finally {
    saving.value = false
  }
}
async function saveIssueDraft() {
  if (!selectedIssue.value || saving.value) return
  saving.value = true
  try {
    const result = await auditRepository.updateIssue(selectedIssue.value.code, {
      detail: selectedIssue.value.detail,
      loss: selectedIssue.value.loss,
      recoverable: selectedIssue.value.recoverable,
    })
    replaceByCode(issues.value, result.data.record)
    selectedIssue.value = result.data.record
    notify('问题内容已保存')
  } catch (e: any) {
    notify(e?.response?.data?.message || '问题内容保存失败')
  } finally {
    saving.value = false
  }
}
function toggleTask(code: string) {
  selectedTaskCodes.value = selectedTaskCodes.value.includes(code)
    ? selectedTaskCodes.value.filter(item => item !== code)
    : [...selectedTaskCodes.value, code]
}
function handleAttachment(record: AuditAttachment) {
  attachments.value.unshift(record)
  notify(`附件 ${record.name} 已保存为 V${record.version}`)
}
async function changeProjectStatus(action: string, label: string) {
  if (!selectedProject.value) return
  let note = `${label}`
  if (action === 'activate') {
    if (!await confirmAction({ title: '启动项目', message: `确认启动项目「${selectedProject.value.name}」？` })) return
  } else {
    try {
      const prompted = await ElMessageBox.prompt(`请填写${label}说明`, label, { confirmButtonText: '确认', cancelButtonText: '取消', inputPattern: /\S+/, inputErrorMessage: '请填写办理说明' })
      note = prompted.value
    } catch { return }
  }
  try {
    const result = await auditRepository.transitionProject(selectedProject.value.code, { action, currentStatus: selectedProject.value.statusCode, note })
    replaceByCode(projects.value, result.data.record)
    selectedProject.value = result.data.record
    notify(`项目已更新为“${result.data.record.status}”`)
  } catch (e: any) {
    notify(e?.response?.data?.message || '项目状态更新失败')
  }
}
async function changeIssueStatus(action: 'close' | 'reopen', label: string) {
  if (!selectedIssue.value) return
  let note = ''
  try {
    const prompted = await ElMessageBox.prompt(`请填写${label}说明`, label, { confirmButtonText: '确认', cancelButtonText: '取消', inputPattern: /\S+/, inputErrorMessage: '请填写办理说明' })
    note = prompted.value
  } catch { return }
  try {
    const result = await auditRepository.transitionIssue(selectedIssue.value.code, { action, note })
    replaceByCode(issues.value, result.data.record)
    selectedIssue.value = result.data.record
    notify(`问题已${label}`)
  } catch (e: any) {
    notify(e?.response?.data?.message || '问题状态更新失败')
  }
}
function onWorkflowSubmitted(payload: { kind: string; record: any }) {
  if (payload.kind === 'project') {
    projects.value.unshift(payload.record)
    selectedProject.value = payload.record
    tabs.value[0].count++
    modalOpen.value = false
    syncRoute({ project: payload.record.code })
    notify(`审计项目 ${payload.record.code} 已保存`)
  } else if (payload.kind === 'issue') {
    issues.value.unshift(payload.record)
    selectedIssue.value = payload.record
    tabs.value[1].count++
    modalOpen.value = false
    notify(payload.record.status === 'confirmed' ? `${payload.record.code} 已完整登记并确认` : `已快速登记 ${payload.record.code}，待完善`)
  } else if (payload.kind === 'issueConfirmed') {
    replaceByCode(issues.value, payload.record)
    selectedIssue.value = payload.record
    modalOpen.value = false
    notify(`${payload.record.code} 已完成规则校验并确认`)
  } else if (payload.kind === 'rectification') {
    tasks.value.unshift(payload.record)
    selectedTask.value = payload.record
    tabs.value[2].count++
    modalOpen.value = false
    const linked = (payload.record.issueCodes || []).length
    notify(linked ? `已生成整改任务 ${payload.record.code}，并关联问题` : `已创建整改任务 ${payload.record.code}`)
  } else if (payload.kind === 'taskUpdated') {
    replaceByCode(tasks.value, payload.record)
    selectedTask.value = payload.record
    notify(`整改任务 ${payload.record.code} 已保存修改`)
  } else if (payload.kind === 'taskTransition') {
    replaceByCode(tasks.value, payload.record)
    selectedTask.value = payload.record
    notify(`整改任务已流转为“${payload.record.status}”`)
  } else if (payload.kind === 'taskBatch') {
    payload.record.results.filter((item: any) => item.success && item.record).forEach((item: any) => replaceByCode(tasks.value, item.record))
    selectedTaskCodes.value = []
    batchMode.value = false
    modalOpen.value = false
    notify(`批量处理完成：成功 ${payload.record.successCount} 项，失败 ${payload.record.errorCount} 项`)
  } else if (payload.kind === 'recovery') {
    recoveries.value.unshift(payload.record)
    selectedRecovery.value = payload.record
    tabs.value[3].count++
    modalOpen.value = false
    notify(`挽损成果 ${payload.record.code} 已登记，待业务确认`)
  } else if (payload.kind === 'recoveryTransition') {
    replaceByCode(recoveries.value, payload.record)
    selectedRecovery.value = payload.record
    notify(`挽损成果已流转为“${payload.record.status}”`)
  } else if (payload.kind === 'attachment') handleAttachment(payload.record)
  else notify('整改进度已保存并留痕')
}
function locateBlocker(item: { type: string; code: string }) {
  modalOpen.value = false
  router.push({
    path: item.type === 'issue' ? '/audit/issues' : '/audit/rectifications',
    query: { ...(contextProjectCode.value ? { project: contextProjectCode.value } : {}), code: item.code },
  })
}
function applyRouteSelection() {
  const projectCode = typeof route.query.project === 'string' ? route.query.project : ''
  const code = typeof route.query.code === 'string' ? route.query.code : ''
  const tab = typeof route.query.tab === 'string' ? route.query.tab : ''
  if (projectCode) {
    const project = projects.value.find(item => item.code === projectCode)
    if (project) selectedProject.value = project
  } else if (props.mode === 'projects' && !selectedProject.value && projects.value[0]) {
    selectedProject.value = projects.value[0]
  } else if (props.mode !== 'projects' && route.query.scope === 'all') {
    selectedProject.value = null
  }
  if (route.query.risk === 'H' || route.query.risk === 'M' || route.query.risk === 'L') issueRiskFilter.value = route.query.risk
  if (route.query.status === '进行中') projectFilter.value = '进行中'
  if (tab && detailTabs.includes(tab)) detailTab.value = tab
  if (code) {
    const issue = issues.value.find(item => item.code === code)
    const task = tasks.value.find(item => item.code === code)
    const recovery = recoveries.value.find(item => item.code === code)
    if (issue) selectedIssue.value = issue
    if (task) selectedTask.value = task
    if (recovery) selectedRecovery.value = recovery
  }
  if (selectedIssue.value && !filteredIssues.value.some(item => item.code === selectedIssue.value?.code)) {
    selectedIssue.value = filteredIssues.value[0] || null
  }
}
async function loadWorkspace() {
  try {
    const result = await auditRepository.workspace()
    const payload = result.data
    projects.value = payload.projects
    issues.value = payload.issues
    tasks.value = payload.tasks
    recoveries.value = payload.recoveries || []
    attachments.value = payload.attachments || []
    recoveryMonths.value = payload.recoveryMonths
    liveSummary.value = payload.summary
    workspaceScope.value = payload.scope
    tabs.value[0].count = payload.summary.projectCount
    tabs.value[1].count = payload.summary.issueCount
    tabs.value[2].count = payload.summary.taskCount
    tabs.value[3].count = recoveries.value.length
    tabs.value[4].count = payload.summary.highRiskIssueCount || 0
    dataNotice.value = payload.migrationPending ? '当前数据尚未全部就绪，页面仅展示已确认内容。' : '审计项目、问题、整改、挽损与附件均已同步最新数据'
    dataNoticeTone.value = payload.migrationPending ? 'warning' : 'normal'
    applyRouteSelection()
    if (!selectedIssue.value || !filteredIssues.value.some(item => item.code === selectedIssue.value?.code)) selectedIssue.value = filteredIssues.value[0] || null
    if (!selectedTask.value) selectedTask.value = filteredTasks.value[0] || tasks.value[0] || null
    if (!selectedRecovery.value) selectedRecovery.value = filteredRecoveries.value[0] || recoveries.value[0] || null
  } catch {
    dataNotice.value = '审计业务数据暂时无法加载，请稍后重试。'
    dataNoticeTone.value = 'warning'
  }
}

watch(() => props.mode, () => {
  query.value = ''
  modalOpen.value = false
  peopleView.value = 'all'
  issueRiskFilter.value = 'all'
  issueLinkFilter.value = 'all'
  taskRiskFilter.value = 'all'
  taskLinkFilter.value = 'all'
  if (props.mode !== 'projects') taskStatusFilter.value = 'all'
})
watch(() => route.query, () => applyRouteSelection(), { deep: true })
useDialogEsc(modalOpen,()=>{modalOpen.value=false})
onMounted(loadWorkspace)
</script>

<style scoped>
.data-notice{display:flex;align-items:center;justify-content:space-between;gap:16px;margin:-5px 0 14px;padding:10px 14px;border:1px solid rgba(58,239,208,.35);border-radius:11px;color:var(--linsy-immersive);font-size:12px;background:rgba(58,239,208,.08)}.data-notice.warning{border-color:rgba(221,153,56,.28);color:#94631d;background:rgba(255,191,89,.11)}.data-notice small{color:inherit;opacity:.72}.data-notice button{height:32px;padding:0 10px;border:1px solid var(--color-border);border-radius:8px;color:var(--linsy-immersive);background:white;cursor:pointer}
.context-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;padding:12px 14px;border:1px solid rgba(0,88,109,.08);border-radius:14px;background:white;box-shadow:var(--shadow-card)}.context-bar>div:first-child{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.context-bar span{color:var(--color-text-secondary);font-size:12px}.context-bar select{min-width:280px;height:36px;padding:0 10px;border:1px solid var(--color-border);border-radius:9px;background:white}.context-bar em{color:var(--color-text-tertiary);font-size:12px;font-style:normal}.context-bar>div:last-child{display:flex;gap:8px}.context-bar button{height:36px;padding:0 12px;border:1px solid var(--color-border);border-radius:9px;background:white;cursor:pointer}
.issue-actions{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}.issue-actions button{display:inline-flex;align-items:center;gap:6px;height:38px;padding:0 13px;border-radius:10px;font-size:13px;cursor:pointer}.issue-actions .ghost{border:1px solid var(--color-border);color:var(--linsy-immersive);background:white}.issue-actions .soft{border:1px solid rgba(0,88,109,.16);color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.issue-actions .warn{border:1px solid rgba(189,116,25,.28);color:#a6651a;background:#fff6e8}.issue-actions .primary{border:1px solid var(--linsy-immersive);color:white;background:var(--linsy-immersive)}.issue-action-hint{margin:0;padding:0 22px 12px;color:var(--color-text-tertiary);font-size:12px;line-height:1.5}
.mini-filters{display:flex;gap:6px;flex-wrap:wrap}.mini-filters.padded{margin:0 0 12px}.mini-filters button{padding:6px 9px;border:0;border-radius:8px;color:var(--color-text-secondary);font-size: 12px;background:var(--color-surface-soft);cursor:pointer}.mini-filters button.active{color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}
.inline-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:10px}.inline-toolbar .hint{color:var(--color-text-tertiary);font-size:12px}.todo-strip{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:22px}.todo-strip article{padding:12px;border-radius:12px;background:var(--color-surface-soft)}.todo-strip span,.todo-strip strong{display:block}.todo-strip span{color:var(--color-text-tertiary);font-size: 12px}.todo-strip strong{margin-top:6px;font-size:18px}.empty-panel{display:grid;place-items:center;min-height:420px}
.action-modal{width:min(820px,calc(100vw - 28px))!important;max-height:calc(100vh - 36px);overflow:auto!important}
.audit-page{max-width:1720px;margin:0 auto;padding:30px 32px 46px}.audit-hero{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;margin-bottom:18px}.audit-hero p{margin:0 0 7px;color:var(--linsy-vitality-strong);font-size: 12px;font-weight:800;letter-spacing:.16em}.audit-hero h1{margin:0;color:var(--linsy-immersive-deep);font-size:32px}.audit-hero span{display:block;margin-top:8px;color:var(--color-text-secondary);font-size:14px}.hero-actions,.project-detail>header>div:last-child,.kanban-head>div:last-child{display:flex;gap:9px;flex-wrap:wrap}.hero-actions button,.project-detail header button,.kanban-head button,.section-head button,.inline-toolbar button{display:flex;align-items:center;gap:6px;height:40px;padding:0 14px;border:1px solid var(--color-border);border-radius:10px;background:white;cursor:pointer}.primary{border-color:var(--linsy-immersive)!important;color:white!important;background:var(--linsy-immersive)!important}.module-tabs{display:flex;gap:8px;margin-bottom:16px;padding:7px;border:1px solid var(--color-border);border-radius:15px;background:rgba(255,255,255,.75)}.module-tabs button{display:flex;align-items:center;gap:7px;padding:10px 13px;border:0;border-radius:10px;color:var(--color-text-secondary);background:transparent;cursor:pointer}.module-tabs button.active{color:var(--linsy-immersive);font-weight:700;background:var(--linsy-vitality-soft)}.module-tabs b{min-width:20px;padding:2px 5px;border-radius:7px;font-size:12px;background:white}.audit-kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:16px}.audit-kpis article{position:relative;overflow:hidden;padding:18px 20px;border:1px solid rgba(0,88,109,.06);border-radius:16px;background:white;box-shadow:var(--shadow-card)}.audit-kpis span,.audit-kpis strong,.audit-kpis small{display:block}.audit-kpis span{color:var(--color-text-secondary);font-size:12px}.audit-kpis strong{margin:7px 0 5px;font-size:26px}.audit-kpis small{color:var(--color-text-tertiary);font-size: 12px}.audit-kpis article>i{position:absolute;right:0;bottom:0;width:48px;height:5px}.audit-kpis .blue{background:var(--color-info)}.audit-kpis .orange{background:var(--color-warning)}.audit-kpis .green{background:var(--linsy-vitality-strong)}.audit-kpis .purple{background:var(--color-purple)}.workbench-grid,.issue-workbench{display:grid;grid-template-columns:390px minmax(0,1fr);gap:15px}.project-browser,.project-detail,.issue-list-panel,.issue-detail,.kanban-head,.kanban>article,.recovery-chart,.recovery-rank,.recovery-table{border:1px solid rgba(0,88,109,.07);border-radius:18px;background:white;box-shadow:var(--shadow-card)}.project-browser{padding:18px}.section-head{display:flex;align-items:center;justify-content:space-between;gap:14px}.section-head h2,.section-head h3{margin:0}.section-head h2{font-size:18px}.section-head h3{font-size:15px}.section-head p{margin:5px 0 0;color:var(--color-text-tertiary);font-size: 12px}.section-head>label,.issue-list-panel .section-head label{width:170px;height:36px;display:flex;align-items:center;gap:6px;padding:0 9px;border:1px solid var(--color-border);border-radius:9px}.section-head input{min-width:0;width:100%;border:0;outline:0}.project-filters{display:flex;gap:5px;margin:15px 0;flex-wrap:wrap}.project-filters button{padding:7px 9px;border:0;border-radius:8px;color:var(--color-text-secondary);font-size: 12px;background:var(--color-surface-soft);cursor:pointer}.project-filters button.active{color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.project-list{display:grid;gap:8px;max-height:670px;overflow:auto}.project-list>button{padding:14px;border:1px solid var(--color-border);border-radius:13px;text-align:left;background:white;cursor:pointer}.project-list>button.active{border-color:var(--linsy-vitality-strong);background:linear-gradient(135deg,#fff,var(--linsy-vitality-soft))}.project-top,.project-foot,.progress{display:flex;align-items:center}.project-top{justify-content:space-between}.project-top>b{color:var(--linsy-immersive);font-size: 12px}.project-top em{padding:3px 7px;border-radius:8px;font-size: 12px;font-style:normal}.project-top .running{color:#bd7419;background:var(--color-warning-soft)}.project-top .done{color:#078d77;background:var(--linsy-vitality-soft)}.project-list>button>strong{display:block;margin:9px 0 5px;font-size:13px}.project-meta{color:var(--color-text-secondary);font-size:12px}.progress{gap:8px;margin:11px 0}.progress>i{height:5px;flex:1;overflow:hidden;border-radius:5px;background:#edf2f1}.progress>i em{display:block;height:100%;background:linear-gradient(90deg,var(--linsy-immersive),var(--linsy-vitality))}.progress>b{font-size:12px}.project-foot{gap:6px;color:var(--color-text-secondary);font-size:12px}.project-foot>i{width:24px;height:24px;display:grid;place-items:center;border-radius:8px;color:var(--linsy-immersive);font-size: 12px;font-style:normal;background:var(--linsy-immersive-soft)}.project-foot>em{margin-left:auto;font-style:normal}.project-detail{min-width:0;overflow:hidden}.project-detail>header,.issue-detail>header{display:flex;align-items:flex-start;justify-content:space-between;gap:18px;padding:21px 23px;border-bottom:1px solid var(--color-border)}.project-detail header span,.issue-detail header span{color:var(--linsy-vitality-strong);font-size: 12px;font-weight:700}.project-detail h2,.issue-detail h2{margin:5px 0;font-size:21px}.project-detail header p{max-width:720px;margin:0;color:var(--color-text-secondary);font-size:12px;line-height:1.6}.project-facts{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--color-border)}.project-facts label{padding:15px 18px;background:#fbfdfc}.project-facts span,.project-facts strong{display:block}.project-facts span{margin-bottom:6px;color:var(--color-text-tertiary);font-size:12px}.project-facts strong{font-size:12px}.project-facts input{width:100%;padding:7px;border:1px solid var(--linsy-vitality-strong);border-radius:7px}.editing-bar{display:flex;align-items:center;justify-content:space-between;padding:10px 18px;color:var(--linsy-immersive);font-size: 12px;background:var(--linsy-vitality-soft)}.editing-bar button{padding:6px 12px;border:0;border-radius:8px;color:white;background:var(--linsy-immersive)}.detail-tabs{display:flex;gap:22px;padding:0 22px;border-bottom:1px solid var(--color-border);overflow:auto}.detail-tabs button{position:relative;padding:14px 1px;border:0;color:var(--color-text-secondary);background:transparent;cursor:pointer;white-space:nowrap}.detail-tabs button.active{color:var(--linsy-immersive);font-weight:700}.detail-tabs button.active:after{content:'';position:absolute;right:0;bottom:-1px;left:0;height:2px;background:var(--linsy-vitality-strong)}.detail-overview{display:grid;grid-template-columns:1.5fr 1fr;gap:14px;padding:20px}.detail-overview>section{padding:18px;border:1px solid var(--color-border);border-radius:14px}.milestones{display:flex;justify-content:space-between;margin-top:27px}.milestones span{position:relative;flex:1;text-align:center}.milestones span:before{content:'';position:absolute;top:13px;right:50%;left:-50%;height:2px;background:#e7edec}.milestones span:first-child:before{display:none}.milestones i{position:relative;z-index:1;width:28px;height:28px;display:grid;margin:auto;place-items:center;border:2px solid #d9e4e2;border-radius:50%;color:var(--color-text-tertiary);font-size:12px;font-style:normal;background:white}.milestones em{display:block;margin-top:7px;color:var(--color-text-tertiary);font-size: 12px;font-style:normal}.milestones .done i,.milestones .current i{border-color:var(--linsy-vitality-strong);color:white;background:var(--linsy-immersive)}.milestones .done:before,.milestones .current:before{background:var(--linsy-vitality-strong)}.value-panel h3{margin:0 0 12px}.value-panel>div{display:grid;grid-template-columns:1fr 1fr;gap:10px}.value-panel span{padding:11px;border-radius:10px;background:var(--color-surface-soft)}.value-panel small,.value-panel strong{display:block}.value-panel small{color:var(--color-text-tertiary);font-size: 12px}.value-panel strong{margin-top:5px;font-size:15px}.linked-list{padding:18px}.linked-list>button{width:100%;display:flex;align-items:center;gap:11px;padding:13px;border:0;border-bottom:1px solid var(--color-border);text-align:left;background:white;cursor:pointer}.linked-list>button>em{width:30px;height:30px;display:grid;place-items:center;border-radius:9px;font-size:12px;font-style:normal}.linked-list .high{color:#c84d57;background:var(--color-danger-soft)}.linked-list .medium{color:#bd7419;background:var(--color-warning-soft)}.linked-list .task{color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.linked-list button>span{flex:1}.linked-list strong,.linked-list small{display:block}.linked-list strong{font-size:12px}.linked-list small{margin-top:5px;color:var(--color-text-tertiary);font-size:12px}.linked-list button>b{font-size:12px}.empty-state,.document-area{padding:55px;text-align:center;color:var(--color-text-tertiary)}.document-area h3{color:var(--color-text)}.issue-list-panel{padding:18px}.issue-list-panel>.section-head{margin-bottom:14px}.issue-list-panel>button{width:100%;display:flex;gap:10px;padding:13px 8px;border:0;border-bottom:1px solid var(--color-border);text-align:left;background:white;cursor:pointer}.issue-list-panel>button.active{border-radius:12px;background:var(--linsy-vitality-soft)}.issue-list-panel>button>em{width:30px;height:30px;display:grid;flex:0 0 30px;place-items:center;border-radius:9px;font-size:12px;font-style:normal}.issue-list-panel .high{color:#c84d57;background:var(--color-danger-soft)}.issue-list-panel .medium{color:#bd7419;background:var(--color-warning-soft)}.issue-list-panel button span{min-width:0}.issue-list-panel strong,.issue-list-panel small,.issue-list-panel button i{display:block}.issue-list-panel strong{display:-webkit-box;overflow:hidden;font-size:12px;-webkit-box-orient:vertical;-webkit-line-clamp:2}.issue-list-panel small,.issue-list-panel button i{margin-top:5px;color:var(--color-text-tertiary);font-size: 12px;font-style:normal}.issue-detail{overflow:hidden}.issue-tags{display:flex;gap:7px;padding:14px 22px;flex-wrap:wrap}.issue-tags>*{padding:5px 8px;border-radius:8px;font-size:12px}.issue-tags b{color:#c84d57;background:var(--color-danger-soft)}.issue-tags span{color:var(--linsy-immersive);background:var(--linsy-immersive-soft)}.issue-detail>section{padding:4px 22px 16px}.issue-detail h3{font-size:14px}.issue-detail textarea{width:100%;min-height:190px;padding:13px;border:1px solid var(--color-border);border-radius:12px;outline:0;font:inherit;line-height:1.7}.issue-amounts{display:grid;grid-template-columns:1fr 1fr;gap:12px;padding:0 22px 20px}.issue-amounts label{position:relative}.issue-amounts span{display:block;margin-bottom:6px;color:var(--color-text-secondary);font-size: 12px}.issue-amounts input{width:100%;padding:10px 35px 10px 10px;border:1px solid var(--color-border);border-radius:9px}.issue-amounts em{position:absolute;right:11px;bottom:10px;color:var(--color-text-tertiary);font-size:12px;font-style:normal}.issue-detail>footer{display:flex;justify-content:flex-end;gap:8px;padding:15px 22px;border-top:1px solid var(--color-border)}.issue-detail footer button{padding:9px 14px;border:1px solid var(--color-border);border-radius:9px;background:white;cursor:pointer}.kanban-head{display:flex;align-items:center;justify-content:space-between;padding:18px 20px;margin-bottom:14px}.kanban-head h2{margin:0;font-size:18px}.kanban-head p{margin:5px 0 0;color:var(--color-text-tertiary);font-size: 12px}.kanban{display:grid;grid-template-columns:repeat(6,minmax(180px,1fr));gap:12px;align-items:start;overflow:auto}.kanban>article{overflow:hidden;min-width:180px}.kanban>article>header{display:flex;align-items:center;justify-content:space-between;padding:14px 16px;border-bottom:1px solid var(--color-border)}.kanban header span{display:flex;align-items:center;gap:7px;font-weight:700}.kanban header span i{width:8px;height:8px;border-radius:50%}.kanban .gray{background:#a7b5b7}.kanban .blue{background:var(--color-info)}.kanban .orange{background:var(--color-warning)}.kanban .green{background:var(--linsy-vitality-strong)}.kanban header b{padding:3px 7px;border-radius:8px;font-size:12px;background:var(--color-surface-soft)}.kanban>article>div{display:grid;gap:9px;padding:10px;background:#f7faf9}.kanban article div>button{padding:13px;border:1px solid var(--color-border);border-radius:12px;text-align:left;background:white;cursor:pointer}.kanban article div>button>span{color:var(--linsy-immersive);font-size: 12px}.kanban article div>button>strong,.kanban article div>button>small{display:block}.kanban article div>button>strong{margin:7px 0;font-size:12px;line-height:1.5}.kanban article div>button>small{color:var(--color-text-tertiary);font-size: 12px}.kanban article div>button>small.money{margin-top:6px;color:var(--linsy-immersive)}.kanban article div>button>em{display:flex;align-items:center;gap:6px;margin:11px 0;font-size: 12px;font-style:normal}.kanban article div>button>em i{width:23px;height:23px;display:grid;place-items:center;border-radius:7px;color:var(--linsy-immersive);font-size: 12px;font-style:normal;background:var(--linsy-immersive-soft)}.kanban article div>button>em b{margin-left:auto}.kanban article div>button>label{display:block;height:4px;overflow:hidden;border-radius:5px;background:#eaf0ef}.kanban article div>button>label i{display:block;height:100%;background:linear-gradient(90deg,var(--linsy-immersive),var(--linsy-vitality))}.kanban .add-card{display:flex;align-items:center;justify-content:center;gap:5px!important;border-style:dashed!important;color:var(--color-text-secondary);background:transparent!important}.recovery-grid{display:grid;grid-template-columns:1.5fr 1fr;gap:14px;margin-bottom:14px}.recovery-chart,.recovery-rank{padding:20px}.recovery-bars{height:230px;display:flex;align-items:flex-end;justify-content:space-around;margin-top:15px;padding:20px 15px 0;border-bottom:1px solid var(--color-border)}.recovery-bars>span{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:flex-end}.recovery-bars>span>i{height:185px;display:flex;align-items:flex-end;gap:5px}.recovery-bars em,.recovery-bars b{width:22px;min-height:8px;border-radius:6px 6px 2px 2px}.recovery-bars em{background:var(--linsy-immersive)}.recovery-bars b{background:var(--linsy-vitality)}.recovery-bars small{margin:7px;color:var(--color-text-tertiary)}.recovery-rank h2{margin:0 0 10px;font-size:18px}.recovery-rank button{width:100%;display:flex;align-items:center;gap:10px;padding:11px 0;border:0;border-bottom:1px solid var(--color-border);text-align:left;background:white;cursor:pointer}.recovery-rank button>b{width:25px;height:25px;display:grid;place-items:center;border-radius:8px;color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.recovery-rank button>span{flex:1}.recovery-rank strong,.recovery-rank small{display:block}.recovery-rank strong{font-size: 12px}.recovery-rank small{margin-top:4px;color:var(--color-text-tertiary);font-size: 12px}.recovery-rank button>em{font-style:normal;font-weight:700}.recovery-table{padding:20px;overflow:auto}.recovery-table table{width:100%;margin-top:15px;border-collapse:collapse}.recovery-table th,.recovery-table td{padding:12px;border-bottom:1px solid var(--color-border);font-size: 12px;text-align:left}.recovery-table th{color:var(--color-text-secondary);background:#f7faf9}.file-chip{padding:5px 8px;border-radius:7px;color:var(--linsy-immersive);background:var(--linsy-immersive-soft)}.recovery-table td button{border:0;color:var(--linsy-immersive);background:transparent}.modal-layer{position:fixed;inset:0;z-index:300}.modal-mask{position:absolute;inset:0;width:100%;border:0;background:rgba(0,39,48,.35);backdrop-filter:blur(3px)}.action-modal{position:absolute;top:50%;left:50%;width:min(650px,calc(100vw - 28px));overflow:hidden;border-radius:20px;background:#f7faf9;box-shadow:var(--shadow-float);transform:translate(-50%,-50%)}.action-modal>header{display:flex;justify-content:space-between;padding:22px 24px;color:white;background:linear-gradient(135deg,var(--linsy-immersive-deep),var(--linsy-immersive))}.action-modal header span{color:var(--linsy-vitality);font-size: 12px;letter-spacing:.14em}.action-modal header h2{margin:5px 0;font-size:21px}.action-modal header p{margin:0;color:rgba(255,255,255,.65);font-size: 12px}.action-modal header>button{width:32px;height:32px;display:grid;place-items:center;border:1px solid rgba(255,255,255,.2);border-radius:9px;color:white;background:transparent}.audit-toast{position:fixed;right:28px;bottom:28px;z-index:400;display:flex;align-items:center;gap:7px;padding:12px 15px;border-radius:11px;color:white;background:var(--linsy-immersive-deep);box-shadow:var(--shadow-float)}.modal-enter-active,.modal-leave-active,.toast-enter-active,.toast-leave-active{transition:var(--motion)}.modal-enter-from,.modal-leave-to,.toast-enter-from,.toast-leave-to{opacity:0}
.kanban-head button.selected{border-color:var(--linsy-vitality-strong);color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.kanban article div>button.checked{border-color:var(--linsy-vitality-strong);box-shadow:0 0 0 2px rgba(58,239,208,.16)}.kanban article div>button>input{float:right;width:16px;height:16px;accent-color:var(--linsy-immersive)}.recovery-status{padding:5px 8px;border-radius:7px;color:var(--linsy-immersive);font-size: 12px;background:var(--linsy-vitality-soft)}
@media(max-width:1180px){.workbench-grid,.issue-workbench{grid-template-columns:330px minmax(0,1fr)}.kanban{grid-template-columns:repeat(3,minmax(180px,1fr))}.project-facts,.todo-strip{grid-template-columns:repeat(2,1fr)}.detail-overview{grid-template-columns:1fr}}
@media(max-width:800px){.audit-page{padding:22px 16px 36px}.audit-hero{align-items:flex-start;flex-direction:column}.hero-actions{width:100%}.hero-actions button{flex:1;justify-content:center}.module-tabs{overflow:auto}.module-tabs button{white-space:nowrap}.audit-kpis{grid-template-columns:repeat(2,1fr)}.workbench-grid,.issue-workbench,.recovery-grid{grid-template-columns:1fr}.project-list{max-height:340px}.kanban{grid-template-columns:1fr}.kanban-head,.context-bar{align-items:flex-start;flex-direction:column}.project-detail>header,.issue-detail>header{flex-direction:column}}
</style>
