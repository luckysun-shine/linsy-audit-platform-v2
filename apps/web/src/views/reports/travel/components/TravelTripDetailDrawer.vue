<template>
  <el-drawer
    :model-value="modelValue"
    size="640px"
    title="行程详情"
    destroy-on-close
    @close="emit('update:modelValue', false)"
  >
    <div v-loading="loading" class="trip-drawer">
      <template v-if="detail?.trip">
        <section class="block">
          <h4>基本信息</h4>
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="申请单号">{{ detail.trip.applyNo }}</el-descriptions-item>
            <el-descriptions-item label="申请人">
              {{ detail.trip.applicantName }}（{{ detail.trip.applicantEmp }}）
            </el-descriptions-item>
            <el-descriptions-item label="部门">{{ detail.trip.deptName || '-' }}</el-descriptions-item>
            <el-descriptions-item label="状态">{{ detail.trip.applyStatus || '-' }}</el-descriptions-item>
            <el-descriptions-item label="开始">{{ detail.trip.startTime || '-' }}</el-descriptions-item>
            <el-descriptions-item label="结束">{{ detail.trip.endTime || '-' }}</el-descriptions-item>
            <el-descriptions-item label="目的地" :span="2">{{ detail.trip.destList || '-' }}</el-descriptions-item>
            <el-descriptions-item label="机票/火车/酒店">
              {{ detail.trip.linkedAirCnt || 0 }} / {{ detail.trip.linkedTrainCnt || 0 }} / {{ detail.trip.linkedHotelCnt || 0 }}
            </el-descriptions-item>
            <el-descriptions-item label="差旅报备">{{ detail.trip.hasTravelReport }}</el-descriptions-item>
          </el-descriptions>
        </section>

        <section class="block">
          <h4>行程成员（{{ detail.members?.length || 0 }}）</h4>
          <el-table :data="detail.members || []" size="small" border max-height="220">
            <el-table-column prop="empName" label="姓名" width="90" />
            <el-table-column prop="empNo" label="工号" width="90" />
            <el-table-column prop="deptName" label="部门" min-width="120" show-overflow-tooltip />
            <el-table-column prop="roleType" label="角色" width="100" />
            <el-table-column prop="sex" label="性别" width="60" />
          </el-table>
        </section>

        <section class="block">
          <h4>合住异常（{{ detail.shareFindings?.length || 0 }}）</h4>
          <el-empty v-if="!(detail.shareFindings || []).length" description="无合住异常" :image-size="48" />
          <el-collapse v-else>
            <el-collapse-item
              v-for="item in detail.shareFindings"
              :key="item.finding_id"
              :title="`${item.rule_code} · ${item.risk_level || ''} · ${item.city || ''}`"
              :name="item.finding_id"
            >
              <p class="muted">{{ item.remark || item.hotel_names || '-' }}</p>
              <p class="muted">成员：{{ item.member_names || '-' }}</p>
              <p class="muted">
                区间：{{ item.episode_start || '-' }} ~ {{ item.episode_end || '-' }}
              </p>
            </el-collapse-item>
          </el-collapse>
        </section>

        <section class="block">
          <h4>其他异常（{{ detail.otherFindings?.length || 0 }}）</h4>
          <el-empty v-if="!(detail.otherFindings || []).length" description="无其他异常" :image-size="48" />
          <el-table v-else :data="detail.otherFindings" size="small" border>
            <el-table-column prop="rule_code" label="规则" width="70" />
            <el-table-column prop="risk_level" label="风险" width="70" />
            <el-table-column prop="hotel_name" label="酒店" min-width="140" show-overflow-tooltip />
            <el-table-column prop="hit_keyword" label="命中词" width="90" show-overflow-tooltip />
            <el-table-column prop="remark" label="说明" min-width="140" show-overflow-tooltip />
          </el-table>
        </section>

        <section class="block">
          <h4>履职异常（{{ detail.dutyFindings?.length || 0 }}）</h4>
          <el-empty v-if="!(detail.dutyFindings || []).length" description="无履职异常" :image-size="48" />
          <el-collapse v-else>
            <el-collapse-item
              v-for="item in detail.dutyFindings"
              :key="item.finding_id"
              :title="`${item.rule_code} ${item.rule_name || ''} · ${item.risk_level || ''} · ${item.emp_name || ''}`"
              :name="item.finding_id"
            >
              <p class="muted">
                {{ item.event_date || item.event_time || '-' }}
                · {{ item.transport_mode || '' }}
                · {{ item.from_place || '' }} → {{ item.to_place || '' }}
              </p>
              <p class="muted">{{ item.remark || '-' }}</p>
              <p v-if="item.link_strength" class="muted">关联强度：{{ item.link_strength }}</p>
              <el-table
                v-if="(item.evidence || []).length"
                :data="item.evidence"
                size="small"
                border
                style="margin-top: 8px"
              >
                <el-table-column prop="type" label="证据类型" width="90" />
                <el-table-column prop="refId" label="引用" width="120" show-overflow-tooltip />
                <el-table-column prop="time" label="时间" width="150" />
                <el-table-column prop="text" label="摘要" min-width="160" show-overflow-tooltip />
              </el-table>
            </el-collapse-item>
          </el-collapse>
        </section>
      </template>
      <el-empty v-else-if="!loading" description="暂无详情" />
    </div>
  </el-drawer>
</template>

<script setup>
defineProps({
  modelValue: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  detail: { type: Object, default: null }
})

const emit = defineEmits(['update:modelValue'])
</script>

<style scoped>
.trip-drawer { padding: 0 4px 24px; }
.block { margin-bottom: 20px; }
.block h4 { margin: 0 0 10px; font-size: 14px; font-weight: 600; color: #303133; }
.muted { margin: 4px 0; color: #606266; font-size: 13px; line-height: 1.5; }
</style>
