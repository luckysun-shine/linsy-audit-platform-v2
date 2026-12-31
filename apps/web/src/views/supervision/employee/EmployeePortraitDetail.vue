<template>
  <section class="ui-page employee-page portrait-detail">
    <div v-if="!emp" class="ui-empty ui-card">
      未找到该员工画像。
      <button type="button" @click="router.push('/supervision/employees')">返回检索</button>
    </div>
    <template v-else>
      <div class="detail-toolbar">
        <button type="button" class="ghost" @click="router.push('/supervision/employees')">← 返回检索</button>
        <div class="detail-toolbar-side">
          <div class="batch-pill">{{ employeePortrait.seed.batch }}</div>
          <label class="win-select">观察窗
            <select v-model="windowLabel">
              <option>近 30 日</option>
              <option>本季度</option>
              <option>近 12 个月</option>
            </select>
          </label>
        </div>
      </div>

      <EmployeeDemoNotice />

      <section class="profile" :class="`watch-${watchToneKey}`">
        <div class="profile-main">
          <div class="profile-mono" aria-hidden="true">{{ emp.name.slice(0, 1) }}</div>
          <div class="profile-id">
            <div class="profile-name">
              <h1>{{ emp.name }}</h1>
              <span class="profile-post">{{ emp.post }}</span>
              <span class="ui-status" :class="`ui-status--${employeePortrait.watchTone(watchLabel)}`">{{ watchLabel }}</span>
              <span class="ui-status" :class="`ui-status--${employeePortrait.riskTone(emp.postRisk.level)}`">{{ emp.postRisk.level }}敏感岗位</span>
              <span v-if="emp.completeness < 80" class="ui-status ui-status--warning">证据不足</span>
            </div>
            <p class="profile-path">{{ emp.id }} · {{ emp.orgPath }} · {{ emp.employType }} · {{ emp.status }} · {{ emp.site }}</p>
            <div class="profile-contact">
              <span>{{ emp.phone }}</span>
              <span>{{ emp.plateNo }}</span>
              <span>默认先看：{{ defaultGroupLabel }}</span>
            </div>
          </div>
          <div class="profile-actions">
            <button type="button" class="follow-btn" :class="followed ? 'is-on' : 'primary'" @click="toggleFollow">{{ followed ? '取消关注' : '关注' }}</button>
            <button type="button" @click="relOpen = true">补录外部关系</button>
          </div>
        </div>
        <dl class="profile-stats">
          <div><dt>司龄</dt><dd>{{ emp.tenure }}</dd></div>
          <div><dt>入职</dt><dd>{{ emp.hireDate }}</dd></div>
          <div><dt>{{ emp.leaveDate ? '离职' : '转正' }}</dt><dd>{{ emp.leaveDate || emp.regularDate }}</dd></div>
          <div><dt>人日 / 标注</dt><dd>{{ emp.days }} / {{ emp.marks }}</dd></div>
          <div><dt>费用申请</dt><dd>{{ employeePortrait.money(emp.applyAmount) }}<small> 元</small></dd></div>
          <div><dt>外部关系</dt><dd>{{ relations.length }}<small> 条</small></dd></div>
          <div>
            <dt>完整度</dt>
            <dd :class="{ 'is-low': emp.completeness < 80 }">{{ emp.completeness }}%<span class="mini-meter"><i :style="{ width: `${emp.completeness}%` }"></i></span></dd>
          </div>
        </dl>
        <div class="profile-foot">
          <dl class="profile-watch">
            <div><dt>岗位固有</dt><dd>{{ emp.watchParts.post }}</dd></div>
            <div><dt>观察窗事实</dt><dd>{{ emp.watchParts.fact }}</dd></div>
            <div><dt>监察痕迹</dt><dd>{{ emp.watchParts.trace }}</dd></div>
          </dl>
          <p class="profile-summary">{{ emp.summary }}</p>
        </div>
      </section>

      <div class="pano-head">
        <h2>八组全景</h2>
        <p class="employee-muted"><i class="pano-key danger"></i>异常 <i class="pano-key warn"></i>留意 <i class="pano-key"></i>平常 · 点一组在下方细读</p>
      </div>
      <div class="panorama" role="tablist">
        <button
          v-for="group in PORTRAIT_GROUPS"
          :key="group[0]"
          type="button"
          role="tab"
          class="pano-card"
          :class="[cardToneClass(group[0]), { active: dim === group[0] }]"
          :aria-selected="dim === group[0]"
          @click="dim = group[0]"
        >
          <span class="pano-top">
            <strong>{{ group[1] }}</strong>
            <em v-if="cardFlag(group[0])" class="pano-flag">{{ cardFlag(group[0]) }}</em>
          </span>
          <span class="pano-fact">{{ employeePortrait.panoramaFact(emp, relations, group[0]) }}</span>
        </button>
      </div>

      <div class="workbench">
        <div class="workbench-main">
          <section class="ui-card analysis-stage">
            <template v-if="dim === 'A'">
              <div class="stage-head">
                <h2>身份任职</h2>
                <p class="employee-muted">先看身份和任职，再看岗位能接触什么。岗位风险不说明这个人已经违规。</p>
              </div>
              <div class="profile-grid">
                <div>
                  <h3>基础信息</h3>
                  <dl class="info-grid">
                    <div v-for="item in identityRows" :key="item[0]"><dt>{{ item[0] }}</dt><dd>{{ item[1] }}</dd></div>
                  </dl>
                  <p class="employee-muted">展示本人电话和登记车牌。不展示终端账号。</p>
                </div>
                <div>
                  <h3>岗位与固有风险</h3>
                  <p><span class="ui-status" :class="`ui-status--${employeePortrait.riskTone(emp.postRisk.level)}`">{{ emp.postRisk.level }}敏感岗位</span> 评估版本 {{ emp.postRisk.version }}</p>
                  <div class="hit-list"><span v-for="hit in emp.postRisk.hits" :key="hit" class="ui-status">{{ hit }}</span></div>
                  <AppEChart :option="riskRadar" :height="248" />
                  <div class="risk-dims">
                    <div v-for="item in emp.postRisk.dims" :key="item.name">
                      <small>{{ item.name }}</small>
                      <span class="ui-status" :class="`ui-status--${employeePortrait.riskTone(item.level)}`">{{ item.level }}</span>
                    </div>
                  </div>
                  <h3>关键权限</h3>
                  <ul><li v-for="perm in emp.postRisk.perms" :key="perm">{{ perm }}</li></ul>
                  <p>{{ emp.postRisk.baseline }}</p>
                </div>
              </div>
              <h3>任职时间线</h3>
              <ol class="tenure">
                <li v-for="item in tenureEvents" :key="item.date + item.kind" class="tenure-item" :class="`kind-${item.kind || '任职'}`">
                  <div class="tenure-mark"><b>{{ item.date.slice(0, 4) }}</b><span>{{ item.date.slice(5) }}</span></div>
                  <div class="tenure-body">
                    <strong>{{ item.kind || '任职' }}</strong>
                    <p>{{ item.text }}</p>
                  </div>
                </li>
              </ol>
            </template>

            <template v-else-if="dim === 'B'">
              <div class="stage-head">
                <h2>履职行为</h2>
                <p class="employee-muted">同一组里切换轨迹、考勤公务、费用和审批经办。</p>
              </div>
              <div class="seg">
                <button v-for="item in subTabs" :key="item[0]" type="button" :class="{ active: sub === item[0] }" @click="sub = item[0]">{{ item[1] }}</button>
              </div>
              <template v-if="sub === 'track'">
                <p>城市路径 {{ emp.trajectory.cities }} · 在园 {{ emp.trajectory.onSite }} 日 · 差旅 {{ emp.trajectory.travel }} 日 · 画不出 {{ emp.trajectory.unknown }} 日</p>
                <AppEChart :option="patternOption" :height="248" />
                <div class="cal-legend">
                  <span v-for="(label, key) in employeePortrait.seed.patternLabel" :key="key"><i class="swatch" :class="`p-${key}`"></i>{{ label }}</span>
                </div>
                <div v-for="group in calendarGroups" :key="group.month" class="cal-month">
                  <h4>{{ group.month.slice(0, 4) }} 年 {{ Number(group.month.slice(5)) }} 月</h4>
                  <div class="cal-grid">
                    <button
                      v-for="day in group.days"
                      :key="day.date"
                      type="button"
                      class="cal-cell"
                      :class="[`p-${day.pattern}`, { marked: Boolean(day.mark) }]"
                      :title="`${day.date} ${day.label}`"
                      @click="openDay(day.date)"
                    >
                      <b>{{ day.date.slice(8) }}</b>
                      <small>周{{ employeePortrait.weekday(day.date) }} · {{ day.city }}</small>
                      <em>{{ day.mark || day.label }}</em>
                    </button>
                  </div>
                </div>
                <p><button type="button" class="row-link" @click="jumpTrajectory()">打开轨迹台账，按该员工继续下钻</button></p>
              </template>
              <template v-else-if="sub === 'attend'">
                <h3>考勤制度侧</h3>
                <div class="employee-table-wrap">
                  <table class="employee-table portrait-ledger">
                    <thead><tr><th>项目</th><th>观察窗事实</th></tr></thead>
                    <tbody>
                      <tr v-for="row in emp.attendanceRows" :key="row.item"><td>{{ row.item }}</td><td>{{ row.value }}</td></tr>
                      <tr v-if="!emp.attendanceRows.length"><td colspan="2">本层暂无记录。</td></tr>
                    </tbody>
                  </table>
                </div>
                <p class="employee-muted">{{ emp.attendance }}</p>
                <h3>公务出行</h3>
                <div class="employee-table-wrap">
                  <table class="employee-table portrait-ledger">
                    <thead><tr><th>单号</th><th>类型</th><th>城市</th><th>日期</th><th>与轨迹</th></tr></thead>
                    <tbody>
                      <tr v-for="row in emp.trips" :key="row.no" class="is-clickable" tabindex="0" @click="openDrill(row.no)" @keydown.enter.prevent="openDrill(row.no)" @keydown.space.prevent="openDrill(row.no)"><td>{{ row.no }}</td><td>{{ row.kind }}</td><td>{{ row.city }}</td><td>{{ row.date }}</td><td>{{ row.align }}</td></tr>
                      <tr v-if="!emp.trips.length"><td colspan="5">本层暂无记录。</td></tr>
                    </tbody>
                  </table>
                </div>
                <p>{{ emp.officialTrip }}</p>
              </template>
              <template v-else-if="sub === 'expense'">
                <div class="split-3">
                  <article class="fact-card"><small>申请</small><strong>{{ emp.expense.apply.length }} 笔 · {{ employeePortrait.money(emp.applyAmount) }} 元</strong></article>
                  <article class="fact-card"><small>审批通过</small><strong>{{ emp.expense.apply.filter((row) => row.status.includes('通过')).length }} 笔</strong></article>
                  <article class="fact-card"><small>已支付</small><strong>{{ employeePortrait.money(emp.expense.occur.paid) }} 元</strong></article>
                </div>
                <div class="split-3">
                  <article class="fact-card"><small>发生 · 机票</small><strong>{{ employeePortrait.money(emp.expense.occur.flight) }} 元</strong></article>
                  <article class="fact-card"><small>发生 · 酒店</small><strong>{{ employeePortrait.money(emp.expense.occur.hotel) }} 元</strong></article>
                  <article class="fact-card"><small>发生 · 打车</small><strong>{{ employeePortrait.money(emp.expense.occur.taxi) }} 元</strong></article>
                </div>
                <AppEChart :option="expenseOption" :height="248" />
                <div class="employee-table-wrap">
                  <table class="employee-table portrait-ledger">
                    <thead><tr><th>单号</th><th>类型</th><th>事项</th><th>金额</th><th>状态</th><th>对象</th></tr></thead>
                    <tbody>
                      <tr v-for="row in emp.expense.apply" :key="row.no" class="is-clickable" tabindex="0" :class="{ linked: linkKey === row.partner }" @click="openBill(row.no, row.partner)" @keydown.enter.prevent="openBill(row.no, row.partner)" @keydown.space.prevent="openBill(row.no, row.partner)">
                        <td>{{ row.no }}</td><td>{{ row.type }}</td><td>{{ row.item }}</td><td class="num">{{ employeePortrait.money(row.amount) }}</td><td>{{ row.status }}</td><td>{{ row.partner }}</td>
                      </tr>
                      <tr v-if="!emp.expense.apply.length"><td colspan="6">本层暂无记录。</td></tr>
                    </tbody>
                  </table>
                </div>
              </template>
              <template v-else>
                <AppEChart v-if="emp.handle.length" :option="handleOption" :height="248" />
                <h3>审批</h3>
                <div class="employee-table-wrap">
                  <table class="employee-table portrait-ledger">
                    <thead><tr><th>单号</th><th>申请人</th><th>事项</th><th>金额</th><th>结果</th></tr></thead>
                    <tbody>
                      <tr v-for="row in emp.approve" :key="row.no" class="is-clickable" tabindex="0" @click="openDrill(row.no)" @keydown.enter.prevent="openDrill(row.no)" @keydown.space.prevent="openDrill(row.no)"><td>{{ row.no }}</td><td>{{ row.applicant }}</td><td>{{ row.item }}</td><td class="num">{{ employeePortrait.money(row.amount) }}</td><td>{{ row.result }}</td></tr>
                      <tr v-if="!emp.approve.length"><td colspan="5">本层暂无记录。</td></tr>
                    </tbody>
                  </table>
                </div>
                <h3>经办</h3>
                <div class="employee-table-wrap">
                  <table class="employee-table portrait-ledger">
                    <thead><tr><th>对象</th><th>类型</th><th>次数</th><th>金额</th><th>说明</th></tr></thead>
                    <tbody>
                      <tr v-for="row in emp.handle" :key="row.partner + row.kind" class="is-clickable" tabindex="0" :class="{ linked: linkKey === row.partner }" @click="openBill(row.partner, row.partner)" @keydown.enter.prevent="openBill(row.partner, row.partner)" @keydown.space.prevent="openBill(row.partner, row.partner)">
                        <td>{{ row.partner }}</td><td>{{ row.kind }}</td><td class="num">{{ row.count }}</td><td class="num">{{ employeePortrait.money(row.amount) }}</td><td>{{ row.note }}</td>
                      </tr>
                      <tr v-if="!emp.handle.length"><td colspan="5">本层暂无记录。</td></tr>
                    </tbody>
                  </table>
                </div>
              </template>
            </template>

            <template v-else-if="dim === 'C'">
              <div class="stage-head">
                <h2>外部关联</h2>
                <p class="employee-muted">主对象是合作商、外部公司和外部自然人。内部共现放在辅栏，不计入外部关系。</p>
              </div>
              <div class="seg">
                <button v-for="item in ['', '已报备', '监察掌握', '系统发现']" :key="item || 'all'" type="button" :class="{ active: relSource === item }" @click="relSource = item">{{ item || '全部来源' }}</button>
              </div>
              <div class="chart-legend">
                <span><i style="background:#16a085"></i>已报备</span>
                <span><i style="background:#e99d39"></i>监察掌握</span>
                <span><i style="background:#e45c64"></i>系统发现</span>
              </div>
              <AppEChart :option="relationOption" :height="320" @chart-click="onRelationClick" />
              <div class="employee-table-wrap">
                <table class="employee-table portrait-ledger">
                  <thead><tr><th>对象</th><th>类型</th><th>关系</th><th>来源</th><th>证据</th></tr></thead>
                  <tbody>
                    <tr
                      v-for="row in shownRelations"
                      :key="row.target + row.evidence"
                      :class="{ linked: linkKey === row.target }"
                      @click="openBill(row.evidence, row.target)"
                    >
                      <td>
                        <button v-if="row.type === '合作商'" type="button" class="row-link" @click.stop="router.push('/supervision/partners')">{{ row.target }}</button>
                        <span v-else>{{ row.target }}</span>
                      </td>
                      <td>{{ row.type }}</td><td>{{ row.rel }}</td><td>{{ row.source }}</td><td>{{ row.evidence }}</td>
                    </tr>
                    <tr v-if="!shownRelations.length"><td colspan="5">本层暂无记录。</td></tr>
                  </tbody>
                </table>
              </div>
              <h3>内部共现</h3>
              <ul v-if="emp.cooccur.length"><li v-for="item in emp.cooccur" :key="item.text">{{ item.text }}</li></ul>
              <p v-else class="employee-muted">本窗无内部共现记录。</p>
            </template>

            <template v-else-if="dim === 'D'">
              <div class="stage-head">
                <h2>系统权限</h2>
                <p class="employee-muted">只展示系统名、时间和结果，不展示账号、IP 和操作内容。</p>
              </div>
              <h3>登录</h3>
              <div class="employee-table-wrap">
                <table class="employee-table portrait-ledger">
                  <thead><tr><th>日期</th><th>系统</th><th>结果</th><th>标记</th></tr></thead>
                  <tbody>
                    <tr v-for="row in emp.logins" :key="row.date + row.system" class="is-clickable" tabindex="0" @click="openDrill(row.system)" @keydown.enter.prevent="openDrill(row.system)" @keydown.space.prevent="openDrill(row.system)"><td>{{ row.date }}</td><td>{{ row.system }}</td><td>{{ row.result }}</td><td>{{ row.flag }}</td></tr>
                    <tr v-if="!emp.logins.length"><td colspan="4">本层暂无记录。</td></tr>
                  </tbody>
                </table>
              </div>
              <h3>权限变更</h3>
              <ul v-if="emp.permChanges.length"><li v-for="item in emp.permChanges" :key="item.date + item.text">{{ item.date }} · {{ item.text }}</li></ul>
              <p v-else class="employee-muted">观察窗内无权限变更。</p>
              <p>{{ emp.access }}</p>
              <h3>资产占用</h3>
              <div class="employee-table-wrap">
                <table class="employee-table portrait-ledger">
                  <thead><tr><th>资产</th><th>状态</th></tr></thead>
                  <tbody>
                    <tr v-for="row in emp.assetItems" :key="row.name"><td>{{ row.name }}</td><td>{{ row.state }}</td></tr>
                    <tr v-if="!emp.assetItems.length"><td colspan="2">本层暂无记录。</td></tr>
                  </tbody>
                </table>
              </div>
              <p>{{ emp.assets }}</p>
            </template>

            <template v-else-if="dim === 'E'">
              <div class="stage-head">
                <h2>制度履约</h2>
                <p class="employee-muted">只写申报、礼品、回避和培训的完成情况。</p>
              </div>
              <div class="employee-table-wrap">
                <table class="employee-table portrait-ledger">
                  <thead><tr><th>事项</th><th>结果</th><th>说明</th></tr></thead>
                  <tbody>
                    <tr v-for="row in emp.complianceItems" :key="row.item"><td>{{ row.item }}</td><td>{{ row.result }}</td><td>{{ row.note }}</td></tr>
                    <tr v-if="!emp.complianceItems.length"><td colspan="3">本层暂无记录。</td></tr>
                  </tbody>
                </table>
              </div>
              <p>{{ emp.compliance }}</p>
            </template>

            <template v-else-if="dim === 'F'">
              <div class="stage-head">
                <h2>监察痕迹</h2>
                <p class="employee-muted">备注、线索、案件角色和整改闭环。举报人身份不进画像。</p>
              </div>
              <p>{{ emp.caseRole }}</p>
              <h3>组织记录</h3>
              <div class="employee-table-wrap">
                <table class="employee-table portrait-ledger">
                  <thead><tr><th>编号</th><th>角色</th><th>状态</th><th>日期</th><th>内容</th></tr></thead>
                  <tbody>
                    <tr v-for="row in emp.cases" :key="row.no" class="is-clickable" tabindex="0" @click="openDrill(row.no)" @keydown.enter.prevent="openDrill(row.no)" @keydown.space.prevent="openDrill(row.no)"><td>{{ row.no }}</td><td>{{ row.role }}</td><td>{{ row.status }}</td><td>{{ row.date }}</td><td>{{ row.text }}</td></tr>
                    <tr v-if="!emp.cases.length"><td colspan="5">本层暂无记录。</td></tr>
                  </tbody>
                </table>
              </div>
              <h3>备注</h3>
              <ul v-if="emp.traces.length"><li v-for="item in emp.traces" :key="item.date + item.text">{{ item.date }} · {{ item.text }}</li></ul>
              <p v-else class="employee-muted">暂无备注。</p>
            </template>

            <template v-else-if="dim === 'G'">
              <div class="stage-head">
                <h2>数据完整</h2>
                <p class="employee-muted">完整度低时，关注等级旁显示证据不足。报备源未接入时，不能读成没有外部关系。</p>
              </div>
              <div class="split-3">
                <article class="fact-card"><small>完整度</small><strong>{{ emp.completeness }}%</strong></article>
                <article class="fact-card"><small>人日</small><strong>{{ emp.signals.actual || emp.days }} / {{ emp.signals.expected || emp.days }}</strong></article>
                <article class="fact-card"><small>关系匹配</small><strong>{{ emp.matchRate || '—' }}</strong></article>
              </div>
              <div class="fact-line"><span>人脸覆盖天数</span><b>{{ emp.signals.face || 0 }}</b></div>
              <div class="fact-line"><span>终端会话覆盖天数</span><b>{{ emp.signals.session || 0 }}</b></div>
              <div class="fact-line"><span>城际票覆盖天数</span><b>{{ emp.signals.ticket || 0 }}</b></div>
              <div class="fact-line"><span>画不出天数</span><b>{{ emp.trajectory.unknown }}</b></div>
              <h3>缺口</h3>
              <ul v-if="emp.gaps.length"><li v-for="item in emp.gaps" :key="item">{{ item }}</li></ul>
              <p v-else class="employee-muted">当前演示数据未列出缺口。</p>
              <h3>未接入源</h3>
              <ul v-if="emp.unconnected.length"><li v-for="item in emp.unconnected" :key="item">{{ item }}</li></ul>
              <p v-else class="employee-muted">本窗演示数据未列出未接入源。</p>
            </template>

            <template v-else>
              <div class="stage-head">
                <h2>同期对照</h2>
                <p class="employee-muted">只和本人上期、同岗中位、调岗后 90 天比，不出现人名榜。</p>
              </div>
              <div class="seg">
                <button type="button" :class="{ active: compare === 'peer' }" @click="compare = 'peer'">同岗中位</button>
                <button type="button" :class="{ active: compare === 'prev' }" @click="compare = 'prev'">本人上期</button>
                <button type="button" :class="{ active: compare === 'after' }" @click="compare = 'after'">调岗后 90 天</button>
              </div>
              <AppEChart :option="compareOption" :height="248" />
              <ul class="compare-list">
                <li v-for="row in compareRows" :key="row[0]"><span>{{ row[0] }}</span><b>{{ row[1] }}</b><em>{{ compareLabel }} {{ row[2] }}</em></li>
              </ul>
              <p class="employee-muted">{{ emp.compare }}</p>
            </template>
          </section>
        </div>

        <aside class="workbench-rail">
          <section class="ui-card rail-block">
            <h2>本窗要点</h2>
            <p class="employee-muted">先看这几条事实。和本人上期、同岗的对照在「同期对照」。</p>
            <button
              v-for="item in points"
              :key="item.label + item.text"
              type="button"
              class="point"
              :disabled="!item.drill"
              @click="item.drill && openDrill(item.drill)"
            >
              <span class="ui-status" :class="pointTone(item.tone)">{{ item.label }}</span>
              <span>{{ item.text }}</span>
            </button>
          </section>
          <section class="ui-card rail-block">
            <h2>关键证据</h2>
            <ul v-if="evidence.length" class="evidence-list">
              <li v-for="item in evidence" :key="item.drill">
                <button type="button" class="row-link" @click="openDrill(item.drill)">{{ item.text }}</button>
              </li>
            </ul>
            <p v-else class="employee-muted">本窗没有可点开的单据。</p>
          </section>
        </aside>
      </div>
    </template>

    <div v-if="drawerOpen" class="drawer-mask open" @click="closeDrawer"></div>
    <aside v-if="drawerOpen" class="drawer" role="dialog" aria-modal="true">
      <template v-if="drawerMode === 'day'">
        <h2>人日事实</h2>
        <p><strong>{{ drawerDate }}</strong> · 周{{ employeePortrait.weekday(drawerDate) }} · {{ drawerCell?.label || '' }} · {{ drawerCell?.city || '' }}</p>
        <ul class="day-facts"><li v-for="fact in drawerFacts" :key="fact">{{ fact }}</li></ul>
        <p class="employee-muted">演示环境在此打开该人日。正式系统跳到轨迹台账并展开该人日。</p>
        <p><button type="button" class="row-link" @click="jumpTrajectory(drawerDate)">打开轨迹台账</button></p>
        <button type="button" @click="closeDrawer">关闭</button>
      </template>
      <template v-else>
        <h2>只读下钻</h2>
        <p><strong>{{ drawerSubject }}</strong></p>
        <p v-if="drawerBill">{{ drawerBill.type }} · {{ drawerBill.item }} · {{ employeePortrait.money(drawerBill.amount) }} 元 · {{ drawerBill.status }} · 对象 {{ drawerBill.partner }}</p>
        <p v-if="drawerRel">{{ drawerRel.target }} · {{ drawerRel.rel }} · {{ drawerRel.source }}<br />{{ drawerRel.evidence }}</p>
        <p class="employee-muted">演示环境展示证据入口。正式系统在此打开原单、轨迹或合作商画像。</p>
        <button type="button" @click="closeDrawer">关闭</button>
      </template>
    </aside>

    <div v-if="relOpen" class="drawer-mask open" @click="relOpen = false"></div>
    <div v-if="relOpen" class="modal" role="dialog" aria-modal="true">
      <h2>补录外部关系</h2>
      <form class="ui-stack" @submit.prevent="saveRelation">
        <label>对象名称<input v-model.trim="relForm.target" required /></label>
        <label>对象类型
          <select v-model="relForm.type">
            <option>合作商</option>
            <option>经销商</option>
            <option>外部公司</option>
            <option>外部自然人</option>
          </select>
        </label>
        <label>关系类型
          <select v-model="relForm.rel">
            <option>业务对接</option>
            <option>亲属</option>
            <option>持股或投资</option>
            <option>前员工关联</option>
            <option>其他</option>
          </select>
        </label>
        <label>证据摘要<textarea v-model.trim="relForm.evidence" placeholder="走访记录、线索编号或来源说明" required></textarea></label>
        <div class="ui-cluster">
          <button class="primary" type="submit">保存</button>
          <button type="button" @click="relOpen = false">取消</button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import AppEChart from '@/components/charts/AppEChart.vue'
import {
  employeePortrait, PORTRAIT_GROUPS, type CompareMode, type PortraitGroup, type PortraitRelation, type PortraitSub,
} from '@/api/employeePortrait'
import EmployeeDemoNotice from './EmployeeDemoNotice.vue'
import './employee.css'

const route = useRoute()
const router = useRouter()
const emp = computed(() => employeePortrait.get(String(route.params.id || '')))
const dim = ref<PortraitGroup>('A')
const sub = ref<PortraitSub>('track')
const compare = ref<CompareMode>('peer')
const relSource = ref('')
const linkKey = ref('')
const windowLabel = ref(sessionStorage.getItem('portrait-win') || employeePortrait.seed.windowLabel)
const relOpen = ref(false)
const relTick = ref(0)
const relForm = ref<PortraitRelation>({ target: '', type: '合作商', rel: '业务对接', source: '监察掌握', evidence: '' })
const subTabs: Array<[PortraitSub, string]> = [['track', '轨迹'], ['attend', '考勤与公务'], ['expense', '费用三段'], ['handle', '审批与经办']]
const drawerOpen = ref(false)
const drawerMode = ref<'day' | 'drill'>('drill')
const drawerDate = ref('')
const drawerSubject = ref('')

watch(windowLabel, (value) => { sessionStorage.setItem('portrait-win', value) })
watch(() => emp.value?.id, () => {
  if (!emp.value) return
  const view = employeePortrait.defaultView(emp.value)
  dim.value = view.dim
  sub.value = view.sub
  relSource.value = ''
  linkKey.value = ''
  compare.value = 'peer'
}, { immediate: true })

const relations = computed(() => { relTick.value; return emp.value ? employeePortrait.relationsOf(emp.value) : [] })
const followed = computed(() => { relTick.value; return emp.value ? employeePortrait.followed(emp.value) : false })
const watchLabel = computed(() => emp.value ? employeePortrait.displayWatch(emp.value) : '一般')
const watchToneKey = computed(() => {
  const tone = employeePortrait.watchTone(watchLabel.value)
  return tone === 'warning' ? 'warn' : tone
})
const defaultGroupLabel = computed(() => PORTRAIT_GROUPS.find((item) => item[0] === (emp.value ? employeePortrait.defaultGroup(emp.value) : 'A'))?.[1] || '身份任职')
const shownRelations = computed(() => relations.value.filter((item) => !relSource.value || item.source === relSource.value))
const identityRows = computed(() => emp.value ? [
  ['工号', emp.value.id], ['姓名', emp.value.name], ['部门', emp.value.orgPath], ['岗位', emp.value.post],
  ['岗位类型', emp.value.postType], ['用工类型', emp.value.employType], ['在职状态', emp.value.status], ['常驻场地', emp.value.site],
  ['入职日', emp.value.hireDate], ['转正日', emp.value.regularDate], ['离职日', emp.value.leaveDate || '—'], ['司龄', emp.value.tenure],
  ['联系电话', emp.value.phone], ['车牌号码', emp.value.plateNo], ['终端绑定', emp.value.terminalBound],
] : [])
const tenureEvents = computed(() => (emp.value?.lifecycle || []).slice().sort((a, b) => a.date.localeCompare(b.date)))
const calendarGroups = computed(() => {
  const groups: Array<{ month: string; days: NonNullable<typeof emp.value>['analysis']['calendar'] }> = []
  ;(emp.value?.analysis.calendar || []).forEach((day) => {
    const month = day.date.slice(0, 7)
    if (!groups.length || groups[groups.length - 1].month !== month) groups.push({ month, days: [] })
    groups[groups.length - 1].days.push(day)
  })
  return groups
})
const points = computed(() => emp.value ? employeePortrait.windowPoints(emp.value, relations.value) : [])
const evidence = computed(() => emp.value ? employeePortrait.evidenceItems(emp.value) : [])
const compareBase = computed(() => emp.value?.analysis[compare.value])
const compareLabel = computed(() => compare.value === 'peer' ? '同岗中位' : compare.value === 'prev' ? '本人上期' : '调岗后 90 天')
const compareRows = computed(() => {
  if (!emp.value || !compareBase.value) return []
  return [
    ['标注天数', emp.value.marks, compareBase.value.marks],
    ['申请笔数', emp.value.expense.apply.length, compareBase.value.applyCount],
    ['已支付', emp.value.expense.occur.paid, compareBase.value.paid],
    ['外部关系', relations.value.length, compareBase.value.relations],
    ['差旅天数', emp.value.trajectory.travel, compareBase.value.travel],
  ] as Array<[string, number, number]>
})
const drawerDay = computed(() => emp.value ? employeePortrait.dayFactsOf(emp.value, drawerDate.value) : { cell: undefined, facts: [] })
const drawerCell = computed(() => drawerDay.value.cell)
const drawerFacts = computed(() => drawerDay.value.facts)
const drawerBill = computed(() => emp.value?.expense.apply.find((row) => drawerSubject.value.includes(row.no)))
const drawerRel = computed(() => relations.value.find((row) => drawerSubject.value.includes(row.target) || drawerSubject.value.includes(row.evidence)))

const chartInk = '#15363d'
const chartMute = '#688087'
const chartLine = '#e3ecea'
const chartTeal = '#00586D'
const chartTip = { backgroundColor: '#003d4c', borderWidth: 0, padding: [8, 10] as [number, number], textStyle: { color: '#fff', fontSize: 12 } }

const riskRadar = computed<EChartsCoreOption>(() => ({
  tooltip: chartTip,
  radar: {
    indicator: (emp.value?.postRisk.dims || []).map((item) => ({ name: item.name, max: 3 })),
    radius: '66%',
    center: ['50%', '54%'],
    axisName: { color: chartInk, fontSize: 12 },
    splitNumber: 3,
    axisLine: { lineStyle: { color: '#d7e5e2' } },
    splitLine: { lineStyle: { color: chartLine } },
    splitArea: { areaStyle: { color: ['#ffffff', '#f4faf8'] } },
  },
  series: [{
    type: 'radar',
    symbol: 'circle',
    symbolSize: 6,
    data: [{
      value: (emp.value?.postRisk.dims || []).map((item) => item.level === '高' ? 3 : item.level === '中' ? 2 : 1),
      name: '岗位风险',
      areaStyle: { color: 'rgba(0,88,109,0.14)' },
      lineStyle: { color: chartTeal, width: 2 },
      itemStyle: { color: chartTeal },
    }],
  }],
}))
const patternOption = computed<EChartsCoreOption>(() => ({
  tooltip: { trigger: 'axis', ...chartTip },
  grid: { left: 108, right: 20, top: 16, bottom: 16 },
  xAxis: { type: 'value', minInterval: 1, axisLabel: { color: chartMute, fontSize: 11 }, splitLine: { lineStyle: { color: '#eef3f2' } } },
  yAxis: {
    type: 'category',
    data: (emp.value?.analysis.patterns || []).map((item) => employeePortrait.seed.patternLabel[item.key] || item.key),
    axisTick: { show: false },
    axisLine: { lineStyle: { color: chartLine } },
    axisLabel: { color: chartMute, fontSize: 12 },
  },
  series: [{ type: 'bar', data: (emp.value?.analysis.patterns || []).map((item) => item.days), itemStyle: { color: chartTeal, borderRadius: [0, 4, 4, 0] }, barWidth: 12 }],
}))
const expenseOption = computed<EChartsCoreOption>(() => ({
  color: [chartTeal, '#149a86'],
  tooltip: { trigger: 'axis', ...chartTip },
  legend: { data: ['申请', '已支付'], top: 8, itemWidth: 10, itemHeight: 10, textStyle: { color: chartMute, fontSize: 12 } },
  grid: { left: 56, right: 16, top: 44, bottom: 28 },
  xAxis: { type: 'category', data: (emp.value?.analysis.expenseMix || []).map((item) => item.name), axisTick: { show: false }, axisLine: { lineStyle: { color: chartLine } }, axisLabel: { color: chartMute, fontSize: 12 } },
  yAxis: { type: 'value', axisLabel: { color: chartMute, fontSize: 11 }, splitLine: { lineStyle: { color: '#eef3f2' } } },
  series: [
    { name: '申请', type: 'bar', barWidth: 14, data: (emp.value?.analysis.expenseMix || []).map((item) => item.apply), itemStyle: { borderRadius: [4, 4, 0, 0] } },
    { name: '已支付', type: 'bar', barWidth: 14, data: (emp.value?.analysis.expenseMix || []).map((item) => item.paid), itemStyle: { borderRadius: [4, 4, 0, 0] } },
  ],
}))
const handleOption = computed<EChartsCoreOption>(() => ({
  tooltip: { trigger: 'axis', ...chartTip },
  grid: { left: 108, right: 24, top: 16, bottom: 16 },
  xAxis: { type: 'value', axisLabel: { color: chartMute, fontSize: 11 }, splitLine: { lineStyle: { color: '#eef3f2' } } },
  yAxis: {
    type: 'category',
    data: (emp.value?.handle || []).map((item) => item.partner),
    axisTick: { show: false },
    axisLine: { lineStyle: { color: chartLine } },
    axisLabel: { color: chartMute, fontSize: 12 },
  },
  series: [{ type: 'bar', data: (emp.value?.handle || []).map((item) => item.amount), itemStyle: { color: chartTeal, borderRadius: [0, 4, 4, 0] }, barWidth: 14 }],
}))
const relationOption = computed<EChartsCoreOption>(() => {
  const person = emp.value
  if (!person) return {}
  const tone: Record<string, string> = { 系统发现: '#e45c64', 监察掌握: '#e99d39', 已报备: '#16a085' }
  const shown = shownRelations.value
  return {
    tooltip: chartTip,
    series: [{
      type: 'graph',
      layout: 'force',
      roam: true,
      label: { show: true, position: 'bottom', distance: 8, color: chartInk, fontSize: 12 },
      force: { repulsion: 280, edgeLength: 130 },
      data: [{ name: person.name, symbolSize: 46, itemStyle: { color: chartTeal } }].concat(shown.map((item) => ({
        name: item.target,
        symbolSize: 28,
        itemStyle: { color: tone[item.source] || '#16a085' },
      }))),
      links: shown.map((item) => ({ source: person.name, target: item.target })),
      lineStyle: { color: '#b7ceca', width: 1.5, curveness: 0.12 },
    }],
  }
})
const compareOption = computed<EChartsCoreOption>(() => ({
  color: [chartTeal, '#4B8FD9'],
  tooltip: { trigger: 'axis', ...chartTip },
  legend: { data: ['本人', compareLabel.value], top: 8, itemWidth: 10, itemHeight: 10, textStyle: { color: chartMute, fontSize: 12 } },
  grid: { left: 40, right: 16, top: 40, bottom: 28 },
  xAxis: { type: 'category', data: ['标注', '申请', '关系', '差旅'], axisTick: { show: false }, axisLine: { lineStyle: { color: chartLine } }, axisLabel: { color: chartMute, fontSize: 12 } },
  yAxis: { type: 'value', axisLabel: { color: chartMute, fontSize: 11 }, splitLine: { lineStyle: { color: '#eef3f2' } } },
  series: [
    {
      name: '本人',
      type: 'bar',
      barWidth: 12,
      data: emp.value ? [emp.value.marks, emp.value.expense.apply.length, relations.value.length, emp.value.trajectory.travel] : [],
      itemStyle: { borderRadius: [4, 4, 0, 0] },
    },
    {
      name: compareLabel.value,
      type: 'bar',
      barWidth: 12,
      data: compareBase.value ? [compareBase.value.marks, compareBase.value.applyCount, compareBase.value.relations, compareBase.value.travel] : [],
      itemStyle: { borderRadius: [4, 4, 0, 0] },
    },
  ],
}))

function cardToneClass(key: PortraitGroup) {
  if (!emp.value) return ''
  return employeePortrait.cardTone(emp.value, relations.value, key)
}
function cardFlag(key: PortraitGroup) {
  const tone = cardToneClass(key)
  return tone === 'danger' ? '异常' : tone === 'warn' ? '留意' : ''
}
function pointTone(tone: string) {
  if (tone === 'danger') return 'ui-status--danger'
  if (tone === 'warn') return 'ui-status--warning'
  return 'ui-status--success'
}
function toggleFollow() {
  if (!emp.value) return
  employeePortrait.toggleFollow(emp.value)
  relTick.value += 1
}
function saveRelation() {
  if (!emp.value) return
  employeePortrait.addRelation(emp.value.id, { ...relForm.value, source: '监察掌握' })
  relTick.value += 1
  relOpen.value = false
  dim.value = 'C'
  relSource.value = ''
  relForm.value = { target: '', type: '合作商', rel: '业务对接', source: '监察掌握', evidence: '' }
}
function openDay(date: string) {
  drawerMode.value = 'day'
  drawerDate.value = date
  drawerSubject.value = ''
  drawerOpen.value = true
}
function openDrill(subject: string) {
  drawerMode.value = 'drill'
  drawerSubject.value = subject
  drawerDate.value = ''
  drawerOpen.value = true
}
function openBill(subject: string, link: string) {
  if (link && link !== '—') linkKey.value = linkKey.value === link ? '' : link
  openDrill(subject)
}
function onRelationClick(params: ECElementEvent) {
  const name = String((params.data as { name?: string } | undefined)?.name || params.name || '')
  if (!emp.value || !name || name === emp.value.name) return
  linkKey.value = linkKey.value === name ? '' : name
}
function closeDrawer() { drawerOpen.value = false }
function jumpTrajectory(date?: string) {
  const query: Record<string, string> = {}
  if (emp.value) query.employeeNo = emp.value.id
  if (date) query.date = date
  router.push({ path: '/supervision/presence', query })
}
</script>
