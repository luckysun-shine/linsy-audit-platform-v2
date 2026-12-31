<template>
  <section class="ui-page presence-page presence-board-page">
    <header class="presence-head">
      <div>
        <p class="ui-eyebrow">PRESENCE TRAJECTORY</p>
        <h1>员工行为轨迹</h1>
        <p class="desc">汇聚多源人日轨迹数据，点击汇总图表下钻到台账并展开查看秒级时间轴，不出现案号、待办与确认率。</p>
        <div class="batch-pill">{{ batchLabel }}</div>
        <p class="presence-muted presence-load">{{ loadStatus }}</p>
      </div>
      <div class="presence-head-actions">
        <button type="button" @click="router.push('/supervision/presence/data-issues')">数据问题</button>
        <button type="button" @click="exportOpen = true">导出当前筛选</button>
      </div>
    </header>

    <section class="ui-card presence-filter-panel">
      <div class="presence-filter-head">
        <div class="presence-filter-title">
          <h2>筛选条件</h2>
          <span v-if="filterCount" class="presence-filter-count">已筛选 {{ filterCount }} 项</span>
        </div>
        <div class="presence-toggles">
          <label class="presence-switch">
            <input v-model="groupByPattern" type="checkbox" />
            <span>按形态分组</span>
          </label>
          <label class="presence-switch">
            <input v-model="compareOrgs" type="checkbox" />
            <span>部门并排</span>
          </label>
        </div>
      </div>

      <div class="date-quick-bar" aria-label="快捷日期">
        <span>快捷日期：</span>
        <button
          v-for="item in datePills"
          :key="item.label"
          type="button"
          class="date-pill"
          :class="{ active: dateFrom === item.from && dateTo === item.to }"
          :title="item.title"
          @click="applyDateRange(item.from, item.to)"
        >{{ item.label }}</button>
      </div>

      <div v-if="drillChips.length" class="drill-chips">
        <span v-for="item in drillChips" :key="item.key" class="chip">
          {{ item.text }}
          <button type="button" aria-label="清除" @click="clearChip(item.key)">×</button>
        </span>
      </div>

      <div class="presence-filter-grid">
        <div class="filter-field">
          <span class="field-label">日期区间</span>
          <div class="date-range">
            <input v-model="dateFrom" type="date" aria-label="开始日期" @change="onDateChange" />
            <span class="date-sep">至</span>
            <input v-model="dateTo" type="date" aria-label="结束日期" @change="onDateChange" />
          </div>
        </div>

        <div ref="orgBoxRef" class="filter-field">
          <span class="field-label">一级部门</span>
          <div class="multi-select">
            <button type="button" class="multi-trigger" :aria-expanded="orgMenuOpen" @click="orgMenuOpen = !orgMenuOpen">
              <span>{{ orgTriggerLabel }}</span>
              <i>▾</i>
            </button>
            <div v-if="orgMenuOpen" class="multi-menu" role="listbox" aria-multiselectable="true">
              <input v-model.trim="orgSearch" type="text" placeholder="搜索部门名称…" />
              <div class="multi-toolbar">
                <span>{{ selectedOrgs.length ? `已选 ${selectedOrgs.length} / ${orgOptions.length}` : '未勾选（默认全部）' }}</span>
                <div>
                  <button type="button" @click="selectAllOrgs">全选</button>
                  <button type="button" @click="invertOrgs">反选</button>
                  <button type="button" @click="clearOrgs">清空</button>
                </div>
              </div>
              <label v-for="name in visibleOrgOptions" :key="name" class="multi-item">
                <input type="checkbox" :checked="isOrgChecked(name)" @change="toggleOrg(name)" />
                {{ name }}
              </label>
              <p v-if="!visibleOrgOptions.length" class="presence-muted">没有匹配部门</p>
            </div>
          </div>
        </div>

        <label class="filter-field">
          <span class="field-label">轨迹形态</span>
          <select v-model="pattern" @change="onPatternSelect">
            <option value="">全部形态</option>
            <option v-for="code in PATTERN_ORDER" :key="code" :value="code">{{ PATTERN_LABEL[code] }}</option>
          </select>
        </label>

        <label class="filter-field">
          <span class="field-label">应出勤状态</span>
          <select v-model="expectType">
            <option value="">全部状态</option>
            <option value="on_duty">在岗</option>
            <option value="remote">远程</option>
            <option value="field">外勤</option>
            <option value="travel">差旅</option>
            <option value="leave">请假</option>
          </select>
        </label>

        <div class="filter-field">
          <span class="field-label">有无标注</span>
          <div class="segmented" role="radiogroup" aria-label="有无标注">
            <button type="button" :class="{ active: !hasMark }" @click="setHasMark('')">全部</button>
            <button type="button" :class="{ active: hasMark === 'yes' }" @click="setHasMark('yes')">有标注</button>
            <button type="button" :class="{ active: hasMark === 'no' }" @click="setHasMark('no')">无标注</button>
          </div>
        </div>

        <label class="filter-field">
          <span class="field-label">地点或城市</span>
          <input v-model.trim="place" placeholder="如：上海、东门" @keydown.enter="applyFilters" />
        </label>

        <label class="filter-field">
          <span class="field-label">工号（精确）</span>
          <input v-model.trim="employeeNo" placeholder="如：E10021" @keydown.enter="applyFilters" />
        </label>

        <div class="filter-actions">
          <button type="button" @click="resetFilters">重置</button>
          <button class="primary" type="button" @click="applyFilters">应用筛选</button>
        </div>
      </div>
    </section>

    <div v-if="error" class="ui-empty ui-card">{{ error }}</div>
    <div v-else-if="loading" class="ui-empty ui-card">正在读取轨迹日批…</div>

    <template v-else>
      <section class="presence-kpi-board" aria-label="看板核心指标">
        <button
          v-for="item in kpis"
          :key="item.key"
          class="presence-kpi-card"
          :class="{ 'is-on': item.active }"
          type="button"
          @click="applyKpi(item.key)"
        >
          <div class="kpi-top"><span>{{ item.label }}</span><em>{{ item.pct }}</em></div>
          <strong>{{ item.value.toLocaleString('zh-CN') }}</strong>
          <i class="kpi-bar"><b :style="{ width: `${item.bar}%`, background: item.color }"></b></i>
          <small :title="item.note">{{ item.note }}</small>
        </button>
      </section>

      <section v-if="compareCards.length" class="ui-card presence-section">
        <h3>部门并排</h3>
        <p class="presence-muted">仅在同时拥有这些部门权限时展示</p>
        <div class="compare-grid">
          <article v-for="item in compareCards" :key="item.org" class="compare-card">
            <h4>{{ item.org }}</h4>
            <p>人日 {{ item.total }} · 在园 {{ item.onSite }} · 差旅 {{ item.travel }} · 画不出 {{ item.unclear }}</p>
            <small>人数不同，不可直接比高低</small>
          </article>
        </div>
      </section>

      <section class="presence-verify-row">
        <article class="ui-card presence-section">
          <header class="presence-card-head">
            <div>
              <h3>轨迹形态结构</h3>
              <p>按形态汇总人日与占比 · 点击下钻台账</p>
            </div>
          </header>
          <div class="donut-split-presence">
            <div class="donut-wrap">
              <AppEChart :option="donutOption" :height="176" @chart-click="onDonutClick" />
              <div class="donut-center" aria-hidden="true">
                <b>{{ boardSum.person_day.toLocaleString('zh-CN') }}</b>
                <span>人日</span>
              </div>
            </div>
            <div class="pattern-legend">
              <button
                v-for="item in patternLegend"
                :key="item.code"
                type="button"
                class="pattern-row"
                :class="{ active: pattern === item.code || patternsMulti.includes(item.code), 'is-zero': !item.value }"
                @click="applyPattern(item.code)"
              >
                <span class="pattern-name"><i :style="{ background: item.color }"></i>{{ item.label }}</span>
                <b>{{ item.value.toLocaleString('zh-CN') }}</b>
                <em>{{ item.pct }}</em>
              </button>
            </div>
          </div>
        </article>

        <article class="ui-card presence-section">
          <header class="presence-card-head">
            <div>
              <h3>应出勤 × 实迹核验矩阵</h3>
              <p>行 = 应出勤状态（排班/申请），列 = 实际形态 · 点击单元格筛选对应人日</p>
            </div>
            <div class="matrix-legend">
              <span><i class="swatch swatch-match"></i>一致</span>
              <span><i class="swatch swatch-warn"></i>待核验</span>
              <span><i class="swatch swatch-conflict"></i>重点偏差</span>
            </div>
          </header>
          <div class="matrix-wrap">
            <table v-if="matrixRows.length" class="matrix-table">
              <thead>
                <tr>
                  <th>应出勤</th>
                  <th v-for="code in matrixCols" :key="code">{{ PATTERN_SHORT[code] }}</th>
                  <th>合计</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="expect in matrixRows" :key="expect">
                  <th scope="row">{{ EXPECT_LABEL[expect] }}</th>
                  <td v-for="code in matrixCols" :key="code">
                    <button
                      v-if="matrixCount(expect, code)"
                      type="button"
                      class="matrix-cell"
                      :class="[`tone-${matrixTone(expect, code)}`, { active: expectType === expect && pattern === code }]"
                      :style="{ background: matrixBg(expect, code) }"
                      :title="matrixTitle(expect, code)"
                      @click="drillMatrix(expect, code)"
                    >
                      <strong>{{ matrixCount(expect, code).toLocaleString('zh-CN') }}</strong>
                      <small>{{ fmtPct(matrixCount(expect, code), matrixRowTotal(expect)) }}</small>
                    </button>
                    <span v-else class="presence-muted">—</span>
                  </td>
                  <td class="matrix-total">{{ matrixRowTotal(expect).toLocaleString('zh-CN') }}</td>
                </tr>
              </tbody>
            </table>
            <p v-else class="ui-empty">当前范围内暂无核验数据</p>
          </div>
        </article>
      </section>

      <section class="presence-focus-row">
        <article class="ui-card presence-section">
          <header class="presence-card-head">
            <div>
              <h3>一级部门排行 Top 10</h3>
              <p>附带占比参考（人数不同不可单看绝对值）· 点击筛选该部门（再点恢复全部）</p>
            </div>
            <div class="mini-seg">
              <button type="button" :class="{ active: orgRankMetric === 'marked' }" @click="orgRankMetric = 'marked'">有标注</button>
              <button type="button" :class="{ active: orgRankMetric === 'unclear' }" @click="orgRankMetric = 'unclear'">画不出</button>
              <button type="button" :class="{ active: orgRankMetric === 'remote_online' }" @click="orgRankMetric = 'remote_online'">非内网</button>
              <button type="button" :class="{ active: orgRankMetric === 'total' }" @click="orgRankMetric = 'total'">总人日</button>
            </div>
          </header>
          <div v-if="orgRankList.length" class="chart-fill" :style="{ '--chart-min': `${Math.max(160, orgRankList.length * 26 + 36)}px` }">
            <AppEChart :option="orgRankOption" height="100%" @chart-click="onOrgRankClick" />
          </div>
          <p v-else class="ui-empty">当前指标下各部门均为 0</p>
        </article>

        <article class="ui-card presence-section">
          <header class="presence-card-head">
            <div>
              <h3>标注分布</h3>
              <p>按标注标题汇总人日 · 点击只看带该标注轨迹</p>
            </div>
          </header>
          <div class="mark-stack">
            <button
              v-for="item in markCounts"
              :key="item.title"
              type="button"
              :class="{ active: markTitle === item.title }"
              :title="item.title"
              @click="applyMark(item.title)"
            >
              <div><strong>{{ item.title }}</strong><em>{{ item.value.toLocaleString('zh-CN') }} · {{ fmtPct(item.value, boardSum.marked) }}</em></div>
              <i><b :style="{ width: `${item.pct}%` }"></b></i>
            </button>
            <p v-if="!markCounts.length" class="presence-muted">当前范围内无标注</p>
          </div>
          <header class="presence-card-head presence-card-sep">
            <div>
              <h3>差旅热点城市 Top 8</h3>
              <p>按差旅申请/路径城市统计人日 · 点击带入地点筛选</p>
            </div>
          </header>
          <div class="city-stack">
            <button
              v-for="item in cityCounts"
              :key="item.city"
              type="button"
              :class="{ active: place === item.city }"
              :title="item.city"
              @click="toggleCity(item.city)"
            >
              <span>{{ item.city }}</span>
              <i><b :style="{ width: `${item.pct}%` }"></b></i>
              <em>{{ item.value }}</em>
            </button>
            <p v-if="!cityCounts.length" class="presence-muted">当前范围内暂无差旅城市记录</p>
          </div>
        </article>
      </section>

      <section class="presence-chart-row">
        <article class="ui-card presence-section">
          <header class="presence-card-head">
            <div>
              <h3>有效日形态构成</h3>
              <p>仅展示已入库日期 · 点击柱子切到该日（再点恢复区间）</p>
            </div>
            <div class="mini-seg">
              <button type="button" :class="{ active: dailyMode === 'count' }" @click="dailyMode = 'count'">人日数</button>
              <button type="button" :class="{ active: dailyMode === 'pct' }" @click="dailyMode = 'pct'">占比 %</button>
            </div>
          </header>
          <div v-if="dailyDates.length" class="chart-fill">
            <AppEChart :option="dailyPatternOption" height="100%" @chart-click="onDailyClick" />
          </div>
          <p v-else class="ui-empty">所选区间内暂无已入库日期</p>
        </article>
        <article class="ui-card presence-section">
          <header class="presence-card-head">
            <div>
              <h3>多源信号覆盖率</h3>
              <p>按有效日统计各数据源覆盖比例 · 0% 通常表示该日底表未导入</p>
            </div>
          </header>
          <div v-if="dailyDates.length" class="chart-fill">
            <AppEChart :option="signalOption" height="100%" />
          </div>
          <p v-else class="ui-empty">所选区间内暂无已入库日期</p>
        </article>
      </section>

      <section id="presence-ledger" class="ui-card presence-ledger">
        <div class="ledger-head">
          <h2>轨迹台账</h2>
          <div class="ledger-meta">当前 {{ sortedRows.length }} 行人日 · 第 {{ page }} / {{ totalPages }} 页 · 排序：{{ groupByPattern ? '按形态分组' : '日期倒序、工号' }}</div>
        </div>
        <div class="presence-table-wrap ledger-scroll">
          <table class="presence-table ledger">
            <colgroup>
              <col class="col-w-date" /><col class="col-w-emp" /><col class="col-w-org" /><col class="col-w-expect" /><col class="col-w-traj" />
              <col class="col-w-place" /><col class="col-w-city" /><col class="col-w-pattern" /><col class="col-w-signal" /><col class="col-w-mark" />
            </colgroup>
            <thead>
              <tr>
                <th class="sticky-col">日期</th>
                <th class="sticky-col-2">工号 / 姓名</th>
                <th>部门</th>
                <th>应出勤状态</th>
                <th>轨迹</th>
                <th>首末地点</th>
                <th>城市路径</th>
                <th>形态</th>
                <th>信号</th>
                <th>标注</th>
              </tr>
            </thead>
            <tbody>
              <template v-for="row in pageRows" :key="row.id">
                <tr class="row-main" :class="{ open: openId === row.id }" :aria-expanded="openId === row.id" tabindex="0" @click="toggleRow(row)" @keydown.enter.prevent="toggleRow(row)" @keydown.space.prevent="toggleRow(row)">
                  <td class="sticky-col">{{ row.date }}</td>
                  <td class="sticky-col-2" :title="`${row.employeeNo} ${row.name}`">
                    <div>{{ row.employeeNo }}</div>
                    <button type="button" class="row-link" @click.stop="openPortrait(row)">{{ row.name }}</button>
                  </td>
                  <td :title="row.orgFull || row.org">{{ row.org }}</td>
                  <td class="cell-wrap" :title="row.expectText"><div class="clamp-2">{{ row.expectText }}</div></td>
                  <td class="traj" :title="row.trajectory"><div class="traj-clamp">{{ row.trajectory }}</div></td>
                  <td class="cell-wrap" :title="`${row.startPlace} → ${row.endPlace}`"><div class="clamp-2">{{ row.startPlace }} → {{ row.endPlace }}</div></td>
                  <td class="cell-wrap" :title="row.cityPath"><div class="clamp-2">{{ row.cityPath || '—' }}</div></td>
                  <td><span class="pattern-tag"><i :style="{ background: PATTERN_COLOR[row.pattern] }"></i>{{ PATTERN_LABEL[row.pattern] || row.pattern }}</span></td>
                  <td class="cell-wrap signal-text" :title="row.signal"><div class="clamp-2">{{ row.signal }}</div></td>
                  <td class="mark-text" :class="{ 'is-empty': !row.marks.length }">{{ row.marks.join('；') || '—' }}<div v-if="row.notes.length" class="note-count-pill">备注 {{ row.notes.length }}</div></td>
                </tr>
                <tr v-if="openId === row.id" class="expand-row">
                  <td colspan="10">
                    <div class="expand-inner">
                      <div class="day-strip">
                        <p>同人日期</p>
                        <button
                          v-for="day in daysFor(row.employeeNo)"
                          :key="day.id"
                          type="button"
                          class="day-chip"
                          :class="{ active: day.date === focusDate(row) }"
                          @click.stop="openPersonDay(row.employeeNo, day.date)"
                        >
                          {{ day.date.slice(5) }}
                          <small>{{ PATTERN_LABEL[day.pattern] }}{{ day.marks.length ? ' · 有标注' : '' }}</small>
                        </button>
                        <p v-if="!daysFor(row.employeeNo).length" class="presence-muted">当前区间暂无其他日期</p>
                      </div>
                      <div class="tracks">
                        <div class="focus-meta">{{ focusRow(row).name }} · {{ focusRow(row).employeeNo }} · {{ focusRow(row).date }} · {{ focusRow(row).orgFull || focusRow(row).org }} · {{ focusRow(row).expectText }}</div>
                        <dl class="day-facts">
                          <div><dt>应出勤</dt><dd>{{ focusRow(row).expectText }}</dd></div>
                          <div><dt>常驻场地</dt><dd>{{ focusRow(row).homeSite || '—' }}</dd></div>
                          <div><dt>预期场地 / 城市</dt><dd>{{ [focusRow(row).expectSite, focusRow(row).expectCity].filter(Boolean).join(' / ') || '—' }}</dd></div>
                          <div><dt>打卡</dt><dd>{{ punchFact(focusRow(row)) }}</dd></div>
                          <div><dt>人脸</dt><dd>{{ faceFact(focusRow(row)) }}</dd></div>
                          <div><dt>终端会话</dt><dd>{{ sessionFact(focusRow(row)) }}</dd></div>
                          <div><dt>终端登录 IP</dt><dd>{{ (focusRow(row).terminalIps || []).join('、') || '—' }}</dd></div>
                          <div><dt>MAC</dt><dd>{{ (focusRow(row).terminalMacs || []).join('、') || '—' }}</dd></div>
                          <div><dt>终端名</dt><dd>{{ (focusRow(row).terminalNames || []).join('、') || '—' }}</dd></div>
                          <div><dt>首末地点</dt><dd>{{ focusRow(row).startPlace }} → {{ focusRow(row).endPlace }}</dd></div>
                          <div><dt>城市路径</dt><dd>{{ focusRow(row).cityPath || '—' }}</dd></div>
                          <div><dt>票务关联</dt><dd>{{ ticketFact(focusRow(row)) }}</dd></div>
                        </dl>
                        <div v-if="(focusRow(row).terminalSessions || []).length" class="session-list">
                          <h4>当日终端登录</h4>
                          <p v-for="sess in focusRow(row).terminalSessions" :key="sess.sessionId">
                            {{ sess.startTime || '—' }} ~ {{ sess.endTime || '—' }}
                            · IP {{ sess.terminalIp || '未上报' }}
                            · MAC {{ sess.macAddr || '—' }}
                            · {{ sess.terminalName || '未命名终端' }}
                            · 账号 {{ sess.terminalUser || '—' }}
                            · {{ sess.intranetLabel || '未知' }}
                            · {{ sess.activeMinutes || 0 }} 分钟
                          </p>
                        </div>
                        <div v-if="(focusRow(row).markDetails || []).length" class="mark-detail-list">
                          <h4>标注明细</h4>
                          <p v-for="mark in focusRow(row).markDetails" :key="`${mark.ruleCode}-${mark.title}`">
                            <strong>{{ mark.severity || '' }} {{ mark.title }}</strong>
                            <span v-if="mark.ruleCode"> · {{ mark.ruleCode }}</span>
                            <span v-if="mark.detail"> · {{ mark.detail }}</span>
                          </p>
                        </div>
                        <div class="track-block">
                          <h4>轨迹明细（按时间顺序：打卡 / 人脸 / 终端 / 车辆 / 外出 / 差旅） · 点击段查看原始单据</h4>
                          <p v-if="timelineLoading === focusRow(row).id" class="presence-muted empty-inline">正在加载轨迹明细…</p>
                          <button
                            v-for="seg in focusRow(row).segments?.timeline || []"
                            :key="seg.sourceId + seg.time + seg.label"
                            class="seg"
                            :class="{ marked: seg.marked }"
                            type="button"
                            @click.stop="openSource(seg, focusRow(row))"
                          >
                            <time>{{ seg.time }}</time>
                            <div>
                              <strong>{{ seg.label }}</strong>
                              <div class="meta">
                                <span class="seg-badge">{{ seg.trackLabel || seg.source }}</span>
                                {{ seg.place }} · {{ seg.source }} · {{ seg.sourceId }}
                                <span v-if="seg.terminalIp"> · IP {{ seg.terminalIp }}</span>
                                <span v-if="seg.macAddr"> · MAC {{ seg.macAddr }}</span>
                                <span v-if="seg.terminalName"> · {{ seg.terminalName }}</span>
                                <span v-if="seg.terminalUser"> · 账号 {{ seg.terminalUser }}</span>
                                <span v-if="seg.hasPhoto" class="seg-badge seg-badge-photo">有照片</span>
                                <span v-if="seg.intranetLabel" class="seg-badge" :class="seg.intranetLabel === '内网' ? 'seg-badge-in' : 'seg-badge-out'">{{ seg.intranetLabel }}</span>
                                <span v-if="seg.mergedCount" class="seg-badge seg-badge-dedup" :title="seg.mergedIds?.length ? `已合并重复单据 ID：${seg.mergedIds.join(', ')}` : undefined">已合并 {{ seg.mergedCount }} 条重复{{ seg.mergedLastTime && seg.mergedLastTime !== (seg.sortTime || seg.time) ? `，至 ${seg.mergedLastTime}` : '' }}</span>
                              </div>
                            </div>
                            <span class="seg-action">原始单据 →</span>
                          </button>
                          <p v-if="timelineLoading !== focusRow(row).id && !(focusRow(row).segments?.timeline || []).length" class="presence-muted empty-inline">当日暂无轨迹明细</p>
                        </div>
                        <div class="notes">
                          <h4>备注{{ focusRow(row).notes.length ? `（${focusRow(row).notes.length}）` : '' }}</h4>
                          <p v-if="!focusRow(row).notes.length" class="presence-muted empty-inline">暂无备注</p>
                          <div v-for="note in focusRow(row).notes" :key="note.id" class="note-item">
                            <p>{{ note.content }}</p>
                            <div>
                              <span class="presence-muted">{{ note.author }} · {{ note.time }}</span>
                              <button type="button" class="note-del" @click.stop="removeNote(focusRow(row), note.id)">删除</button>
                            </div>
                          </div>
                          <form class="note-form" @submit.prevent="saveNote(focusRow(row))" @click.stop>
                            <input v-model.trim="noteAuthor" maxlength="32" placeholder="撰写人" />
                            <input v-model.trim="noteDraft" maxlength="500" placeholder="输入备注说明（写入轨迹仓，日批重跑不覆盖）" />
                            <button class="primary" type="submit">保存</button>
                          </form>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
              </template>
              <tr v-if="!pageRows.length"><td colspan="10" class="ui-empty">没有符合筛选的轨迹行</td></tr>
            </tbody>
          </table>
        </div>
        <div class="ledger-pager">
          <span>显示第 {{ pageStart }}–{{ pageEnd }} 条，共 {{ sortedRows.length }} 条</span>
          <div>
            <select v-model.number="pageSize" aria-label="每页条数" @change="page = 1">
              <option :value="20">20 条/页</option>
              <option :value="50">50 条/页</option>
              <option :value="100">100 条/页</option>
              <option :value="200">200 条/页</option>
            </select>
            <button type="button" :disabled="page <= 1" @click="page = 1">首页</button>
            <button type="button" :disabled="page <= 1" @click="page -= 1">上一页</button>
            <span class="pager-cur">第 {{ page }} / {{ totalPages }} 页</span>
            <button type="button" :disabled="page >= totalPages" @click="page += 1">下一页</button>
            <button type="button" :disabled="page >= totalPages" @click="page = totalPages">末页</button>
          </div>
        </div>
      </section>
    </template>

    <div v-if="drawer" class="drawer-mask" @click="drawer = null"></div>
    <aside v-if="drawer" class="source-drawer" role="dialog" aria-modal="true" aria-label="原始单据">
      <div class="drawer-head">
        <div>
          <p class="ui-eyebrow">{{ drawer.type }}</p>
          <h3>{{ drawer.title }}</h3>
          <p class="presence-muted">{{ drawer.subtitle }}</p>
        </div>
        <button type="button" class="drawer-close" @click="drawer = null">关闭</button>
      </div>
      <div class="drawer-body">
        <p v-if="drawerSeg" class="drawer-seg"><strong>{{ drawerSeg.label }}</strong><span>{{ drawerSeg.time }} · {{ drawerSeg.place }} · {{ drawerSeg.source }} · {{ drawerSeg.sourceId }}<template v-if="drawerSeg.terminalIp"> · IP {{ drawerSeg.terminalIp }}</template><template v-if="drawerSeg.macAddr"> · MAC {{ drawerSeg.macAddr }}</template></span></p>
        <div v-if="drawer.hasPhoto" class="drawer-photo">
          <p v-if="photoLoading" class="presence-muted">正在加载抓拍照片…</p>
          <button v-else-if="photoUrl" type="button" class="drawer-photo-btn" @click="photoPreviewOpen = true">
            <img :src="photoUrl" alt="人脸抓拍照片" />
            <span>点击查看原图</span>
          </button>
          <p v-else class="presence-muted">{{ photoError || '暂无抓拍照片' }}</p>
        </div>
        <dl class="drawer-fields">
          <div v-for="field in drawer.fields" :key="field[0]"><dt>{{ field[0] }}</dt><dd>{{ field[1] }}</dd></div>
        </dl>
      </div>
      <p class="drawer-foot">只读回源 · 有抓拍链接的照片可在此查看</p>
    </aside>

    <div v-if="photoPreviewOpen && photoUrl" class="photo-preview-mask" @click="photoPreviewOpen = false">
      <img :src="photoUrl" alt="人脸抓拍原图" @click.stop />
    </div>

    <div v-if="exportOpen" class="modal-mask" @click.self="exportOpen = false">
      <div class="modal">
        <h3>导出当前筛选</h3>
        <p>将按当前筛选条件导出 UTF-8（带 BOM）CSV 文件，可在 Excel 中直接打开。请填写用途后确认。</p>
        <textarea v-model.trim="exportPurpose" placeholder="例如：部门周例会复核差旅日仍在基地轨迹"></textarea>
        <div class="modal-actions">
          <button type="button" @click="exportOpen = false">取消</button>
          <button class="primary" type="button" @click="confirmExport">确认导出 CSV</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, markRaw, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { ECElementEvent, EChartsCoreOption } from 'echarts/core'
import AppEChart from '@/components/charts/AppEChart.vue'
import { employeePortrait } from '@/api/employeePortrait'
import { presenceApi, type PresenceBundle, type PresenceHealth, type PresenceOrgDay, type PresenceRow, type PresenceSegment, type PresenceSourceDoc } from '@/api/presence'
import { authStore } from '@/stores/auth'
import '../employee/employee.css'
import { notifyMessage } from '@/utils/feedback'

const PATTERN_ORDER = ['on_site', 'short_leave', 'travel', 'base_during_travel', 'punch_only', 'remote_online', 'leave_or_rest', 'unknown']
const PATTERN_LABEL: Record<string, string> = {
  on_site: '在园', short_leave: '短时离园', travel: '差旅', base_during_travel: '差旅日仍在基地',
  punch_only: '仅打卡', remote_online: '非内网在线', leave_or_rest: '请假或休息', unknown: '无法判断',
}
const PATTERN_SHORT: Record<string, string> = {
  on_site: '在园', short_leave: '短时离园', travel: '差旅', base_during_travel: '差旅在基地',
  punch_only: '仅打卡', remote_online: '非内网在线', leave_or_rest: '请假/休息', unknown: '无法判断',
}
const PATTERN_COLOR: Record<string, string> = {
  on_site: '#16a085', short_leave: '#e99d39', travel: '#4b8fd9', base_during_travel: '#e45c64',
  punch_only: '#9aa7ab', remote_online: '#735ead', leave_or_rest: '#688087', unknown: '#b7c2c5',
}
const EXPECT_ORDER = ['on_duty', 'travel', 'leave', 'remote', 'field']
const EXPECT_LABEL: Record<string, string> = { on_duty: '在岗', travel: '差旅', leave: '请假', remote: '远程', field: '外勤' }
const MATCH: Record<string, string[]> = { on_duty: ['on_site'], travel: ['travel'], leave: ['leave_or_rest'], remote: ['remote_online'], field: ['short_leave'] }
const CONFLICT: Record<string, string[]> = { travel: ['base_during_travel', 'on_site'], leave: ['on_site', 'punch_only', 'remote_online'], on_duty: ['remote_online', 'base_during_travel'] }

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const error = ref('')
const health = ref<PresenceHealth | null>(null)
const bundle = shallowRef<PresenceBundle | null>(null)
const timelineLoading = ref('')
const loadedFrom = ref('')
const loadedTo = ref('')
const dateFrom = ref('')
const dateTo = ref('')
const defaultFrom = ref('')
const defaultTo = ref('')
const selectedOrgs = ref<string[]>([])
const orgSearch = ref('')
const orgMenuOpen = ref(false)
const orgBoxRef = ref<HTMLElement | null>(null)
const pattern = ref('')
const patternsMulti = ref<string[]>([])
const expectType = ref('')
const hasMark = ref('')
const place = ref('')
const employeeNo = ref('')
const markTitle = ref('')
const kpiDrill = ref('')
const groupByPattern = ref(false)
const compareOrgs = ref(false)
const orgRankMetric = ref<'marked' | 'unclear' | 'remote_online' | 'total'>('marked')
const dailyMode = ref<'count' | 'pct'>('count')
const openId = ref('')
const focusDateByEmp = ref<Record<string, string>>({})
const page = ref(1)
const pageSize = ref(50)
const noteDraft = ref('')
const noteAuthor = ref(localStorage.getItem('presence_note_author') || authStore.state.user?.name || '')
const drawer = ref<PresenceSourceDoc | null>(null)
const drawerSeg = ref<PresenceSegment | null>(null)
const photoUrl = ref('')
const photoLoading = ref(false)
const photoError = ref('')
const photoPreviewOpen = ref(false)
const exportOpen = ref(false)
const exportPurpose = ref('')
const toast = ref('')
let toastTimer: number | undefined

const rows = computed(() => bundle.value?.ROWS || [])
const orgDays = computed(() => bundle.value?.ORG_DAYS || [])
const batchLabel = computed(() => bundle.value?.BATCH_LABEL || health.value?.message || '正在连接本地日批…')
const loadStatus = computed(() => {
  if (health.value?.status !== 'UP') return health.value?.message || '等待连接轨迹仓'
  const meta = bundle.value?.meta
  if (!meta) return '正在从 linsy_presence_audit 拉取人日轨迹…'
  return `已接入真实日批 · 人日 ${meta.rowCount || rows.value.length} · 一级部门 ${meta.orgCount || 0} · 轨迹段 ${meta.segmentCount || 0} · 标注 ${meta.markCount || 0}`
})

const warehouseDates = computed(() => {
  const from = health.value?.dateFrom
  const to = health.value?.dateTo
  if (from && to) {
    const dates: string[] = []
    const cursor = new Date(`${from}T00:00:00`)
    const end = new Date(`${to}T00:00:00`)
    while (cursor <= end) {
      dates.push(formatLocalDate(cursor))
      cursor.setDate(cursor.getDate() + 1)
    }
    return dates
  }
  return [...new Set(orgDays.value.map((item) => item.date))].sort()
})
const orgOptions = computed(() => {
  const map = bundle.value?.orgsByMonth || {}
  const months = resolveFreezeMonths(dateFrom.value, dateTo.value)
  if (months.length) {
    const seen = new Set<string>()
    const out: string[] = []
    for (let i = months.length - 1; i >= 0; i -= 1) {
      ;(map[months[i]] || []).forEach((name) => {
        if (!seen.has(name)) { seen.add(name); out.push(name) }
      })
    }
    if (out.length) return out
  }
  return bundle.value?.orgs?.length ? bundle.value.orgs : [...new Set(orgDays.value.map((item) => item.org))]
})
const visibleOrgOptions = computed(() => {
  const q = orgSearch.value.toLowerCase()
  return q ? orgOptions.value.filter((name) => name.toLowerCase().includes(q)) : orgOptions.value
})
const orgTriggerLabel = computed(() => {
  if (!orgOptions.value.length) return '暂无部门'
  if (!selectedOrgs.value.length || selectedOrgs.value.length === orgOptions.value.length) return `全部部门（${orgOptions.value.length}）`
  if (selectedOrgs.value.length === 1) return selectedOrgs.value[0]
  return `已选 ${selectedOrgs.value.length} 个部门`
})

const scopedOrgs = computed(() => {
  if (!selectedOrgs.value.length || selectedOrgs.value.length === orgOptions.value.length) {
    return [...new Set(orgDays.value.map((item) => item.org))]
  }
  return selectedOrgs.value
})

function inDateRange(date: string) { return date >= dateFrom.value && date <= dateTo.value }
function orgInScope(org: string) { return scopedOrgs.value.includes(org) }

const boardDays = computed(() => orgDays.value.filter((item) => inDateRange(item.date) && orgInScope(item.org)))
const baseRows = computed(() => rows.value.filter((row) => inDateRange(row.date) && orgInScope(row.org)))
const filteredRows = computed(() => baseRows.value.filter((row) => {
  if (patternsMulti.value.length) {
    if (!patternsMulti.value.includes(row.pattern)) return false
  } else if (pattern.value && row.pattern !== pattern.value) return false
  if (expectType.value && row.expectType !== expectType.value) return false
  if (hasMark.value === 'yes' && !row.marks.length) return false
  if (hasMark.value === 'no' && row.marks.length) return false
  if (markTitle.value && !row.marks.includes(markTitle.value)) return false
  if (employeeNo.value && row.employeeNo !== employeeNo.value) return false
  if (place.value) {
    const hay = `${row.startPlace}${row.endPlace}${row.cityPath}`
    if (!hay.includes(place.value)) return false
  }
  return true
}))

const sortedRows = computed(() => {
  const copy = [...filteredRows.value]
  copy.sort((a, b) => {
    if (groupByPattern.value) {
      const pa = PATTERN_ORDER.indexOf(a.pattern)
      const pb = PATTERN_ORDER.indexOf(b.pattern)
      if (pa !== pb) return pa - pb
    }
    if (a.date !== b.date) return a.date < b.date ? 1 : -1
    return a.employeeNo.localeCompare(b.employeeNo)
  })
  return copy
})
const totalPages = computed(() => Math.max(1, Math.ceil(sortedRows.value.length / pageSize.value)))
const pageRows = computed(() => sortedRows.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))
const pageStart = computed(() => sortedRows.value.length ? (page.value - 1) * pageSize.value + 1 : 0)
const pageEnd = computed(() => Math.min(page.value * pageSize.value, sortedRows.value.length))

const boardSum = computed(() => {
  const sum = { person_day: 0, on_site: 0, travel: 0, punch_only: 0, unknown: 0, short_leave: 0, base_during_travel: 0, remote_online: 0, leave_or_rest: 0, marked: 0, unclear: 0 }
  boardDays.value.forEach((day) => {
    sum.person_day += day.person_day
    PATTERN_ORDER.forEach((code) => { sum[code as keyof typeof sum] += (day[code as keyof PresenceOrgDay] as number) || 0 })
    sum.marked += day.marked
  })
  sum.unclear = sum.unknown + sum.punch_only
  return sum
})

const kpis = computed(() => {
  const total = boardSum.value.person_day
  const validDays = new Set(boardDays.value.map((item) => item.date)).size
  const orgCnt = new Set(boardDays.value.map((item) => item.org)).size
  const items = [
    { key: 'person', label: '总人日', value: total, color: '#00586d', note: `有效日 ${validDays} 天 · 部门 ${orgCnt} 个` },
    { key: 'on_site', label: '在园', value: boardSum.value.on_site, color: '#16a085', note: '点此筛选在园轨迹' },
    { key: 'marked', label: '有标注', value: boardSum.value.marked, color: '#e45c64', note: '仅打卡 / 差旅日在基地等' },
    { key: 'remote_online', label: '非内网在线', value: boardSum.value.remote_online, color: '#735ead', note: '终端 IP 非内网出口' },
    { key: 'unclear', label: '画不出', value: boardSum.value.unclear, color: '#e99d39', note: '仅打卡 + 无法判断' },
  ]
  return items.map((item) => ({
    ...item,
    pct: item.key === 'person' ? '100%' : fmtPct(item.value, total),
    bar: total ? (item.value / total) * 100 : 0,
    active: kpiDrill.value === item.key || (item.key === 'on_site' && pattern.value === 'on_site') || (item.key === 'marked' && hasMark.value === 'yes') || (item.key === 'remote_online' && pattern.value === 'remote_online'),
  }))
})

const patternLegend = computed(() => PATTERN_ORDER.map((code) => {
  const value = boardSum.value[code as keyof typeof boardSum.value] as number
  return { code, label: PATTERN_LABEL[code], value, pct: fmtPct(value, boardSum.value.person_day), color: PATTERN_COLOR[code] }
}).sort((a, b) => b.value - a.value))

const donutOption = computed<EChartsCoreOption>(() => ({
  tooltip: { trigger: 'item', formatter: '{b}：{c}（{d}%）' },
  series: [{
    type: 'pie',
    radius: ['66%', '94%'],
    center: ['50%', '50%'],
    label: { show: false },
    data: patternLegend.value.filter((item) => item.value > 0).map((item) => ({
      name: item.label,
      value: item.value,
      code: item.code,
      itemStyle: { color: item.color, opacity: (!pattern.value && !patternsMulti.value.length) || pattern.value === item.code || patternsMulti.value.includes(item.code) ? 1 : 0.28 },
    })),
  }],
}))

const matrixCols = computed(() => PATTERN_ORDER.filter((code) => baseRows.value.some((row) => row.pattern === code)))
const matrixRows = computed(() => EXPECT_ORDER.filter((expect) => baseRows.value.some((row) => row.expectType === expect)))

const orgRankList = computed(() => {
  const map = new Map<string, { org: string; total: number; marked: number; unclear: number; remote_online: number; on_site: number; punch_only: number; unknown: number; travel: number; other: number }>()
  boardDays.value.forEach((day) => {
    const item = map.get(day.org) || { org: day.org, total: 0, marked: 0, unclear: 0, remote_online: 0, on_site: 0, punch_only: 0, unknown: 0, travel: 0, other: 0 }
    item.total += day.person_day
    item.marked += day.marked
    item.unclear += day.unknown + day.punch_only
    item.remote_online += day.remote_online
    item.on_site += day.on_site
    item.punch_only += day.punch_only
    item.unknown += day.unknown
    item.travel += day.travel
    item.other += day.short_leave + day.base_during_travel + day.remote_online + day.leave_or_rest
    map.set(day.org, item)
  })
  const metric = orgRankMetric.value
  return [...map.values()]
    .filter((item) => (metric === 'total' ? item.total > 0 : item[metric] > 0))
    .sort((a, b) => b[metric] - a[metric] || b.total - a.total)
    .slice(0, 10)
    .reverse()
})

const orgRankOption = computed<EChartsCoreOption>(() => {
  const list = orgRankList.value
  const metric = orgRankMetric.value
  const metricMeta = {
    marked: { label: '有标注人日', color: '#e45c64' },
    unclear: { label: '画不出人日', color: '#e99d39' },
    remote_online: { label: '非内网在线', color: '#735ead' },
    total: { label: '总人日', color: '#00586d' },
  }[metric]
  const series = metric === 'total'
    ? [
        { name: '在园', color: '#16a085', key: 'on_site' },
        { name: '仅打卡', color: '#9aa7ab', key: 'punch_only' },
        { name: '无法判断', color: '#b7c2c5', key: 'unknown' },
        { name: '差旅', color: '#4b8fd9', key: 'travel' },
        { name: '其他', color: '#e99d39', key: 'other' },
      ].map((item) => ({ name: item.name, type: 'bar', stack: 't', barMaxWidth: 16, itemStyle: { color: item.color }, data: list.map((row) => row[item.key as keyof typeof row]) }))
    : [{
        name: metricMeta.label,
        type: 'bar',
        barMaxWidth: 16,
        itemStyle: { color: metricMeta.color, borderRadius: [0, 5, 5, 0] },
        label: { show: true, position: 'right', fontSize: 11, color: '#15363d', formatter: (params: { dataIndex: number }) => {
          const row = list[params.dataIndex]
          return `${Number(row[metric]).toLocaleString('zh-CN')} (${fmtPct(Number(row[metric]), row.total)})`
        } },
        data: list.map((row) => row[metric]),
      }]
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: metric === 'total' ? { bottom: 0 } : { show: false },
    grid: { left: 10, right: metric === 'total' ? 20 : 88, top: 8, bottom: metric === 'total' ? 28 : 8, containLabel: true },
    xAxis: { type: 'value' },
    yAxis: { type: 'category', data: list.map((item) => item.org), axisLabel: { formatter: (value: string) => value.length > 9 ? `${value.slice(0, 8)}…` : value } },
    series,
  }
})

const markCounts = computed(() => {
  const map = new Map<string, number>()
  baseRows.value.forEach((row) => row.marks.forEach((title) => map.set(title, (map.get(title) || 0) + 1)))
  const items = [...map.entries()].map(([title, value]) => ({ title, value })).sort((a, b) => b.value - a.value)
  const max = Math.max(...items.map((item) => item.value), 1)
  return items.map((item) => ({ ...item, pct: Math.round(item.value / max * 100) }))
})

const cityCounts = computed(() => {
  const map = new Map<string, number>()
  baseRows.value.forEach((row) => {
    let city = (row.travelCity || '').trim()
    if (!city && (row.pattern === 'travel' || row.pattern === 'base_during_travel' || row.expectType === 'travel')) {
      const parts = (row.cityPath || '').replace(/—/g, '').split(/→|->|-|,|、/).map((item) => item.trim()).filter(Boolean)
      city = parts[parts.length - 1] || ''
    }
    if (city && city !== '—') map.set(city, (map.get(city) || 0) + 1)
  })
  const items = [...map.entries()].map(([city, value]) => ({ city, value })).sort((a, b) => b.value - a.value).slice(0, 8)
  const max = Math.max(...items.map((item) => item.value), 1)
  return items.map((item) => ({ ...item, pct: Math.round(item.value / max * 100) }))
})

const compareCards = computed(() => {
  if (!compareOrgs.value || selectedOrgs.value.length < 2 || selectedOrgs.value.length === orgOptions.value.length) return []
  return selectedOrgs.value.map((org) => {
    const days = orgDays.value.filter((item) => item.org === org && inDateRange(item.date))
    return {
      org,
      total: days.reduce((sum, item) => sum + item.person_day, 0),
      onSite: days.reduce((sum, item) => sum + item.on_site, 0),
      travel: days.reduce((sum, item) => sum + item.travel, 0),
      unclear: days.reduce((sum, item) => sum + item.unknown + item.punch_only, 0),
    }
  })
})

const dailyDates = computed(() => [...new Set(boardDays.value.map((item) => item.date))].sort())
const dailySeries = computed(() => {
  const patternSeries: Record<string, number[]> = {}
  PATTERN_ORDER.forEach((code) => { patternSeries[code] = [] })
  const totals: number[] = []
  const signal = { punch: [] as number[], face: [] as number[], session: [] as number[], remoteSession: [] as number[], vehicle: [] as number[], ticket: [] as number[] }
  const needFallback = boardDays.value.some((item) => item.with_punch === undefined)
  dailyDates.value.forEach((date) => {
    const days = boardDays.value.filter((item) => item.date === date)
    let total = 0
    const acc: Record<string, number> = {}
    PATTERN_ORDER.forEach((code) => { acc[code] = 0 })
    let punch = 0, face = 0, session = 0, remoteSession = 0, vehicle = 0, ticket = 0
    days.forEach((day) => {
      total += day.person_day
      PATTERN_ORDER.forEach((code) => { acc[code] += (day[code as keyof PresenceOrgDay] as number) || 0 })
      face += day.with_face || 0
      session += day.with_session || 0
      remoteSession += day.with_remote_session || 0
      punch += day.with_punch || 0
      vehicle += day.with_vehicle || 0
      ticket += day.with_ticket || 0
    })
    if (needFallback) {
      const dayRows = baseRows.value.filter((row) => row.date === date)
      punch = dayRows.filter((row) => row.hasPunch).length
      vehicle = dayRows.filter((row) => row.hasVehicle).length
      remoteSession = dayRows.filter((row) => row.hasRemoteSession || row.pattern === 'remote_online').length
      face = dayRows.filter((row) => row.hasFace).length
      session = dayRows.filter((row) => row.hasSession).length
      ticket = dayRows.filter((row) => row.hasTicket).length
    }
    totals.push(total)
    PATTERN_ORDER.forEach((code) => patternSeries[code].push(acc[code]))
    signal.punch.push(punch); signal.face.push(face); signal.session.push(session)
    signal.remoteSession.push(remoteSession); signal.vehicle.push(vehicle); signal.ticket.push(ticket)
  })
  return { dates: dailyDates.value, totals, patternSeries, signal }
})

const dailyPatternOption = computed<EChartsCoreOption>(() => {
  const { dates, totals, patternSeries } = dailySeries.value
  const isPct = dailyMode.value === 'pct'
  const active = PATTERN_ORDER.filter((code) => patternSeries[code].some((value) => value > 0))
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { bottom: 0, type: 'scroll' },
    grid: { left: 10, right: 14, top: 14, bottom: 32, containLabel: true },
    xAxis: { type: 'category', data: dates.map((item) => item.slice(5)) },
    yAxis: { type: 'value', max: isPct ? 100 : undefined },
    series: active.map((code) => ({
      name: PATTERN_LABEL[code],
      type: 'bar',
      stack: 'day',
      barMaxWidth: 44,
      itemStyle: { color: PATTERN_COLOR[code] },
      data: patternSeries[code].map((value, index) => isPct ? (totals[index] ? Number(((value / totals[index]) * 100).toFixed(1)) : 0) : value),
    })),
  }
})

const signalOption = computed<EChartsCoreOption>(() => {
  const { dates, totals, signal } = dailySeries.value
  const defs = [
    { name: '打卡', key: 'punch', color: '#00586d' },
    { name: '人脸', key: 'face', color: '#16a085' },
    { name: '终端会话', key: 'session', color: '#4b8fd9' },
    { name: '车辆', key: 'vehicle', color: '#e99d39' },
    { name: '城际票', key: 'ticket', color: '#735ead' },
  ] as const
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { bottom: 0 },
    grid: { left: 10, right: 14, top: 14, bottom: 32, containLabel: true },
    xAxis: { type: 'category', data: dates.map((item) => item.slice(5)) },
    yAxis: { type: 'value', max: 100 },
    series: defs.map((item) => ({
      name: item.name,
      type: 'bar',
      barMaxWidth: 20,
      itemStyle: { color: item.color, borderRadius: [3, 3, 0, 0] },
      data: signal[item.key].map((value, index) => totals[index] ? Number(((value / totals[index]) * 100).toFixed(1)) : 0),
    })),
  }
})

const datePills = computed(() => {
  const dates = warehouseDates.value
  if (!dates.length) return []
  const minD = dates[0]
  const maxD = dates[dates.length - 1]
  const monthEnd = clampRange(lastMonthEnd7().from, lastMonthEnd7().to)
  const pills: Array<{ label: string; from: string; to: string; title?: string }> = [
    { label: '上月末近7天', from: monthEnd.from, to: monthEnd.to },
    { label: `全部已入库（${dates.length}天）`, from: minD, to: maxD },
  ]
  if (dates.length <= 8) {
    dates.slice().reverse().forEach((date) => pills.push({ label: date.slice(5), from: date, to: date, title: date }))
  } else {
    const shift = (n: number) => {
      const dt = new Date(`${maxD}T00:00:00`)
      dt.setDate(dt.getDate() - (n - 1))
      const next = formatLocalDate(dt)
      return next < minD ? minD : next
    }
    pills.push({ label: '最新一天', from: maxD, to: maxD })
    pills.push({ label: '近 7 天', from: shift(7), to: maxD })
    pills.push({ label: '近 30 天', from: shift(30), to: maxD })
  }
  return pills
})

const filterCount = computed(() => {
  let n = 0
  if (dateFrom.value !== defaultFrom.value || dateTo.value !== defaultTo.value) n += 1
  if (selectedOrgs.value.length > 0 && selectedOrgs.value.length < orgOptions.value.length) n += 1
  if (pattern.value || patternsMulti.value.length) n += 1
  if (expectType.value) n += 1
  if (hasMark.value) n += 1
  if (place.value) n += 1
  if (employeeNo.value) n += 1
  if (markTitle.value) n += 1
  return n
})

const drillChips = computed(() => {
  const chips: Array<{ key: string; text: string }> = []
  if (kpiDrill.value === 'person') chips.push({ key: 'kpi', text: '下钻：全部人日' })
  if (kpiDrill.value === 'on_site') chips.push({ key: 'kpi', text: '下钻：在园' })
  if (kpiDrill.value === 'marked') chips.push({ key: 'kpi', text: '下钻：有标注' })
  if (kpiDrill.value === 'remote_online') chips.push({ key: 'kpi', text: '下钻：非内网在线' })
  if (kpiDrill.value === 'travel') chips.push({ key: 'kpi', text: '下钻：差旅' })
  if (kpiDrill.value === 'unclear') chips.push({ key: 'kpi', text: '下钻：画不出' })
  if (pattern.value) chips.push({ key: 'pattern', text: `形态：${PATTERN_LABEL[pattern.value]}` })
  if (markTitle.value) chips.push({ key: 'mark', text: `标注：${markTitle.value}` })
  if (employeeNo.value) chips.push({ key: 'emp', text: `人员：${employeeNo.value}` })
  if (selectedOrgs.value.length === 1) chips.push({ key: 'org', text: `部门：${selectedOrgs.value[0]}` })
  return chips
})

watch(sortedRows, () => { if (page.value > totalPages.value) page.value = totalPages.value })
watch(orgOptions, (next, prev) => {
  if (!prev?.length || !selectedOrgs.value.length || selectedOrgs.value.length === prev.length) selectedOrgs.value = [...next]
  else selectedOrgs.value = selectedOrgs.value.filter((name) => next.includes(name))
})

onMounted(async () => {
  document.addEventListener('click', onDocClick)
  document.addEventListener('keydown', onKey)
  employeeNo.value = String(route.query.employeeNo || '')
  await loadHealth()
  applyDefaultRange()
  if (route.query.date) {
    dateFrom.value = String(route.query.date)
    dateTo.value = String(route.query.date)
  }
  await loadBundle(dateFrom.value, dateTo.value)
})

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocClick)
  document.removeEventListener('keydown', onKey)
  revokePhotoUrl()
})

function revokePhotoUrl() {
  if (photoUrl.value) URL.revokeObjectURL(photoUrl.value)
  photoUrl.value = ''
}

async function loadDrawerPhoto(doc: PresenceSourceDoc | null) {
  revokePhotoUrl()
  photoError.value = ''
  photoPreviewOpen.value = false
  if (!doc?.hasPhoto || !doc.photoId) {
    photoLoading.value = false
    return
  }
  photoLoading.value = true
  try {
    const blob = await presenceApi.facePhoto(doc.photoId)
    if (!(blob instanceof Blob) || (blob.type && blob.type.includes('application/json'))) {
      photoError.value = '照片暂时无法加载'
      return
    }
    photoUrl.value = URL.createObjectURL(blob)
  } catch {
    photoError.value = '照片暂时无法加载'
  } finally {
    photoLoading.value = false
  }
}

watch(drawer, (doc) => { void loadDrawerPhoto(doc) })

function onDocClick(event: MouseEvent) {
  if (orgBoxRef.value && !orgBoxRef.value.contains(event.target as Node)) orgMenuOpen.value = false
}
function onKey(event: KeyboardEvent) {
  if (event.key === 'Escape') { orgMenuOpen.value = false; drawer.value = null; exportOpen.value = false }
}

async function loadHealth() {
  try {
    const res = await presenceApi.health()
    health.value = res.data
  } catch {
    health.value = { status: 'DOWN', message: '轨迹仓暂不可用，请确认本机已同步 linsy_presence_audit。' }
  }
}

function formatLocalDate(value: Date) {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
}
function lastMonthEnd7() {
  const now = new Date()
  const end = new Date(now.getFullYear(), now.getMonth(), 0)
  const start = new Date(end.getFullYear(), end.getMonth(), end.getDate() - 6)
  return { from: formatLocalDate(start), to: formatLocalDate(end) }
}
function clampRange(from: string, to: string) {
  const min = health.value?.dateFrom || from
  const max = health.value?.dateTo || to
  return { from: from < min ? min : from > max ? max : from, to: to > max ? max : to < min ? min : to }
}
function lastWarehouse7() {
  const end = health.value?.dateTo
  if (!end) return lastMonthEnd7()
  const endDate = new Date(`${end}T00:00:00`)
  const startDate = new Date(endDate)
  startDate.setDate(endDate.getDate() - 6)
  return clampRange(formatLocalDate(startDate), end)
}
function applyDefaultRange() {
  const monthEnd = clampRange(lastMonthEnd7().from, lastMonthEnd7().to)
  const warehouseEnd = health.value?.dateTo || monthEnd.to
  const useMonthEnd = monthEnd.from <= warehouseEnd && monthEnd.to >= (health.value?.dateFrom || monthEnd.from) && monthEnd.to <= warehouseEnd
  const range = useMonthEnd && monthEnd.to === warehouseEnd ? monthEnd : lastWarehouse7()
  defaultFrom.value = range.from
  defaultTo.value = range.to
  dateFrom.value = range.from
  dateTo.value = range.to
}

function addDays(value: string, days: number) {
  const cursor = new Date(`${value}T00:00:00`)
  cursor.setDate(cursor.getDate() + days)
  return formatLocalDate(cursor)
}
function rangeDays(from: string, to: string) {
  return Math.round((new Date(`${to}T00:00:00`).getTime() - new Date(`${from}T00:00:00`).getTime()) / 86400000) + 1
}
function mergeBundles(parts: PresenceBundle[]): PresenceBundle {
  const first = parts[0]
  const rows = parts.flatMap((item) => item.ROWS)
  const orgDaysMerged = parts.flatMap((item) => item.ORG_DAYS)
  const sourceDocs = Object.assign({}, ...parts.map((item) => item.SOURCE_DOCS || {}))
  return {
    ...first,
    dateFrom: parts.reduce((min, item) => item.dateFrom < min ? item.dateFrom : min, first.dateFrom),
    dateTo: parts.reduce((max, item) => item.dateTo > max ? item.dateTo : max, first.dateTo),
    orgs: first.orgs,
    orgsByMonth: first.orgsByMonth,
    latestFreezeYm: first.latestFreezeYm,
    ORG_DAYS: orgDaysMerged,
    ROWS: rows,
    SOURCE_DOCS: sourceDocs,
    meta: {
      rowCount: rows.length,
      orgCount: new Set(orgDaysMerged.map((item) => item.org)).size,
      segmentCount: parts.reduce((sum, item) => sum + (item.meta?.segmentCount || 0), 0),
      markCount: rows.reduce((sum, row) => sum + row.marks.length, 0),
    },
  }
}
async function fetchBundleRange(from: string, to: string) {
  if (rangeDays(from, to) <= 31) {
    const res = await presenceApi.bundle({ from, to, includeSegments: 0 })
    return res.data
  }
  const parts: PresenceBundle[] = []
  let cursor = from
  while (cursor <= to) {
    const chunkEnd = addDays(cursor, 30) < to ? addDays(cursor, 30) : to
    const res = await presenceApi.bundle({ from: cursor, to: chunkEnd, includeSegments: 0 })
    parts.push(res.data)
    cursor = addDays(chunkEnd, 1)
  }
  return mergeBundles(parts)
}
async function loadBundle(from?: string, to?: string) {
  const nextFrom = from || dateFrom.value
  const nextTo = to || dateTo.value
  loading.value = true
  error.value = ''
  try {
    bundle.value = markRaw(await fetchBundleRange(nextFrom, nextTo))
    loadedFrom.value = nextFrom
    loadedTo.value = nextTo
    selectedOrgs.value = [...orgOptions.value]
    page.value = 1
    notify('已加载真实数据')
  } catch (err) {
    bundle.value = null
    error.value = err instanceof Error ? err.message : '轨迹日批读取失败'
  } finally {
    loading.value = false
  }
}

async function ensureRangeLoaded() {
  if (loadedFrom.value && loadedTo.value && dateFrom.value >= loadedFrom.value && dateTo.value <= loadedTo.value) return
  await loadBundle(dateFrom.value, dateTo.value)
}

async function applyDateRange(from: string, to: string) {
  const range = clampRange(from, to)
  dateFrom.value = range.from
  dateTo.value = range.to
  await ensureRangeLoaded()
  page.value = 1
}
async function onDateChange() {
  if (dateFrom.value && dateTo.value && dateFrom.value > dateTo.value) {
    const swap = dateFrom.value
    dateFrom.value = dateTo.value
    dateTo.value = swap
  }
  await ensureRangeLoaded()
}

function isOrgChecked(name: string) {
  return !selectedOrgs.value.length || selectedOrgs.value.includes(name)
}
function toggleOrg(name: string) {
  const current = selectedOrgs.value.length ? [...selectedOrgs.value] : [...orgOptions.value]
  selectedOrgs.value = current.includes(name) ? current.filter((item) => item !== name) : [...current, name]
}
function selectAllOrgs() { selectedOrgs.value = [...orgOptions.value] }
function invertOrgs() { selectedOrgs.value = orgOptions.value.filter((name) => !selectedOrgs.value.includes(name)) }
function clearOrgs() { selectedOrgs.value = [] }

function fmtPct(n: number, total: number) {
  if (!total) return '0%'
  const value = (n / total) * 100
  if (value > 0 && value < 0.1) return '<0.1%'
  return value >= 10 || Number.isInteger(value) ? `${value.toFixed(value % 1 === 0 ? 0 : 1)}%` : `${value.toFixed(1)}%`
}
function matrixTone(expect: string, code: string) {
  if ((MATCH[expect] || []).includes(code)) return 'match'
  if ((CONFLICT[expect] || []).includes(code)) return 'conflict'
  return 'warn'
}
function matrixCount(expect: string, code: string) { return baseRows.value.filter((row) => row.expectType === expect && row.pattern === code).length }
function matrixRowTotal(expect: string) { return baseRows.value.filter((row) => row.expectType === expect).length }
function matrixBg(expect: string, code: string) {
  const tone = matrixTone(expect, code)
  const ratio = matrixRowTotal(expect) ? matrixCount(expect, code) / matrixRowTotal(expect) : 0
  const alpha = (0.14 + Math.sqrt(ratio) * 0.42).toFixed(2)
  const rgb = tone === 'match' ? '22, 160, 133' : tone === 'conflict' ? '228, 92, 100' : '233, 157, 57'
  return `rgba(${rgb}, ${alpha})`
}
function matrixTitle(expect: string, code: string) {
  const tone = matrixTone(expect, code)
  const toneTxt = tone === 'match' ? '一致' : tone === 'conflict' ? '重点偏差' : '待核验'
  return `申报「${EXPECT_LABEL[expect]}」→ 实迹「${PATTERN_LABEL[code]}」：${matrixCount(expect, code)} 人日（占该申报 ${fmtPct(matrixCount(expect, code), matrixRowTotal(expect))} · ${toneTxt}）`
}

function scrollToLedger() {
  nextTick(() => document.getElementById('presence-ledger')?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
}
function applyKpi(kind: string) {
  markTitle.value = ''
  kpiDrill.value = kind
  hasMark.value = ''
  if (kind === 'person') { pattern.value = ''; patternsMulti.value = []; expectType.value = '' }
  else if (kind === 'on_site') { pattern.value = 'on_site'; patternsMulti.value = [] }
  else if (kind === 'marked') { pattern.value = ''; patternsMulti.value = []; hasMark.value = 'yes' }
  else if (kind === 'remote_online') { pattern.value = 'remote_online'; patternsMulti.value = [] }
  else if (kind === 'travel') { pattern.value = 'travel'; patternsMulti.value = [] }
  else if (kind === 'unclear') { pattern.value = ''; patternsMulti.value = ['unknown', 'punch_only'] }
  scrollToLedger()
}
function applyPattern(code: string) {
  kpiDrill.value = ''
  markTitle.value = ''
  patternsMulti.value = []
  pattern.value = pattern.value === code ? '' : code
  scrollToLedger()
}
function onPatternSelect() { kpiDrill.value = ''; patternsMulti.value = [] }
function applyMark(title: string) {
  kpiDrill.value = ''
  pattern.value = ''
  patternsMulti.value = []
  markTitle.value = title
  hasMark.value = 'yes'
  scrollToLedger()
}
function setHasMark(value: string) {
  hasMark.value = value
  if (value !== 'yes') markTitle.value = ''
}
function drillMatrix(expect: string, code: string) {
  kpiDrill.value = ''
  markTitle.value = ''
  patternsMulti.value = []
  expectType.value = expect
  pattern.value = code
  scrollToLedger()
}
function toggleCity(city: string) {
  place.value = place.value === city ? '' : city
  scrollToLedger()
}
function selectOrg(org: string) {
  if (selectedOrgs.value.length === 1 && selectedOrgs.value[0] === org) selectedOrgs.value = [...orgOptions.value]
  else { selectedOrgs.value = [org]; scrollToLedger() }
}
function onDonutClick(params: ECElementEvent) {
  const code = (params.data as { code?: string } | undefined)?.code
  if (code) applyPattern(code)
}
function onOrgRankClick(params: ECElementEvent) {
  const org = orgRankList.value[params.dataIndex || 0]?.org
  if (org) selectOrg(org)
}
function onDailyClick(params: ECElementEvent) {
  const date = dailyDates.value[params.dataIndex || 0]
  if (!date) return
  if (dateFrom.value === date && dateTo.value === date) applyDateRange(defaultFrom.value, defaultTo.value)
  else applyDateRange(date, date)
}
function clearChip(key: string) {
  if (key === 'kpi') { kpiDrill.value = ''; pattern.value = ''; patternsMulti.value = []; hasMark.value = '' }
  if (key === 'pattern') { pattern.value = ''; patternsMulti.value = [] }
  if (key === 'mark') markTitle.value = ''
  if (key === 'emp') employeeNo.value = ''
  if (key === 'org') selectedOrgs.value = [...orgOptions.value]
}
function applyFilters() { kpiDrill.value = ''; scrollToLedger() }
function resetFilters() {
  applyDefaultRange()
  selectedOrgs.value = [...orgOptions.value]
  pattern.value = ''
  patternsMulti.value = []
  expectType.value = ''
  hasMark.value = ''
  place.value = ''
  employeeNo.value = ''
  markTitle.value = ''
  kpiDrill.value = ''
  groupByPattern.value = false
  compareOrgs.value = false
  openId.value = ''
  page.value = 1
}

function punchFact(row: PresenceRow) {
  const bits = []
  if (row.punchIn) bits.push(`上班 ${row.punchIn}`)
  if (row.punchOut) bits.push(`下班 ${row.punchOut}`)
  bits.push(`${row.punchCount || 0} 次`)
  return bits.join(' · ')
}
function faceFact(row: PresenceRow) {
  const bits = [`${row.facePassCount || 0} 次`]
  if (row.faceFirstIn) bits.push(`首次进入 ${row.faceFirstIn}`)
  if (row.faceLastOut) bits.push(`末次离开 ${row.faceLastOut}`)
  return bits.join(' · ')
}
function sessionFact(row: PresenceRow) {
  if (!row.hasSession && !(row.terminalSessions || []).length) return '无终端会话'
  return `${(row.terminalSessions || []).length || (row.hasSession ? 1 : 0)} 段 · 有效 ${row.activeMinutes || 0} 分钟${row.hasRemoteSession ? ' · 含非内网' : ''}`
}
function ticketFact(row: PresenceRow) {
  const status = row.ticketLinkStatus || (row.hasTicket ? 'linked' : 'none')
  if (status === 'none' || !status) return '无票'
  return status === 'linked' ? '已关联差旅票' : status
}
function daysFor(no: string) { return baseRows.value.filter((item) => item.employeeNo === no).sort((a, b) => a.date.localeCompare(b.date)) }
function focusDate(row: PresenceRow) { return focusDateByEmp.value[row.employeeNo] || row.date }
function focusRow(row: PresenceRow) {
  return rows.value.find((item) => item.employeeNo === row.employeeNo && item.date === focusDate(row) && orgInScope(item.org)) || row
}
async function scrollToOpenRow() {
  await nextTick()
  document.querySelector('#presence-ledger tr.row-main.open')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}
function touchBundle() {
  if (bundle.value) bundle.value = markRaw({ ...bundle.value, ROWS: bundle.value.ROWS })
}
async function ensureTimeline(row: PresenceRow) {
  if (row.segmentsLoaded || (row.segments?.timeline || []).length) {
    row.segmentsLoaded = true
    return
  }
  timelineLoading.value = row.id
  try {
    const res = await presenceApi.dayTimeline(row.employeeNo, row.date)
    let timeline = res.data.timeline || []
    if (!timeline.length) {
      const fallback = await presenceApi.bundle({ from: row.date, to: row.date, includeSegments: 1 })
      const hit = (fallback.data.ROWS || []).find((item) => item.employeeNo === row.employeeNo && item.date === row.date)
      timeline = hit?.segments?.timeline || []
    }
    row.segments = { timeline, declared: [], observed: [], support: [] }
    row.segmentsLoaded = true
    touchBundle()
  } catch {
    row.segments = { timeline: [], declared: [], observed: [], support: [] }
    notify('轨迹明细加载失败')
  } finally {
    if (timelineLoading.value === row.id) timelineLoading.value = ''
  }
}
function toggleRow(row: PresenceRow) {
  openId.value = openId.value === row.id ? '' : row.id
  focusDateByEmp.value = { ...focusDateByEmp.value, [row.employeeNo]: row.date }
  if (openId.value) {
    void ensureTimeline(focusRow(row))
    void scrollToOpenRow()
  }
}
function openPersonDay(no: string, date: string) {
  const target = rows.value.find((item) => item.employeeNo === no && item.date === date)
  if (!target) return
  focusDateByEmp.value = { ...focusDateByEmp.value, [no]: date }
  const visibleIndex = sortedRows.value.findIndex((item) => item.id === target.id)
  if (visibleIndex >= 0) {
    openId.value = target.id
    page.value = Math.floor(visibleIndex / pageSize.value) + 1
  } else {
    const current = pageRows.value.find((item) => item.employeeNo === no)
    if (current) openId.value = current.id
    notify(`已切换到 ${date.slice(5)} 的同人轨迹`)
  }
  void ensureTimeline(target)
  void scrollToOpenRow()
}
function openPortrait(row: PresenceRow) {
  const demo = employeePortrait.employees().find((item) => item.id === row.employeeNo || item.name === row.name)
  router.push(demo ? `/supervision/employees/${demo.id}` : `/supervision/employees?keyword=${encodeURIComponent(row.name)}`)
}

async function openSource(seg: PresenceSegment, row?: PresenceRow) {
  drawerSeg.value = seg
  const cached = bundle.value?.SOURCE_DOCS?.[seg.sourceId]
  if (cached) { drawer.value = cached; return }
  try {
    const res = await presenceApi.sourceDoc(seg.source, String(seg.sourceId), {
      employeeNo: row?.employeeNo,
      date: row?.date,
    })
    drawer.value = res.data
  } catch {
    drawer.value = { type: seg.source, title: `${seg.source} 原始单据`, subtitle: '当前片段暂未能回源，仅展示台账字段', fields: [['时间', seg.time], ['文案', seg.label], ['地点', seg.place], ['来源', seg.source], ['记录号', String(seg.sourceId)]] }
  }
}
async function saveNote(row: PresenceRow) {
  if (!noteAuthor.value) { notify('请先填写撰写人姓名'); return }
  if (!noteDraft.value) return
  localStorage.setItem('presence_note_author', noteAuthor.value)
  const res = await presenceApi.addNote({ employeeNo: row.employeeNo, bizDate: row.date, content: noteDraft.value, author: noteAuthor.value })
  row.notes.push(res.data)
  noteDraft.value = ''
  touchBundle()
  notify('备注已保存到数据库')
}
async function removeNote(row: PresenceRow, noteId: string) {
  if (!window.confirm('确认删除这条备注吗？')) return
  await presenceApi.deleteNote(noteId)
  row.notes = row.notes.filter((item) => item.id !== noteId)
  touchBundle()
}

function confirmExport() {
  if (!exportPurpose.value) { notify('请填写导出用途'); return }
  const header = ['日期', '工号', '姓名', '一级部门', '完整部门', '应出勤状态', '轨迹', '首地点', '末地点', '城市路径', '形态', '信号', '终端登录IP', 'MAC', '终端名', '标注', '标注明细', '备注数']
  const csvEsc = (value: unknown) => `"${String(value ?? '').replaceAll('"', '""')}"`
  const lines = [header.map(csvEsc).join(','), ...sortedRows.value.map((row) => [row.date, row.employeeNo, row.name, row.org, row.orgFull || row.org, row.expectText, row.trajectory, row.startPlace, row.endPlace, row.cityPath, PATTERN_LABEL[row.pattern] || row.pattern, row.signal, (row.terminalIps || []).join(' / '), (row.terminalMacs || []).join(' / '), (row.terminalNames || []).join(' / '), row.marks.join('；'), (row.markDetails || []).map((item) => [item.severity, item.ruleCode, item.title, item.detail].filter(Boolean).join(' ')).join('；'), row.notes.length].map(csvEsc).join(','))]
  const blob = new Blob([`\ufeff${lines.join('\r\n')}`], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `员工行为轨迹_${dateFrom.value}_${dateTo.value}_${sortedRows.value.length}条.csv`
  a.click()
  URL.revokeObjectURL(url)
  notify(`已导出 ${sortedRows.value.length} 条 CSV · 用途：${exportPurpose.value}`)
  exportOpen.value = false
  exportPurpose.value = ''
}

function notify(message: string) { notifyMessage(message) }

function resolveFreezeMonths(from: string, to: string) {
  const map = bundle.value?.orgsByMonth || {}
  const keys = Object.keys(map).sort()
  if (!keys.length) return []
  const earliest = keys[0]
  const latest = bundle.value?.latestFreezeYm || keys[keys.length - 1]
  const toYm = (value: string) => (value && /^\d{4}-\d{2}/.test(value) ? `${value.slice(0, 4)}${value.slice(5, 7)}` : latest)
  const a = toYm(from || to)
  const b = toYm(to || from)
  const startYm = a <= b ? a : b
  const endYm = a <= b ? b : a
  const matched = new Set<string>()
  let year = Number(startYm.slice(0, 4))
  let month = Number(startYm.slice(4, 6))
  const endY = Number(endYm.slice(0, 4))
  const endM = Number(endYm.slice(4, 6))
  while (year < endY || (year === endY && month <= endM)) {
    const ym = `${year}${String(month).padStart(2, '0')}`
    if (map[ym]) matched.add(ym)
    else if (ym > latest) matched.add(latest)
    else if (ym < earliest) matched.add(earliest)
    else {
      let pick = earliest
      keys.forEach((key) => { if (key <= ym) pick = key })
      matched.add(pick)
    }
    month += 1
    if (month > 12) { month = 1; year += 1 }
  }
  return [...matched].sort()
}
</script>
