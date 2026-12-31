<template>
  <div class="model-page">
    <header class="page-intro">
      <div>
        <p>MODEL OPERATIONS CENTER</p>
        <h1>模型项目台账</h1>
        <span>统一查看全部模型和监测项目，在线维护模型逻辑、SQL、执行周期、数据依赖与历次运行记录。</span>
      </div>
      <div class="intro-actions">
        <div class="permission"><el-icon><Lock /></el-icon><span>管理者可查看<strong>管理员可编辑</strong></span></div>
        <input ref="importInput" class="file-input" type="file" accept=".xlsx" @change="onImportFile" />
        <button class="secondary" type="button" :disabled="downloadingTemplate" @click="downloadTemplate">{{ downloadingTemplate ? '下载中…' : '下载导入模板' }}</button>
        <button v-if="canEdit" class="secondary" type="button" :disabled="importing" @click="importInput?.click()">{{ importing ? '导入中…' : '导入项目' }}</button>
        <button v-if="canEdit" class="primary" type="button" @click="openCreate"><el-icon><Plus /></el-icon>新建项目</button>
      </div>
    </header>

    <section class="overview-grid" aria-label="项目整体运行情况">
      <article class="overview-card total">
        <div><span>登记项目</span><strong>{{ projects.length }}</strong><small>模型、报表、工具统一备案</small></div>
        <div class="ring" :style="{ '--progress': `${healthyRate * 3.6}deg` }"><b>{{ healthyRate }}%</b><small>健康率</small></div>
      </article>
      <article class="overview-card"><span>正常运行</span><strong>{{ statusCount('running') }}</strong><small class="positive">本周期成功率 {{ successRate }}%</small></article>
      <article class="overview-card"><span>待维护 / 异常</span><strong>{{ attentionCount }}</strong><small class="danger">{{ failedRunCount }} 次运行失败待处理</small></article>
      <article class="overview-card"><span>今日计划执行</span><strong>{{ todayRuns }}</strong><small>{{ completedToday }} 次已完成</small></article>
      <article class="overview-card"><span>数据资产依赖</span><strong>{{ dependencyCount }}</strong><small>底表与存储过程引用</small></article>
    </section>

    <section class="portfolio-panel">
      <div class="portfolio-head">
        <div><h2>项目运行态势</h2><p>从全部项目视角识别运行状态、周期分布和维护风险</p></div>
        <div class="legend"><span><i class="running"></i>正常运行</span><span><i class="developing"></i>开发中</span><span><i class="maintenance"></i>待维护</span><span><i class="disabled"></i>已停用</span></div>
      </div>
      <div class="portfolio-body">
        <div class="status-distribution">
          <div v-for="item in statusDistribution" :key="item.key" class="distribution-row">
            <span>{{ item.label }}</span><div><i :class="item.key" :style="{ width: `${item.percent}%` }"></i></div><strong>{{ item.count }}</strong>
          </div>
        </div>
        <div class="cycle-distribution">
          <span v-for="item in cycleDistribution" :key="item.label"><b>{{ item.count }}</b>{{ item.label }}</span>
        </div>
        <div class="attention-list">
          <strong>需要关注</strong>
          <button v-for="project in attentionProjects" :key="project.id" type="button" @click="selectProject(project.id)">
            <i :class="project.status"></i><span>{{ project.name }}</span><em>{{ project.healthNote }}</em>
          </button>
          <p v-if="!attentionProjects.length">当前没有待处理项目</p>
        </div>
      </div>
    </section>

    <section class="workspace-shell">
      <div class="filter-bar">
        <label class="search-box"><el-icon><Search /></el-icon><input v-model="keyword" placeholder="搜索名称、编号、负责人、分类" /></label>
        <div class="status-filters">
          <button v-for="filter in filters" :key="filter.value" type="button" :class="{ active: activeFilter === filter.value }" @click="activeFilter = filter.value">{{ filter.label }}<b>{{ filter.count }}</b></button>
        </div>
        <div class="status-filters">
          <button type="button" :class="{ active: activeCategory === '' }" @click="activeCategory = ''">全部分类</button>
          <button v-for="item in ledgerCategories" :key="item" type="button" :class="{ active: activeCategory === item }" @click="activeCategory = item">{{ item }}</button>
        </div>
        <div class="view-switch" aria-label="视图切换">
          <button type="button" :class="{ active: activeView === 'list' }" @click="activeView = 'list'">项目列表</button>
          <button type="button" :class="{ active: activeView === 'gantt' }" @click="activeView = 'gantt'">规划甘特图</button>
        </div>
        <span class="filter-count">{{ filteredProjects.length }} / {{ projects.length }} 个</span>
      </div>
      <div v-if="activeView === 'list'" class="project-table-wrap">
        <table>
          <thead><tr><th>编号</th><th>项目</th><th>分类</th><th>状态</th><th>负责人</th><th>计划上线</th><th>周期</th><th>下一步</th></tr></thead>
          <tbody>
            <tr v-for="project in filteredProjects" :key="project.id" class="is-clickable" tabindex="0" :class="{ active: selectedId === project.id }" @click="selectProject(project.id)" @keydown.enter.prevent="selectProject(project.id)" @keydown.space.prevent="selectProject(project.id)">
              <td>{{ project.code }}</td>
              <td><strong>{{ project.name }}</strong><small>{{ project.planPriority ? `优先级 ${project.planPriority}` : project.businessDomain }}</small></td>
              <td>{{ project.ledgerCategory || '未分类' }}</td>
              <td><i :class="project.status">{{ statusLabel(project.status) }}</i></td>
              <td>{{ project.owner }}{{ project.assistant ? ` / ${project.assistant}` : '' }}</td>
              <td>{{ project.plannedOnlineDate || '未排期' }}</td>
              <td>{{ project.monitorCycle || project.runCycle }}</td>
              <td>{{ project.nextAction || '—' }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="!filteredProjects.length" class="empty">没有符合条件的项目</div>
      </div>
      <ProjectPlanGantt v-else :projects="filteredProjects" :selected-id="selectedId" @select="selectProject" />
    </section>

    <div v-if="selectedProject" class="detail-mask" @click.self="closeProject">
      <main class="project-detail">
        <header class="detail-head">
          <div class="detail-identity">
            <span>{{ selectedProject.code }} · {{ selectedProject.projectType }}</span>
            <h2>{{ selectedProject.name }}</h2>
            <p>{{ selectedProject.description }}</p>
            <div><i :class="selectedProject.status">{{ statusLabel(selectedProject.status) }}</i><em>{{ selectedProject.businessDomain }}</em><em>负责人：{{ selectedProject.owner }}</em><em>版本 {{ selectedProject.version }}</em></div>
          </div>
          <div class="detail-actions">
            <button v-if="canEdit" type="button" @click="editing = !editing"><el-icon><EditPen /></el-icon>{{ editing ? '退出编辑' : '编辑主档' }}</button>
            <button v-if="canRun" class="run" type="button" @click="runNow"><el-icon><VideoPlay /></el-icon>立即执行</button>
            <button type="button" @click="closeProject">关闭</button>
          </div>
        </header>

        <nav class="detail-tabs" aria-label="模型项目详情">
          <button v-for="tab in detailTabs" :key="tab.value" type="button" :class="{ active: detailTab === tab.value }" @click="detailTab = tab.value">
            {{ tab.label }}<b v-if="tab.count !== undefined">{{ tab.count }}</b>
          </button>
        </nav>

        <section v-if="detailTab === 'overview'" class="tab-content overview-tab">
          <div class="health-strip">
            <article><span>最近运行</span><strong>{{ selectedProject.lastRunDate || '尚未运行' }}</strong><small>{{ latestRun?.duration || '--' }}</small></article>
            <article><span>下次运行</span><strong>{{ selectedProject.nextRunDate || '按需执行' }}</strong><small>{{ selectedProject.scheduleWindow }}</small></article>
            <article><span>近30次成功率</span><strong>{{ projectSuccessRate }}%</strong><small>{{ selectedProject.runs.length }} 条记录已载入</small></article>
            <article><span>平均耗时</span><strong>{{ averageDuration }}</strong><small>最近运行样本</small></article>
          </div>
          <div class="content-grid">
            <article class="info-card">
              <div class="card-title"><h3>项目主档</h3><button v-if="editing" type="button" @click="saveProject">保存修改</button></div>
              <div class="field-grid">
                <label><span>项目名称</span><input v-if="editing" v-model="selectedProject.name" /><strong v-else>{{ selectedProject.name }}</strong></label>
                <label><span>负责人</span><input v-if="editing" v-model="selectedProject.owner" /><strong v-else>{{ selectedProject.owner }}</strong></label>
                <label><span>协助人</span><input v-if="editing" v-model="selectedProject.assistant" /><strong v-else>{{ selectedProject.assistant || '—' }}</strong></label>
                <label><span>项目类型</span><el-select v-model="selectedProject.projectType" v-if="editing" filterable style="width:100%"><el-option v-for="item in projectTypes" :key="item" :label="item" :value="item" /></el-select><strong v-else>{{ selectedProject.projectType }}</strong></label>
                <label><span>业务领域</span><input v-if="editing" v-model="selectedProject.businessDomain" /><strong v-else>{{ selectedProject.businessDomain }}</strong></label>
                <label><span>运行状态</span><el-select v-model="selectedProject.status" v-if="editing" filterable style="width:100%"><el-option v-for="item in statusOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select><strong v-else>{{ statusLabel(selectedProject.status) }}</strong></label>
                <label><span>规划优先级</span><input v-if="editing" v-model="selectedProject.planPriority" /><strong v-else>{{ selectedProject.planPriority || '—' }}</strong></label>
                <label><span>计划上线</span><input v-if="editing" v-model="selectedProject.plannedOnlineDate" type="date" /><strong v-else>{{ selectedProject.plannedOnlineDate || '—' }}</strong></label>
                <label><span>实际上线</span><input v-if="editing" v-model="selectedProject.actualOnlineDate" type="date" /><strong v-else>{{ selectedProject.actualOnlineDate || '—' }}</strong></label>
                <label><span>当前版本</span><input v-if="editing" v-model="selectedProject.version" /><strong v-else>{{ selectedProject.version }}</strong></label>
              </div>
              <label class="description-field"><span>项目说明</span><textarea v-if="editing" v-model="selectedProject.description" rows="4"></textarea><p v-else>{{ selectedProject.description }}</p></label>
            </article>
            <article class="info-card recent-runs">
              <div class="card-title"><h3>最近执行</h3><button type="button" @click="detailTab = 'runs'">查看全部</button></div>
              <div v-for="run in selectedProject.runs.slice(0, 4)" :key="run.id" class="run-row">
                <i :class="run.status"></i><div><strong>{{ run.startedAt }}</strong><span>{{ run.trigger }} · {{ run.operator }}</span></div><em>{{ run.duration }}</em><b :class="run.status">{{ runStatusLabel(run.status) }}</b>
              </div>
            </article>
          </div>
        </section>

        <section v-else-if="detailTab === 'logic'" class="tab-content logic-tab">
          <div class="section-toolbar"><div><h3>模型逻辑说明</h3><p>记录模型目标、判断条件、指标口径与输出结果，确保逻辑可交接。</p></div><div v-if="canEdit"><button type="button" @click="resetLogic">恢复</button><button class="save" type="button" @click="saveProject">保存逻辑</button></div></div>
          <div class="logic-layout">
            <label class="logic-editor"><span>业务逻辑与判断规则</span><textarea v-model="selectedProject.modelLogic" :readonly="!canEdit" rows="14" spellcheck="false"></textarea><small>{{ selectedProject.modelLogic.length }} 字 · 最近维护 {{ selectedProject.updatedAt }}</small></label>
            <aside>
              <article><span>输入范围</span><p>{{ selectedProject.inputScope }}</p></article>
              <article><span>核心规则</span><ol><li v-for="rule in selectedProject.rules" :key="rule">{{ rule }}</li></ol></article>
              <article><span>输出结果</span><p>{{ selectedProject.outputDescription }}</p></article>
              <button type="button" @click="showHistory">查看历史版本</button>
            </aside>
          </div>
        </section>

        <section v-else-if="detailTab === 'sql'" class="tab-content sql-tab">
          <div class="section-toolbar"><div><h3>SQL 记录</h3><p>同一个项目可以保存多条 SQL，每条单独命名，打开后直接修改。</p></div><div><button type="button" @click="copySql">复制 SQL</button><button v-if="canEdit" type="button" @click="startSqlScript">新增一条</button><button v-if="canEdit && activeScriptId" type="button" @click="removeSqlScript">删除</button><button v-if="canEdit" class="save" type="button" @click="saveSqlScript">保存这条 SQL</button></div></div>
          <div class="sql-layout">
            <aside class="script-list">
              <button v-for="script in selectedProject.sqlScripts" :key="script.id" type="button" :class="{ active: activeScriptId === script.id }" @click="openSqlScript(script)">
                <strong>{{ scriptLabel(script) }}</strong>
                <span>V{{ script.versionNo }}</span>
              </button>
              <p v-if="!selectedProject.sqlScripts.length">还没有 SQL 记录</p>
            </aside>
            <div class="script-editor">
              <label><span>名称</span><input v-model="scriptDraft.title" :readonly="!canEdit" placeholder="例如：经销商导单核对" /></label>
              <div class="code-panel">
                <div class="code-head"><span>{{ scriptDraft.title || '未命名 SQL' }}</span><em>SQL</em></div>
                <div class="code-body"><div class="line-numbers"><span v-for="line in sqlLines" :key="line">{{ line }}</span></div><textarea v-model="scriptDraft.sqlCode" :readonly="!canEdit" spellcheck="false" aria-label="SQL 记录"></textarea></div>
              </div>
            </div>
          </div>
        </section>

        <section v-else-if="detailTab === 'schedule'" class="tab-content schedule-tab">
          <div class="section-toolbar">
            <div><h3>执行周期与调度</h3><p>先登记周期与关联流水线，再手动触发；触发后按数据同步流水线配置运行并展示过程。</p></div>
            <div>
              <button v-if="canEdit" class="save" type="button" @click="saveSchedule">保存调度</button>
              <button v-if="canRun" class="save" type="button" :disabled="triggeringPipeline" @click="triggerPipeline">{{ triggeringPipeline ? '触发中…' : '手动触发流水线' }}</button>
            </div>
          </div>
          <div class="schedule-grid">
            <fieldset class="schedule-form" :disabled="!canEdit">
              <label><span>运行周期</span><el-select v-model="selectedProject.runCycle" filterable style="width:100%"><el-option v-for="item in cycleOptions" :key="item" :label="item" :value="item" /></el-select></label>
              <label><span>监测周期口径</span><input v-model="selectedProject.monitorCycle" placeholder="例如：周 / T+1" /></label>
              <label><span>Cron 表达式</span><input v-model="selectedProject.cron" placeholder="0 30 6 * * ?" /></label>
              <label><span>建议执行窗口</span><input v-model="selectedProject.scheduleWindow" /></label>
              <label><span>失败重试次数</span><input v-model.number="selectedProject.retryCount" type="number" min="0" max="5" /></label>
              <label><span>超时阈值（分钟）</span><input v-model.number="selectedProject.timeoutMinutes" type="number" min="1" /></label>
              <label><span>失败通知人</span><input v-model="selectedProject.alertOwners" /></label>
              <label class="full-row"><span>关联数据同步流水线</span>
                <el-select v-model="selectedProject.syncPipelineId" clearable filterable placeholder="选择系统管理 · 数据同步中的流水线" style="width:100%">
                  <el-option v-for="item in syncPipelines" :key="item.id" :label="pipelineOptionLabel(item)" :value="item.id" />
                </el-select>
              </label>
              <label class="full-row"><span>周期说明</span><textarea v-model="selectedProject.cycleNote" rows="3" placeholder="记录执行口径、依赖窗口、补数规则等"></textarea></label>
              <label class="switch-row"><span>启用自动调度</span><input v-model="selectedProject.scheduleEnabled" type="checkbox" /></label>
              <label class="switch-row"><span>失败后自动重试</span><input v-model="selectedProject.retryEnabled" type="checkbox" /></label>
            </fieldset>
            <aside class="schedule-preview">
              <span>NEXT RUN</span><strong>{{ selectedProject.nextRunDate || '按需 / 手动触发' }}</strong><p>{{ selectedProject.scheduleWindow || '未配置窗口' }}</p>
              <div><em>当前策略</em><b>{{ selectedProject.scheduleEnabled ? '自动调度已启用' : '仅允许手动执行' }}</b></div>
              <div><em>关联流水线</em><b>{{ linkedPipelineName }}</b></div>
              <div><em>失败策略</em><b>{{ selectedProject.retryEnabled ? `最多重试 ${selectedProject.retryCount} 次` : '不自动重试' }}</b></div>
              <div><em>告警对象</em><b>{{ selectedProject.alertOwners || '未设置' }}</b></div>
              <p v-if="pipelineLoadError" class="pipeline-hint">{{ pipelineLoadError }}</p>
            </aside>
          </div>
          <div class="trigger-bar">
            <label><span>业务日期（手动触发）</span><input v-model="bizDate" type="date" /></label>
            <p>先保存执行周期与关联流水线，再手动触发。触发后按流水线配置调用抽取/存储过程，并在下方展示过程与结果。</p>
          </div>
          <div v-if="activeSyncRun" class="sync-run-panel">
            <div class="section-toolbar">
              <div>
                <h3>本次流水线执行</h3>
                <p>{{ activeSyncRun.name_snapshot }} · {{ activeSyncRun.trigger_mode }} · 业务日期 {{ activeSyncRun.biz_date || '—' }}</p>
              </div>
              <span class="sync-status" :data-status="activeSyncRun.status">{{ activeSyncRun.status }}</span>
            </div>
            <p class="sync-run-summary">{{ activeSyncRun.progress ? `${activeSyncRun.progress.percent}% · ${activeSyncRun.progress.message || ''}` : (activeSyncRun.error || activeRunMessage || '按流水线步骤顺序执行，含抽取与存储过程调用。') }}</p>
            <article v-for="step in activeSyncRun.steps || []" :key="step.seq" class="sync-step-card">
              <div class="sync-step-head">
                <span class="sync-status" :data-status="step.status">{{ step.status }}</span>
                <strong>{{ step.name_snapshot }}</strong>
                <small>{{ step.step_type === 'procedure' ? '存储过程' : '抽取' }}</small>
              </div>
              <p v-if="step.detail?.procedure" class="sync-note">{{ step.detail.db }}.{{ step.detail.procedure }} · 参数 {{ JSON.stringify(step.detail.args || []) }}</p>
              <table v-if="step.detail?.tables?.length" class="sync-mini-table">
                <thead><tr><th>源表</th><th>目标表</th><th>读取</th><th>写入</th><th>状态</th></tr></thead>
                <tbody>
                  <tr v-for="table in step.detail.tables" :key="String(table.source)">
                    <td>{{ table.source }}</td><td>{{ table.target }}</td>
                    <td>{{ table.read == null ? '—' : table.read }}</td><td>{{ table.written == null ? '—' : table.written }}</td><td>{{ table.status }}</td>
                  </tr>
                </tbody>
              </table>
              <pre v-if="step.error" class="sync-error">{{ step.error }}</pre>
            </article>
          </div>
        </section>

        <section v-else-if="detailTab === 'plan'" class="tab-content logic-tab">
          <div class="section-toolbar"><div><h3>规划说明</h3><p>记录监测目标、周期口径和下一步，方便交接。</p></div><button v-if="canEdit" class="save" type="button" @click="saveProject">保存规划</button></div>
          <div class="logic-layout">
            <label class="logic-editor"><span>规划与监测安排</span><textarea v-model="selectedProject.planDetail" :readonly="!canEdit" rows="14" spellcheck="false"></textarea></label>
            <aside>
              <article><span>监测周期</span><p>{{ selectedProject.monitorCycle || selectedProject.runCycle }}</p></article>
              <article><span>周期说明</span><p>{{ selectedProject.cycleNote || '暂无' }}</p></article>
              <article><span>下一步</span><p>{{ selectedProject.nextAction || '暂无' }}</p></article>
            </aside>
          </div>
        </section>

        <section v-else-if="detailTab === 'steps'" class="tab-content runs-tab">
          <div class="section-toolbar"><div><h3>更新步骤</h3><p>可随时改标题与说明；未完成的步骤会使该监测项进入待关注。</p></div></div>
          <div class="step-list">
            <article v-for="step in selectedProject.steps" :key="step.id" class="step-card" :class="{ editing: editingStepId === step.id }">
              <div class="step-card-head">
                <button v-if="canEdit" type="button" class="step-status" @click="toggleStep(step)">{{ step.status === 'done' ? '已完成' : '待办' }}</button>
                <span v-else class="step-status readonly">{{ step.status === 'done' ? '已完成' : '待办' }}</span>
                <strong v-if="editingStepId !== step.id">{{ step.title }}</strong>
                <input v-else v-model="stepDraft.title" class="step-title-input" placeholder="步骤标题" />
                <div v-if="canEdit" class="step-actions">
                  <button v-if="editingStepId !== step.id" type="button" @click="startEditStep(step)">编辑</button>
                  <button v-else type="button" class="save-inline" @click="saveStep(step.id)">保存</button>
                  <button v-if="editingStepId === step.id" type="button" @click="cancelEditStep">取消</button>
                  <button type="button" class="danger" @click="removeStep(step.id)">删除</button>
                </div>
              </div>
              <p v-if="editingStepId !== step.id" class="step-detail">{{ step.detail || '暂无说明' }}</p>
              <textarea v-else v-model="stepDraft.detail" rows="4" placeholder="补充说明：改了什么、为什么、注意点"></textarea>
            </article>
            <p v-if="!selectedProject.steps.length" class="empty">还没有更新步骤</p>
          </div>
          <form v-if="canEdit" class="step-create" @submit.prevent="addStep">
            <label><span>步骤标题</span><input v-model="stepTitle" placeholder="例如：核对口径并更新 SQL" /></label>
            <label class="full-row"><span>步骤说明</span><textarea v-model="stepDetail" rows="3" placeholder="可选：写清改动内容、依赖确认或验收标准"></textarea></label>
            <button class="save" type="submit">添加步骤</button>
          </form>
        </section>

        <section v-else-if="detailTab === 'backup'" class="tab-content logic-tab">
          <div class="section-toolbar"><div><h3>代码备份</h3><p>保留个人工作台中的代码和说明，不在平台里执行。</p></div><button v-if="canEdit" class="save" type="button" @click="saveProject">保存备份</button></div>
          <div class="logic-layout">
            <label class="logic-editor"><span>代码备份</span><textarea v-model="selectedProject.codeBackup" :readonly="!canEdit" rows="16" spellcheck="false"></textarea></label>
            <aside><article><span>代码说明</span><textarea v-model="selectedProject.codeNote" :readonly="!canEdit" rows="8"></textarea></article></aside>
          </div>
        </section>

        <section v-else class="tab-content runs-tab">
          <div class="section-toolbar"><div><h3>执行记录</h3><p>查看每次执行的触发方式、流水线过程、结果与异常信息。</p></div><div><button type="button" @click="exportRuns">导出记录</button><button v-if="canRun" class="save" type="button" @click="runNow"><el-icon><VideoPlay /></el-icon>立即执行</button></div></div>
          <div class="run-summary"><span><b>{{ selectedProject.runs.length }}</b>执行次数</span><span><b>{{ projectSuccessRate }}%</b>成功率</span><span><b>{{ averageDuration }}</b>平均耗时</span><span><b>{{ selectedProject.runs.filter(item => item.status === 'failed').length }}</b>失败次数</span></div>
          <div v-if="selectedProject.executions.length" class="run-table-wrap"><table><thead><tr><th>监测执行时间</th><th>结果</th><th>摘要</th><th>证据说明</th></tr></thead><tbody><tr v-for="item in selectedProject.executions" :key="item.id"><td>{{ item.executedAt }}</td><td>{{ item.result }}</td><td>{{ item.summary || '—' }}</td><td>{{ item.evidenceNote || '—' }}</td></tr></tbody></table></div>
          <div class="run-table-wrap"><table><thead><tr><th>执行编号</th><th>开始时间</th><th>触发方式</th><th>执行状态</th><th>耗时</th><th>同步运行</th><th>执行人</th><th>执行信息</th><th>操作</th></tr></thead><tbody><tr v-for="run in selectedProject.runs" :key="run.id"><td>{{ run.runCode }}</td><td>{{ run.startedAt }}</td><td>{{ run.trigger }}</td><td><i :class="run.status"></i>{{ runStatusLabel(run.status) }}</td><td>{{ run.duration }}</td><td>{{ run.syncRunId || '—' }}</td><td>{{ run.operator }}</td><td :class="{ error: run.status === 'failed' }">{{ run.message }}</td><td><button v-if="run.syncRunId" type="button" @click="openSyncRun(run)">查看过程</button><button type="button" @click="notify(run.log || '当前运行尚无详细日志')">查看日志</button></td></tr></tbody></table></div>
        </section>
      </main>
    </div>

    <RecordDrawer :open="createOpen" title="新建模型项目" eyebrow="MODEL PROJECT" description="建立模型主档，保存后可继续维护逻辑、SQL和调度配置" :fields="createFields" :record="null" submit-text="创建项目" :saving="creatingProject" @close="createOpen = false" @save="createProject" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { CircleCheck, EditPen, Lock, Plus, Search, VideoPlay } from '@element-plus/icons-vue'
import RecordDrawer, { type DrawerField } from '@/components/ledger/RecordDrawer.vue'
import ProjectPlanGantt from '@/components/models/ProjectPlanGantt.vue'
import { authStore } from '@/stores/auth'
import { notifyMessage } from '@/utils/feedback'
import {
  createModelProject, createModelSqlScript, deleteModelSqlScript, deleteModelProjectStep, downloadModelProjectImportTemplate, executeModelProject, importMonitorProjectLedger, listModelProjectRevisions, listModelProjects, listModelSyncPipelines, refreshModelRunSync, updateModelProject, updateModelSqlScript, addModelProjectStep, updateModelProjectStep,
  type ModelProject, type ModelRunRecord, type ModelSqlScript, type ProjectStatus, type RunStatus, type SyncPipelineOption, type SyncPipelineRun,
} from '@/api/modelProjects'

const statusOptions:{label:string;value:ProjectStatus}[] = [{label:'规划中',value:'planning'},{label:'开发中',value:'developing'},{label:'试运行',value:'trial'},{label:'正常运行',value:'running'},{label:'待维护',value:'maintenance'},{label:'已停用',value:'disabled'}]
const projectTypes = ['风险监测模型','审监报表','数据分析项目','审监工具']
const cycleOptions = ['实时','每日','每周','每月','每季','半年','每年','按需执行']
const detailTabs = computed(() => [{label:'项目概览',value:'overview'},{label:'规划说明',value:'plan'},{label:'模型逻辑',value:'logic'},{label:'SQL 记录',value:'sql',count:selectedProject.value?.sqlScripts.length || 0},{label:'代码备份',value:'backup'},{label:'更新步骤',value:'steps',count:selectedProject.value?.pendingSteps || 0},{label:'执行周期',value:'schedule'},{label:'执行记录',value:'runs',count:selectedProject.value?.runs.length || 0}])
const createFields:DrawerField[] = [
  {key:'name',label:'项目 / 模型名称',required:true,wide:true},{key:'projectType',label:'项目类型',required:true,options:projectTypes.map(value=>({label:value,value}))},
  {key:'businessDomain',label:'业务领域',required:true},{key:'owner',label:'负责人',required:true},{key:'runCycle',label:'运行周期',required:true,options:cycleOptions.map(value=>({label:value,value}))},
  {key:'description',label:'项目说明',required:true,wide:true,multiline:true},{key:'modelLogic',label:'模型逻辑摘要',wide:true,multiline:true}
]

const projects=ref<ModelProject[]>([])
const previewMode=import.meta.env.VITE_AUTH_ENABLED!=='true'
const canEdit=computed(()=>previewMode||authStore.can('models:project:write'))
const canRun=computed(()=>previewMode||authStore.can('models:run:execute'))
const selectedId=ref('')
const activeScriptId=ref('')
const scriptDraft=ref({title:'',sqlCode:''})
const savedSnapshot=ref<ModelProject|null>(null)
const activeFilter=ref('all')
const activeCategory=ref('')
const activeView=ref<'list'|'gantt'>('gantt')
const stepTitle=ref('')
const stepDetail=ref('')
const editingStepId=ref('')
const stepDraft=ref({title:'',detail:''})
const keyword=ref('')
const detailTab=ref('overview')
const editing=ref(false)
const createOpen=ref(false)
const creatingProject=ref(false)
const importing=ref(false)
const downloadingTemplate=ref(false)
const importInput=ref<HTMLInputElement|null>(null)
const toast=ref('')
const syncPipelines=ref<SyncPipelineOption[]>([])
const pipelineLoadError=ref('')
const bizDate=ref('')
const triggeringPipeline=ref(false)
const activeSyncRun=ref<SyncPipelineRun|null>(null)
const activeRunMessage=ref('')
const activeModelRunId=ref('')
let toastTimer:number|undefined
let syncPollTimer:number|undefined
const selectedProject=computed(()=>projects.value.find(item=>item.id===selectedId.value))
const linkedPipelineName=computed(()=>{
  const id=selectedProject.value?.syncPipelineId
  if(!id)return '未关联，保存前请先选择流水线'
  return syncPipelines.value.find(item=>item.id===id)?.name || `流水线 #${id}`
})
const ledgerCategories=computed(()=>[...new Set(projects.value.map(item=>item.ledgerCategory).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'zh-CN')))
const allRuns=computed(()=>projects.value.flatMap(item=>item.runs))
const healthyRate=computed(()=>projects.value.length?Math.round(statusCount('running')/projects.value.length*100):0)
const successRate=computed(()=>allRuns.value.length?Math.round(allRuns.value.filter(item=>item.status==='success').length/allRuns.value.length*100):0)
const failedRunCount=computed(()=>allRuns.value.filter(item=>item.status==='failed').length)
const attentionCount=computed(()=>projects.value.filter(item=>item.needsAttention).length)
const attentionProjects=computed(()=>projects.value.filter(item=>item.needsAttention).slice(0,5))
const todayKey=new Date().toISOString().slice(0,10)
const todayRuns=computed(()=>allRuns.value.filter(item=>item.startedAt.startsWith(todayKey)).length)
const completedToday=computed(()=>allRuns.value.filter(item=>item.startedAt.startsWith(todayKey)&&item.status==='success').length)
const dependencyCount=computed(()=>new Set(projects.value.flatMap(item=>[...item.sourceTables.split('\n'),...item.procedure.split('\n')].filter(Boolean))).size)
const filters=computed(()=>[{label:'全部',value:'all',count:projects.value.length},{label:'待关注',value:'attention',count:attentionCount.value},...statusOptions.map(item=>({label:item.label,value:item.value,count:statusCount(item.value)}))])
const filteredProjects=computed(()=>projects.value.filter(item=>(activeFilter.value==='all'||(activeFilter.value==='attention'?item.needsAttention:item.status===activeFilter.value))&&(!activeCategory.value||item.ledgerCategory===activeCategory.value)&&(!keyword.value||`${item.code}${item.name}${item.owner}${item.assistant}${item.businessDomain}${item.ledgerCategory}${item.planPriority}`.toLowerCase().includes(keyword.value.toLowerCase()))))
const statusDistribution=computed(()=>statusOptions.map(item=>{const count=statusCount(item.value);return {key:item.value,label:item.label,count,percent:projects.value.length?Math.max(4,count/projects.value.length*100):0}}).filter(item=>item.count))
const cycleDistribution=computed(()=>cycleOptions.map(label=>({label,count:projects.value.filter(item=>item.runCycle===label).length})).filter(item=>item.count))
const latestRun=computed(()=>selectedProject.value?.runs[0])
const projectSuccessRate=computed(()=>{const rows=selectedProject.value?.runs||[];return rows.length?Math.round(rows.filter(item=>item.status==='success').length/rows.length*100):0})
const averageDuration=computed(()=>{const rows=selectedProject.value?.runs||[];if(!rows.length)return '--';const seconds=Math.round(rows.reduce((sum,item)=>sum+item.durationSeconds,0)/rows.length);return seconds>=60?`${Math.floor(seconds/60)}分${seconds%60}秒`:`${seconds}秒`})
const sqlLines=computed(()=>Array.from({length:Math.max(1,scriptDraft.value.sqlCode.split('\n').length)},(_,index)=>index+1))

function statusCount(status:ProjectStatus){return projects.value.filter(item=>item.status===status).length}
function statusLabel(status:ProjectStatus){return statusOptions.find(item=>item.value===status)?.label||status}
function runStatusLabel(status:RunStatus){return {queued:'待执行',running:'执行中',success:'成功',failed:'失败',cancelled:'已取消'}[status]}
function scriptLabel(script:ModelSqlScript){return script.title||script.changeNote||`SQL ${script.versionNo}`}
function openSqlScript(script:ModelSqlScript){activeScriptId.value=script.id;scriptDraft.value={title:scriptLabel(script),sqlCode:script.sqlCode}}
function bindSqlScripts(project?:ModelProject){const scripts=project?.sqlScripts||[];const current=scripts.find(item=>item.id===activeScriptId.value)||scripts[0];if(current)openSqlScript(current);else{activeScriptId.value='';scriptDraft.value={title:'',sqlCode:''}}}
function yesterdayDate(){const date=new Date();date.setDate(date.getDate()-1);return date.toISOString().slice(0,10)}
function pipelineOptionLabel(item:SyncPipelineOption){return item.enabled?item.name:`${item.name}（停用）`}
function stopSyncPoll(){window.clearTimeout(syncPollTimer);syncPollTimer=undefined}
function closeProject(){selectedId.value='';editing.value=false;editingStepId.value='';activeSyncRun.value=null;activeModelRunId.value='';stopSyncPoll()}
function selectProject(id:string){selectedId.value=id;detailTab.value='overview';editing.value=false;editingStepId.value='';activeScriptId.value='';activeSyncRun.value=null;activeModelRunId.value='';stopSyncPoll();savedSnapshot.value=structuredClone(selectedProject.value || null);bindSqlScripts(selectedProject.value);bizDate.value=yesterdayDate();loadSyncPipelines()}
function onKeydown(event:KeyboardEvent){if(event.key==='Escape'&&selectedId.value&&!createOpen.value)closeProject()}
function notify(message: string) { notifyMessage(message) }
function replaceProject(project:ModelProject){const index=projects.value.findIndex(item=>item.id===project.id);if(index>=0)projects.value[index]=project;else projects.value.unshift(project);savedSnapshot.value=structuredClone(project);bindSqlScripts(project)}
async function loadProjects(){const response=await listModelProjects();projects.value=response.data;if(selectedId.value&&!projects.value.some(item=>item.id===selectedId.value))selectedId.value='';savedSnapshot.value=structuredClone(selectedProject.value||null);bindSqlScripts(selectedProject.value)}
async function loadSyncPipelines(){
  pipelineLoadError.value=''
  try{
    const response=await listModelSyncPipelines()
    syncPipelines.value=response.data
  }catch(error){
    syncPipelines.value=[]
    pipelineLoadError.value=error instanceof Error?error.message:'暂时无法读取数据同步流水线'
  }
}
async function saveProject(){
  if(!selectedProject.value)return
  const response=await updateModelProject(selectedProject.value.id,{
    ...selectedProject.value,
    syncPipelineId:selectedProject.value.syncPipelineId ?? null,
    lockVersion:selectedProject.value.lockVersion,
  })
  replaceProject(response.data)
  editing.value=false
  notify('项目内容已保存，SQL与项目版本已留痕')
}
async function saveSchedule(){await saveProject();notify('执行周期已保存；可随时手动触发已关联的流水线')}
function resetLogic(){if(!selectedProject.value||!savedSnapshot.value)return;selectedProject.value.modelLogic=savedSnapshot.value.modelLogic;notify('已恢复为最近一次保存的逻辑')}
async function copySql(){try{await navigator.clipboard.writeText(scriptDraft.value.sqlCode);notify('SQL 已复制到剪贴板')}catch{notify('当前环境无法访问剪贴板，请手动复制')}}
function startSqlScript(){activeScriptId.value='';scriptDraft.value={title:'',sqlCode:''}}
async function saveSqlScript(){if(!selectedProject.value)return;const title=scriptDraft.value.title.trim();if(!title){notify('请先填写 SQL 名称');return}const creating=!activeScriptId.value;const payload={title,sqlCode:scriptDraft.value.sqlCode};const response=creating?await createModelSqlScript(selectedProject.value.id,payload):await updateModelSqlScript(selectedProject.value.id,activeScriptId.value,payload);if(creating)activeScriptId.value=response.data.sqlScripts.at(-1)?.id||'';replaceProject(response.data);notify(creating?'SQL 记录已添加':'SQL 记录已保存')}
async function removeSqlScript(){if(!selectedProject.value||!activeScriptId.value)return;const response=await deleteModelSqlScript(selectedProject.value.id,activeScriptId.value);activeScriptId.value='';replaceProject(response.data);notify('SQL 记录已删除')}
async function pollSyncRun(run:ModelRunRecord){
  if(!selectedProject.value||!run.syncRunId)return
  activeModelRunId.value=run.id
  stopSyncPoll()
  try{
    const response=await refreshModelRunSync(selectedProject.value.id,run.id)
    const updated=response.data
    const current=selectedProject.value
    if(current){
      current.runs=current.runs.map(item=>item.id===updated.id?{...item,...updated}:item)
      if(updated.status==='success')current.healthNote='运行正常'
    }
    activeSyncRun.value=updated.syncRun||null
    activeRunMessage.value=updated.message
    if(updated.syncRun&&['执行中','排队中'].includes(updated.syncRun.status)){
      syncPollTimer=window.setTimeout(()=>pollSyncRun(updated),4000)
      return
    }
    await loadProjects()
    notify(updated.syncRun?.status==='成功'?'流水线执行成功':`流水线结束：${updated.syncRun?.status||runStatusLabel(updated.status)}`)
  }catch(error){
    notify(error instanceof Error?error.message:'无法刷新流水线执行状态')
  }
}
async function triggerPipeline(){
  if(!selectedProject.value)return
  if(!selectedProject.value.syncPipelineId){notify('请先选择并保存关联的数据同步流水线');return}
  triggeringPipeline.value=true
  try{
    if(canEdit.value)await saveProject()
    const response=await executeModelProject(selectedProject.value.id,{bizDate:bizDate.value||yesterdayDate(),syncPipelineId:selectedProject.value.syncPipelineId,trigger:'手动触发流水线'})
    await loadProjects()
    detailTab.value='schedule'
    activeRunMessage.value=response.data.message
    if(response.data.syncRunId)await pollSyncRun(response.data)
    else notify(response.data.message||'执行请求已登记')
  }catch(error){
    notify(error instanceof Error?error.message:'触发流水线失败')
  }finally{
    triggeringPipeline.value=false
  }
}
async function openSyncRun(run:ModelRunRecord){
  detailTab.value='schedule'
  await pollSyncRun(run)
}
async function runNow(){
  if(!selectedProject.value)return
  if(selectedProject.value.syncPipelineId){await triggerPipeline();return}
  await executeModelProject(selectedProject.value.id)
  await loadProjects()
  detailTab.value='runs'
  notify('未关联流水线，已登记待执行记录；请在执行周期中关联流水线后再手动触发')
}
function exportRuns(){if(!selectedProject.value)return;const headers=['执行编号','开始时间','触发方式','状态','耗时','同步运行','执行人','执行信息'];const rows=selectedProject.value.runs.map(run=>[run.runCode,run.startedAt,run.trigger,runStatusLabel(run.status),run.duration,run.syncRunId||'',run.operator,run.message]);const csv='\uFEFF'+[headers,...rows].map(row=>row.map(value=>`"${String(value).replaceAll('"','""')}"`).join(',')).join('\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download=`${selectedProject.value.code}-执行记录.csv`;link.click();URL.revokeObjectURL(url);notify('执行记录已导出')}
async function showHistory(){if(!selectedProject.value)return;const response=await listModelProjectRevisions(selectedProject.value.id);notify(`已保存 ${response.data.length} 个项目历史版本`)}
function openCreate(){createOpen.value=true}
async function createProject(record:Record<string,unknown>,mode:'draft'|'submit'){
  creatingProject.value=true
  try{const response=await createModelProject({...record,status:mode==='draft'?'planning':'developing',version:'V0.1',alertOwners:String(record.owner||''),modelLogic:String(record.modelLogic||'')});replaceProject(response.data);selectedId.value=response.data.id;createOpen.value=false;notify(mode==='draft'?'项目草稿已创建':'项目已创建，请继续完善逻辑与SQL')}catch{notify('项目创建失败，请检查必填项后重试')}
  finally{creatingProject.value=false}
}
async function toggleStep(step:{id:string;status:string}){if(!selectedProject.value)return;const response=await updateModelProjectStep(selectedProject.value.id,step.id,{status:step.status==='done'?'pending':'done'});replaceProject(response.data)}
function startEditStep(step:{id:string;title:string;detail:string}){editingStepId.value=step.id;stepDraft.value={title:step.title,detail:step.detail||''}}
function cancelEditStep(){editingStepId.value='';stepDraft.value={title:'',detail:''}}
async function saveStep(stepId:string){
  if(!selectedProject.value)return
  const title=stepDraft.value.title.trim()
  if(!title){notify('步骤标题不能为空');return}
  const response=await updateModelProjectStep(selectedProject.value.id,stepId,{title,detail:stepDraft.value.detail})
  replaceProject(response.data)
  cancelEditStep()
  notify('更新步骤已保存')
}
async function removeStep(stepId:string){
  if(!selectedProject.value)return
  const response=await deleteModelProjectStep(selectedProject.value.id,stepId)
  replaceProject(response.data)
  if(editingStepId.value===stepId)cancelEditStep()
  notify('更新步骤已删除')
}
async function addStep(){
  if(!selectedProject.value||!stepTitle.value.trim())return
  const response=await addModelProjectStep(selectedProject.value.id,{title:stepTitle.value.trim(),detail:stepDetail.value.trim()})
  stepTitle.value=''
  stepDetail.value=''
  replaceProject(response.data)
  notify('更新步骤已添加')
}
watch(detailTab,value=>{if(value==='schedule')loadSyncPipelines()})
async function downloadTemplate(){
  downloadingTemplate.value=true
  try{
    const blob=await downloadModelProjectImportTemplate() as unknown as Blob
    const url=URL.createObjectURL(blob)
    const link=document.createElement('a')
    link.href=url
    link.download='审监监测项目总台账导入模板.xlsx'
    link.click()
    URL.revokeObjectURL(url)
    notify('导入模板已下载')
  }catch{
    notify('导入模板下载失败')
  }finally{
    downloadingTemplate.value=false
  }
}
async function onImportFile(event:Event){
  const input=event.target as HTMLInputElement
  const file=input.files?.[0]
  input.value=''
  if(!file)return
  importing.value=true
  try{
    const response=await importMonitorProjectLedger(file,{refresh:true})
    await loadProjects()
    const report=response.data
    notify(`已导入台账：新增 ${report.inserted||0}，更新 ${report.updated||0}，跳过 ${report.skipped||0}`)
  }catch{
    notify('台账导入失败，请先下载导入模板并按表头填写')
  }finally{
    importing.value=false
  }
}
onMounted(()=>{loadProjects();bizDate.value=yesterdayDate();window.addEventListener('keydown',onKeydown)})
onUnmounted(()=>{window.removeEventListener('keydown',onKeydown);stopSyncPoll();window.clearTimeout(toastTimer)})
</script>

<style scoped>
.file-input{position:absolute;width:1px;height:1px;opacity:0;pointer-events:none}.model-page{max-width:1800px;margin:0 auto;padding:28px 30px 48px;color:var(--color-text)}button,input,select,textarea{font:inherit}.page-intro{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;margin-bottom:20px}.page-intro p{margin:0 0 6px;color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.16em}.page-intro h1{margin:0;color:var(--linsy-immersive-deep);font-size:34px;letter-spacing:-.04em}.page-intro>div>span{display:block;max-width:800px;margin-top:7px;color:var(--color-text-secondary);font-size:15px;line-height:1.7}.intro-actions{display:flex;align-items:center;gap:9px}.permission{display:flex;align-items:center;gap:8px;margin-right:4px;padding:9px 12px;border:1px solid #cce9e3;border-radius:11px;color:var(--linsy-immersive);background:var(--linsy-vitality-soft)}.permission span{font-size:12px}.permission strong{display:block}.intro-actions button,.detail-actions button,.section-toolbar button{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:40px;padding:0 15px;border:1px solid var(--color-border);border-radius:10px;color:var(--linsy-immersive);background:white;cursor:pointer}.intro-actions .primary,.detail-actions .run,.section-toolbar .save{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}
.overview-grid{display:grid;grid-template-columns:1.35fr repeat(4,1fr);gap:16px;margin-bottom:16px}.overview-card{min-height:120px;padding:20px;border:1px solid rgba(0,88,109,.08);border-radius:16px;background:white;box-shadow:var(--shadow-card)}.overview-card>span,.overview-card strong,.overview-card small{display:block}.overview-card>span{color:var(--color-text-secondary);font-size:13px;font-weight:650}.overview-card>strong{margin:8px 0 6px;font-size:32px;font-variant-numeric:tabular-nums;letter-spacing:-.04em;line-height:1}.overview-card small{color:var(--color-text-tertiary);font-size:12px;line-height:1.5}.overview-card small.positive{color:#11836f}.overview-card small.danger{color:#d76565}.overview-card.total{display:flex;align-items:center;justify-content:space-between;padding:16px 20px;background:linear-gradient(145deg,#00485a,#006d7e);color:white}.overview-card.total span,.overview-card.total small{display:block;color:rgba(255,255,255,.78)}.overview-card.total strong{display:block;margin:4px 0;font-size:36px}.ring{--progress:0deg;width:78px;height:78px;display:grid;place-content:center;border-radius:50%;text-align:center;background:radial-gradient(circle at center,#00586d 0 58%,transparent 59%),conic-gradient(#3aefd0 var(--progress),rgba(255,255,255,.15) 0)}.ring b{font-size:17px}.ring small{font-size: 12px!important}
.portfolio-panel{margin-bottom:16px;padding:18px 20px;border:1px solid var(--color-border);border-radius:17px;background:rgba(255,255,255,.88);box-shadow:var(--shadow-card)}.portfolio-head{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;margin-bottom:17px}.portfolio-head h2,.browser-title h2{margin:0;font-size:18px}.portfolio-head p,.browser-title p{margin:4px 0 0;color:var(--color-text-tertiary);font-size:12px}.legend{display:flex;gap:15px;color:var(--color-text-secondary);font-size: 12px}.legend span{display:flex;align-items:center;gap:5px}.legend i,.attention-list i,.run-row>i,.run-table-wrap td>i{width:7px;height:7px;border-radius:50%}.running,.success{background:#31b79f!important}.developing,.running.run-status{background:#e9b84d!important}.maintenance,.failed{background:#e16d6d!important}.disabled{background:#a7b2b5!important}.planning{background:#8ca3d5!important}.portfolio-body{display:grid;grid-template-columns:1.3fr .8fr 1fr;gap:25px;align-items:center}.status-distribution{display:grid;gap:9px}.distribution-row{display:grid;grid-template-columns:65px 1fr 24px;align-items:center;gap:9px;font-size: 12px}.distribution-row>div{height:7px;overflow:hidden;border-radius:99px;background:#edf3f2}.distribution-row i{display:block;height:100%;border-radius:99px}.distribution-row strong{text-align:right}.cycle-distribution{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.cycle-distribution span{padding:11px 8px;border-radius:10px;color:var(--color-text-secondary);text-align:center;font-size:12px;background:#f4f8f7}.cycle-distribution b{display:block;margin-bottom:3px;color:var(--linsy-immersive-deep);font-size:18px}.attention-list{display:grid;gap:6px}.attention-list>strong{margin-bottom:2px;font-size:13px}.attention-list button{display:grid;grid-template-columns:8px minmax(0,1fr) auto;align-items:center;gap:8px;padding:8px 10px;border:0;border-radius:8px;color:var(--color-text);text-align:left;background:transparent;cursor:pointer}.attention-list button:hover{background:#f3faf8}.attention-list span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px}.attention-list em{color:#9a3d3d;font-size:12px;font-style:normal}
.workspace-shell{border:1px solid var(--color-border);border-radius:19px;background:white;box-shadow:var(--shadow-card);overflow:hidden}.detail-mask{position:fixed;z-index:280;inset:0;display:grid;place-items:center;padding:28px;background:rgba(0,42,52,.42);backdrop-filter:blur(4px)}.project-detail{width:min(1180px,100%);max-height:calc(100vh - 56px);overflow:auto;border-radius:18px;box-shadow:var(--shadow-float)}.filter-bar{display:flex;flex-wrap:wrap;align-items:center;gap:12px;padding:16px;border-bottom:1px solid var(--color-border);background:#f7fbfa}.search-box{display:flex;flex:1 1 280px;align-items:center;gap:8px;min-width:220px;padding:10px 12px;border:1px solid var(--color-border);border-radius:10px;color:var(--color-text-tertiary);background:white}.search-box input{width:100%;border:0;outline:0;background:transparent}.status-filters{display:flex;flex-wrap:wrap;gap:4px;padding:4px;border-radius:12px;background:#e7f2ef}.status-filters button{padding:6px 10px;border:0;border-radius:8px;color:var(--color-text-secondary);font-size:12px;background:transparent;cursor:pointer}.status-filters button.active{color:var(--linsy-immersive);font-weight:700;background:white;box-shadow:0 1px 2px rgba(0,60,72,.08)}.status-filters b{margin-left:4px;font-variant-numeric:tabular-nums}.view-switch{display:flex;padding:3px;border-radius:10px;background:#e7f2ef}.view-switch button{padding:6px 10px;border:0;border-radius:8px;color:var(--color-text-secondary);font-size:12px;background:transparent;cursor:pointer}.view-switch button.active{color:var(--linsy-immersive);font-weight:700;background:white;box-shadow:0 1px 2px rgba(0,60,72,.08)}.view-switch button:focus-visible{outline:2px solid var(--linsy-vitality-strong);outline-offset:2px}.filter-count{margin-left:auto;color:var(--color-text-secondary);font-size:13px;font-weight:650}.project-table-wrap{max-height:min(680px,calc(100vh - 240px));overflow:auto}.project-table-wrap table{width:100%;min-width:1080px;border-collapse:collapse}.project-table-wrap th,.project-table-wrap td{padding:14px 16px;border-bottom:1px solid #e7f0ee;text-align:left;font-size:13px;vertical-align:middle}.project-table-wrap th{position:sticky;top:0;z-index:1;color:var(--color-text-secondary);font-size:12px;font-weight:650;background:#f7faf9}.project-table-wrap td:first-child{color:var(--linsy-immersive);font-weight:700;font-variant-numeric:tabular-nums}.project-table-wrap td strong{font-size:14px;font-weight:700;line-height:1.4}.project-table-wrap td small{display:block;margin-top:4px;color:var(--color-text-tertiary);font-size:12px}.project-table-wrap td:last-child{max-width:260px;overflow:hidden;color:var(--color-text-secondary);text-overflow:ellipsis;white-space:nowrap}.project-table-wrap tbody tr{cursor:pointer;transition:background .16s cubic-bezier(.16,1,.3,1)}.project-table-wrap tbody tr:hover{background:#f4fbf8}.project-table-wrap tbody tr.active{background:#eef9f6;box-shadow:inset 3px 0 0 #128f78}.project-table-wrap td i,.detail-identity i{display:inline-flex;align-items:center;width:auto;height:auto;padding:4px 8px;border-radius:999px;color:#31507a;font-size:12px;font-style:normal;font-weight:700;line-height:1.4;background:#e8f0fa!important}.project-table-wrap td i.running,.detail-identity i.running{color:#0f6b5c;background:#e3f6f1!important}.project-table-wrap td i.developing,.detail-identity i.developing{color:#8a5a10;background:#fff4dc!important}.project-table-wrap td i.maintenance,.detail-identity i.maintenance{color:#9a3d3d;background:#fdecec!important}.project-table-wrap td i.disabled,.detail-identity i.disabled{color:#5c6b6e;background:#eef2f2!important}.project-table-wrap td i.trial,.detail-identity i.trial,.project-table-wrap td i.planning,.detail-identity i.planning{color:#31507a;background:#e8f0fa!important}.empty{padding:40px 16px;text-align:center;color:var(--color-text-tertiary);font-size:13px}.script-list{display:grid;align-content:start;gap:6px}.script-list button{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;border:1px solid transparent;border-radius:10px;text-align:left;background:#f4f8f7;cursor:pointer}.script-list button.active{border-color:#a9eadd;background:white}.script-list strong{font-size:13px}.script-list span,.script-list p{color:var(--color-text-tertiary);font-size:12px}.script-editor{min-width:0}.script-editor>label{display:block;margin-bottom:10px}.script-editor input{width:100%;padding:9px 10px;border:1px solid var(--color-border);border-radius:8px;outline:0;background:#fbfdfc}
.project-detail{min-width:0;background:white}.detail-head{display:flex;align-items:flex-start;justify-content:space-between;gap:22px;padding:23px 25px 18px}.detail-identity>span{color:var(--linsy-vitality-strong);font-size:12px;font-weight:800;letter-spacing:.08em}.detail-identity h2{margin:6px 0;font-size:24px}.detail-identity>p{max-width:800px;margin:0;color:var(--color-text-secondary);font-size:12px;line-height:1.6}.detail-identity>div{display:flex;align-items:center;gap:7px;margin-top:12px}.detail-identity em{padding:4px 8px;border-radius:7px;color:var(--color-text-secondary);font-size:12px;font-style:normal;background:#f1f6f5}.detail-actions{display:flex;gap:8px;white-space:nowrap}.detail-tabs{display:flex;gap:4px;padding:0 24px;border-bottom:1px solid var(--color-border)}.detail-tabs button{position:relative;padding:11px 13px;border:0;color:var(--color-text-secondary);font-size:12px;background:transparent;cursor:pointer}.detail-tabs button.active{color:var(--linsy-immersive);font-weight:700}.detail-tabs button.active:after{position:absolute;right:9px;bottom:-1px;left:9px;height:2px;background:var(--linsy-vitality-strong);content:''}.detail-tabs b{margin-left:5px;padding:2px 5px;border-radius:6px;font-size: 12px;background:#edf4f2}.tab-content{padding:21px 24px 26px}.health-strip{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:16px}.health-strip article{padding:14px 15px;border-radius:12px;background:#f5f9f8}.health-strip span,.health-strip strong,.health-strip small{display:block}.health-strip span{color:var(--color-text-tertiary);font-size:12px}.health-strip strong{margin:5px 0 3px;font-size:16px}.health-strip small{color:var(--color-text-secondary);font-size:12px}.content-grid{display:grid;grid-template-columns:1.25fr .75fr;gap:14px}.info-card{padding:18px;border:1px solid var(--color-border);border-radius:14px}.card-title,.section-toolbar{display:flex;align-items:flex-start;justify-content:space-between;gap:16px}.card-title{margin-bottom:15px}.card-title h3,.section-toolbar h3{margin:0;font-size:16px}.card-title button{border:0;color:var(--linsy-immersive);font-size: 12px;background:transparent;cursor:pointer}.field-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:13px}.field-grid label>span,.description-field>span,.logic-editor>span,.dependency-panel label>span,.schedule-form label>span{display:block;margin-bottom:5px;color:var(--color-text-tertiary);font-size:12px}.field-grid strong{font-size:12px}.field-grid input,.field-grid select,.description-field textarea,.schedule-form input,.schedule-form select{width:100%;padding:9px 10px;border:1px solid var(--color-border);border-radius:8px;outline:0;background:#fbfdfc}.description-field{display:block;margin-top:14px}.description-field p{margin:0;font-size:12px;line-height:1.7}.description-field textarea{resize:vertical}.run-row{display:grid;grid-template-columns:8px 1fr auto auto;align-items:center;gap:9px;padding:10px 0;border-bottom:1px solid #eef2f1}.run-row:last-child{border:0}.run-row>div strong,.run-row>div span{display:block}.run-row>div strong{font-size:12px}.run-row>div span{margin-top:2px;color:var(--color-text-tertiary);font-size: 12px}.run-row em{color:var(--color-text-secondary);font-size: 12px;font-style:normal}.run-row>b{padding:3px 6px;border-radius:7px;color:white;font-size: 12px}
.section-toolbar{align-items:center;margin-bottom:17px}.section-toolbar p{margin:4px 0 0;color:var(--color-text-tertiary);font-size: 12px}.section-toolbar>div:last-child{display:flex;gap:7px}.logic-layout,.sql-layout,.schedule-grid{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:15px}.logic-editor{display:block}.logic-editor textarea,.dependency-panel textarea{width:100%;padding:16px;border:1px solid var(--color-border);border-radius:12px;outline:0;resize:vertical;font-size:13px;line-height:1.8;background:#fbfdfc}.logic-editor small{display:block;margin-top:6px;color:var(--color-text-tertiary);font-size: 12px;text-align:right}.logic-layout aside{display:grid;align-content:start;gap:9px}.logic-layout aside article{padding:13px;border-radius:11px;background:#f4f8f7}.logic-layout aside span{color:var(--color-text-tertiary);font-size: 12px}.logic-layout aside p,.logic-layout aside ol{margin:6px 0 0;padding-left:17px;font-size:12px;line-height:1.6}.logic-layout aside p{padding-left:0}.logic-layout aside button{padding:9px;border:1px solid var(--color-border);border-radius:9px;color:var(--linsy-immersive);background:white;cursor:pointer}.sql-layout{grid-template-columns:240px minmax(0,1fr)}.code-panel{overflow:hidden;border:1px solid #163b43;border-radius:13px;background:#082b34}.code-head{display:flex;align-items:center;justify-content:space-between;padding:10px 13px;color:#d7e9e7;font-size:12px;background:#0d3842}.code-head em{padding:3px 6px;border-radius:5px;color:#041e25;font-style:normal;font-weight:800;background:var(--linsy-vitality)}.code-body{display:flex;height:430px}.line-numbers{width:40px;overflow:hidden;padding:13px 8px;color:#54757b;text-align:right;font:11px/1.7 Consolas,monospace;background:#06262e}.line-numbers span{display:block}.code-body textarea{flex:1;padding:13px;border:0;outline:0;resize:none;color:#d9eeeb;font:12px/1.7 Consolas,monospace;background:#082b34;white-space:pre}.dependency-panel{padding:15px;border:1px solid var(--color-border);border-radius:13px}.dependency-panel h3{margin:0 0 13px;font-size:14px}.pipeline article{display:grid;grid-template-columns:24px 1fr;gap:9px}.pipeline article>b{width:24px;height:24px;display:grid;place-items:center;border-radius:50%;color:var(--linsy-immersive);font-size:12px;background:var(--linsy-vitality-soft)}.pipeline article span{display:block;margin-bottom:5px;font-size:12px;font-weight:700}.pipeline code{display:block;margin:3px 0;padding:5px 7px;border-radius:6px;color:#26545e;font-size: 12px;background:#f1f6f5}.pipeline p{margin:0;font-size:12px;line-height:1.5}.pipeline>i{display:block;width:1px;height:15px;margin:4px 0 4px 11px;background:#b8d5d0}.dependency-panel label{display:block;margin-top:15px}.dependency-panel textarea{padding:10px;font-size:12px;line-height:1.6}.schedule-grid{grid-template-columns:minmax(0,1fr) 330px}.schedule-form{display:grid;grid-template-columns:repeat(2,1fr);gap:15px;padding:18px;border:1px solid var(--color-border);border-radius:13px}.schedule-form .switch-row{display:flex;align-items:center;justify-content:space-between;padding:10px 12px;border-radius:9px;background:#f4f8f7}.schedule-form .switch-row span{margin:0}.switch-row input{width:18px;height:18px;accent-color:var(--linsy-immersive)}.schedule-preview{padding:25px;border-radius:14px;color:white;background:linear-gradient(145deg,#00495b,#006c79)}.schedule-preview>span{color:var(--linsy-vitality);font-size: 12px;font-weight:800;letter-spacing:.14em}.schedule-preview>strong{display:block;margin:9px 0 3px;font-size:20px}.schedule-preview>p{margin:0 0 22px;color:rgba(255,255,255,.62);font-size: 12px}.schedule-preview>div{padding:12px 0;border-top:1px solid rgba(255,255,255,.12)}.schedule-preview em,.schedule-preview b{display:block;font-style:normal}.schedule-preview em{color:rgba(255,255,255,.55);font-size: 12px}.schedule-preview b{margin-top:4px;font-size: 12px}.run-summary{display:flex;gap:30px;margin-bottom:14px;padding:13px 17px;border-radius:11px;background:#f4f8f7}.run-summary span{color:var(--color-text-secondary);font-size:12px}.run-summary b{margin-right:5px;color:var(--linsy-immersive-deep);font-size:16px}.run-table-wrap{overflow-x:auto;border:1px solid var(--color-border);border-radius:12px}.run-table-wrap table{width:100%;min-width:1080px;border-collapse:collapse}.run-table-wrap th,.run-table-wrap td{padding:11px 12px;border-bottom:1px solid #edf2f1;text-align:left;font-size:12px}.run-table-wrap th{color:var(--color-text-secondary);font-weight:600;background:#f7faf9}.run-table-wrap td>i{display:inline-block;margin-right:6px}.run-table-wrap td.error{color:#c95858}.run-table-wrap td button{border:0;color:var(--linsy-immersive);font-size:12px;background:transparent;cursor:pointer}.page-toast{position:fixed;z-index:310;right:28px;bottom:28px;display:flex;align-items:center;gap:7px;padding:13px 16px;border-radius:11px;color:white;font-size:13px;background:var(--linsy-immersive-deep);box-shadow:var(--shadow-float)}.toast-enter-active,.toast-leave-active{transition:var(--motion)}.toast-enter-from,.toast-leave-to{opacity:0;transform:translateY(10px)}
@media(max-width:1280px){.overview-grid{grid-template-columns:repeat(3,1fr)}.overview-card.total{grid-row:span 2}.portfolio-body{grid-template-columns:1fr 1fr}.attention-list{grid-column:1/-1}.content-grid{grid-template-columns:1fr}.logic-layout{grid-template-columns:1fr}}
@media(max-width:900px){.model-page{padding:20px 16px 36px}.page-intro{align-items:flex-start;flex-direction:column}.permission{display:none}.overview-grid{grid-template-columns:repeat(2,1fr)}.overview-card.total{grid-row:auto}.portfolio-body{grid-template-columns:1fr}.attention-list{grid-column:auto}.sql-layout{grid-template-columns:1fr}.detail-head{flex-direction:column}.health-strip{grid-template-columns:repeat(2,1fr)}.schedule-grid{grid-template-columns:1fr}}
@media(max-width:620px){.page-intro h1{font-size:29px}.intro-actions{width:100%;flex-wrap:wrap}.intro-actions button{flex:1}.overview-grid{gap:8px}.overview-card{min-height:100px;padding:14px}.portfolio-head{flex-direction:column}.legend{flex-wrap:wrap}.portfolio-body{gap:16px}.cycle-distribution{grid-template-columns:repeat(2,1fr)}.detail-head,.tab-content{padding-right:15px;padding-left:15px}.detail-tabs{overflow-x:auto;padding:0 11px}.detail-tabs button{white-space:nowrap}.detail-actions{width:100%}.detail-actions button{flex:1}.health-strip{grid-template-columns:1fr 1fr}.field-grid,.schedule-form{grid-template-columns:1fr}.sql-tab .section-toolbar,.runs-tab .section-toolbar{align-items:flex-start;flex-direction:column}.section-toolbar>div:last-child{flex-wrap:wrap}.run-summary{display:grid;grid-template-columns:1fr 1fr;gap:10px}.dependency-panel{display:block}.dependency-panel h3{grid-column:auto}}
.schedule-form{min-width:0;margin:0}
.schedule-form .full-row{grid-column:1/-1}
.schedule-form textarea{width:100%;padding:9px 10px;border:1px solid var(--color-border);border-radius:8px;outline:0;resize:vertical;background:#fbfdfc}
.trigger-bar{display:grid;grid-template-columns:220px 1fr;gap:14px;align-items:end;margin:14px 0 0;padding:14px 16px;border:1px solid var(--color-border);border-radius:12px;background:#f4f8f7}
.trigger-bar label>span{display:block;margin-bottom:5px;color:var(--color-text-tertiary);font-size:12px}
.trigger-bar input{width:100%;padding:9px 10px;border:1px solid var(--color-border);border-radius:8px;outline:0;background:white}
.trigger-bar p{margin:0;color:var(--color-text-secondary);font-size:12px;line-height:1.6}
.pipeline-hint{margin:12px 0 0;color:#ffd7a8;font-size: 12px;line-height:1.5}
.sync-run-panel{margin-top:18px;padding:16px;border:1px solid var(--color-border);border-radius:14px;background:#f7fbfa}
.sync-run-summary{margin:0 0 12px;color:var(--color-text-secondary);font-size:12px;line-height:1.6}
.sync-status{display:inline-flex;align-items:center;padding:3px 8px;border-radius:999px;color:#0f6b5c;font-size:12px;font-weight:700;background:#e3f6f1}
.sync-status[data-status='失败'],.sync-status[data-status='已取消'],.sync-status[data-status='未执行']{color:#9a3d3d;background:#fdecec}
.sync-status[data-status='执行中'],.sync-status[data-status='排队中']{color:#8a5a10;background:#fff4dc}
.sync-step-card{margin-top:10px;padding:12px;border:1px solid #e5efec;border-radius:12px;background:white}
.sync-step-head{display:flex;align-items:center;gap:8px;margin-bottom:8px}
.sync-step-head strong{font-size:13px}
.sync-step-head small{color:var(--color-text-tertiary);font-size: 12px}
.sync-note{margin:0;color:var(--color-text-secondary);font-size:12px}
.sync-mini-table{width:100%;margin-top:8px;border-collapse:collapse;font-size:12px}
.sync-mini-table th,.sync-mini-table td{padding:7px 8px;border-bottom:1px solid #edf2f1;text-align:left}
.sync-mini-table th{color:var(--color-text-secondary);font-weight:600;background:#f7faf9}
.sync-error{margin:8px 0 0;padding:10px;border-radius:8px;color:#9a3d3d;font:12px/1.5 Consolas,monospace;white-space:pre-wrap;background:#fff5f5}
.step-list{display:grid;gap:10px;margin-bottom:16px}
.step-card{padding:14px 16px;border:1px solid var(--color-border);border-radius:12px;background:#fbfdfc}
.step-card.editing{border-color:#a9eadd;background:white}
.step-card-head{display:flex;align-items:center;gap:10px}
.step-card-head strong{flex:1;font-size:14px}
.step-status{min-height:30px;padding:0 10px;border:1px solid var(--color-border);border-radius:8px;color:var(--linsy-immersive);background:white;cursor:pointer}
.step-status.readonly{display:inline-flex;align-items:center}
.step-actions{display:flex;gap:6px;margin-left:auto}
.step-actions button{min-height:30px;padding:0 10px;border:1px solid var(--color-border);border-radius:8px;color:var(--linsy-immersive);background:white;cursor:pointer}
.step-actions .save-inline{border-color:var(--linsy-immersive);color:white;background:var(--linsy-immersive)}
.step-actions .danger{color:#9a3d3d}
.step-title-input{flex:1;padding:8px 10px;border:1px solid var(--color-border);border-radius:8px;outline:0;background:white}
.step-detail{margin:10px 0 0;color:var(--color-text-secondary);font-size:12px;line-height:1.7;white-space:pre-wrap}
.step-card textarea,.step-create textarea{width:100%;margin-top:10px;padding:10px;border:1px solid var(--color-border);border-radius:8px;outline:0;resize:vertical;background:white}
.step-create{display:grid;grid-template-columns:1fr auto;gap:12px;align-items:end;padding:16px;border:1px dashed #b8d5d0;border-radius:12px}
.step-create .full-row{grid-column:1/-1}
.step-create label>span{display:block;margin-bottom:5px;color:var(--color-text-tertiary);font-size:12px}
.step-create input{width:100%;padding:9px 10px;border:1px solid var(--color-border);border-radius:8px;outline:0;background:#fbfdfc}
.step-create .save{justify-self:end}
</style>
