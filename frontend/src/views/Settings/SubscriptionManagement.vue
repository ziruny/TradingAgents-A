<template>
  <div class="subscription-management">
    <el-card shadow="never">
      <template #header>
        <div class="header-row">
          <div class="title">订阅管理</div>
          <div class="actions">
            <el-button plain @click="scrollToSection('section-plan-admin')">模板管理</el-button>
            <el-button plain :disabled="!selectedUserId" @click="scrollToSection('grant-subscription-section')">开通/续期</el-button>
            <el-button plain :disabled="!selectedUserId" @click="scrollToSection('section-subscriptions')">订阅信息</el-button>
            <el-button plain :disabled="!selectedUserId" @click="scrollToSection('section-usage-logs')">额度流水</el-button>
            <el-button plain @click="scrollToSection('section-reservation-repair')">预扣修复</el-button>
            <el-button @click="loadUsers" :loading="loadingUsers">刷新用户</el-button>
          </div>
        </div>
      </template>

      <el-form label-width="110px">
        <el-form-item label="选择用户">
          <el-select
            v-model="selectedUserId"
            filterable
            placeholder="请选择用户"
            style="width: 420px"
            @change="handleUserChange"
          >
            <el-option
              v-for="u in users"
              :key="u.id"
              :label="u.username + ' (' + u.email + ')'"
              :value="u.id"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <el-collapse v-model="activePanels" style="margin-top: 8px;">
        <el-collapse-item name="plan">
          <template #title>
            <div class="collapse-title" id="section-plan-admin">
              <span>套餐模板管理</span>
              <span class="small-muted" style="margin-left: 10px;">共 {{ plans.length }} 个</span>
            </div>
          </template>

          <div class="header-row" style="margin: 8px 0 10px 0;">
            <div class="section-title" style="margin: 0;">模板列表</div>
            <div class="actions">
              <el-checkbox v-model="plansEnabledOnly" style="margin-right: 10px;">仅启用</el-checkbox>
              <el-checkbox v-model="plansIncludeDeleted" style="margin-right: 10px;">含已删除</el-checkbox>
              <el-button :loading="loadingPlans" @click="loadPlans">刷新模板</el-button>
              <el-button type="primary" plain @click="openCreatePlan">新建模板</el-button>
            </div>
          </div>
          <el-table
            :data="plans"
            stripe
            style="width: 100%"
            v-loading="loadingPlans"
            :row-class-name="planRowClassName"
            @row-click="onPlanRowClick"
          >
            <el-table-column prop="plan_name" label="名称" min-width="160" />
            <el-table-column prop="plan_code" label="编码" min-width="140" />
            <el-table-column prop="billing_type" label="计费" width="140" />
            <el-table-column label="价格" width="140">
              <template #default="scope">
                <span v-if="scope.row.price_cents != null">
                  {{ (Number(scope.row.price_cents) / 100).toFixed(2) }} {{ scope.row.currency || '' }}
                </span>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="启用" width="100">
              <template #default="scope">
                <div>
                  <el-tag v-if="scope.row.deleted_at" type="danger">已删除</el-tag>
                  <el-tag v-else :type="scope.row.enabled ? 'success' : 'info'">
                    {{ scope.row.enabled ? '启用' : '禁用' }}
                  </el-tag>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="更新时间" min-width="180">
              <template #default="scope">
                {{ formatDateTime(scope.row.updated_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="440" fixed="right">
              <template #default="scope">
                <el-button size="small" plain @click.stop="usePlan(scope.row)">使用</el-button>
                <el-button size="small" type="primary" plain @click.stop="openEditPlan(scope.row)">编辑</el-button>
                <el-button
                  size="small"
                  :type="scope.row.enabled ? 'warning' : 'success'"
                  plain
                  :loading="togglingPlanId === String(scope.row._id || '')"
                  @click.stop="togglePlan(scope.row)"
                  :disabled="!!scope.row.deleted_at"
                >
                  {{ scope.row.enabled ? '禁用' : '启用' }}
                </el-button>
                <el-button size="small" type="danger" plain @click.stop="deletePlan(scope.row)">删除</el-button>
                <el-button v-if="scope.row.deleted_at" size="small" type="warning" plain @click.stop="restorePlan(scope.row)">
                  恢复
                </el-button>
                <el-button v-if="scope.row.deleted_at" size="small" type="danger" @click.stop="deletePlan(scope.row, true)">
                  彻底删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-collapse-item>

      <el-dialog v-model="planDialogVisible" :title="planDialogTitle" width="720px" :close-on-click-modal="false">
        <el-form :model="planForm" label-width="120px">
          <el-form-item label="套餐编码">
            <el-input v-model="planForm.plan_code" style="width: 320px" :disabled="planDialogMode === 'edit'" />
          </el-form-item>
          <el-form-item label="套餐名称">
            <el-input v-model="planForm.plan_name" style="width: 320px" />
          </el-form-item>
          <el-form-item label="计费类型">
            <el-select v-model="planForm.billing_type" style="width: 320px">
              <el-option label="按次付费" value="per_use" />
              <el-option label="包月次数" value="monthly_quota" />
              <el-option label="包月不限次" value="monthly_unlimited" />
            </el-select>
          </el-form-item>
          <el-form-item label="价格(元)">
            <el-input-number v-model="planForm.price_yuan" :min="0" :max="999999" :precision="2" :step="1" />
            <el-select v-model="planForm.currency" style="width: 120px; margin-left: 10px;">
              <el-option label="CNY" value="CNY" />
              <el-option label="USD" value="USD" />
            </el-select>
          </el-form-item>
          <el-form-item label="有效期(天)">
            <el-input-number v-model="planForm.duration_days" :min="1" :max="3650" />
          </el-form-item>
          <el-form-item label="总额度">
            <el-input-number v-model="planForm.quota_total" :min="0" :max="1000000" />
          </el-form-item>
          <el-form-item label="市场白名单">
            <el-select v-model="planForm.markets_allowed" multiple filterable style="width: 520px">
              <el-option
                v-for="m in marketOptions"
                :key="m.id"
                :label="(m.display_name || m.name) + ' (' + m.id + ')'"
                :value="m.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="模型白名单">
            <el-select v-model="planForm.models_allowed" multiple filterable style="width: 520px">
              <el-option
                v-for="m in llmOptions"
                :key="modelKey(m.provider, m.model_name)"
                :label="(m.model_display_name || m.model_name) + ' [' + m.provider + ']'"
                :value="modelKey(m.provider, m.model_name)"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="启用">
            <el-switch v-model="planForm.enabled" />
          </el-form-item>
        </el-form>

        <template #footer>
          <el-button @click="planDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="planSubmitting" @click="submitPlan">保存</el-button>
        </template>
      </el-dialog>

        <el-collapse-item name="subscriptions">
          <template #title>
            <div class="collapse-title" id="section-subscriptions">
              <span>订阅信息</span>
              <span class="small-muted" style="margin-left: 10px;">当前用户：{{ selectedUserId || '-' }}</span>
            </div>
          </template>

          <div class="section-title" id="section-active-subscription">当前有效订阅</div>
          <div v-if="activeSubscription" style="margin-bottom: 10px;">
            <el-button type="primary" plain @click="openEditDialog">编辑当前订阅</el-button>
          </div>
          <el-table
            :data="activeSubscription ? [activeSubscription] : []"
            stripe
            style="width: 100%"
            v-loading="loadingSub"
            :row-class-name="activeSubRowClassName"
          >
            <el-table-column prop="plan_name" label="套餐" min-width="140" />
            <el-table-column prop="plan_code" label="套餐编码" min-width="140" />
            <el-table-column prop="is_trial" label="试用" width="100">
              <template #default="scope">
                <el-tag :type="scope.row.is_trial ? 'warning' : 'info'">
                  {{ scope.row.is_trial ? '是' : '否' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="quota_total" label="总额度" width="120" />
            <el-table-column prop="quota_remaining" label="剩余额度" width="120" />
            <el-table-column label="开始时间" min-width="180">
              <template #default="scope">
                {{ formatDateTime(scope.row.starts_at) }}
              </template>
            </el-table-column>
            <el-table-column label="结束时间" min-width="180">
              <template #default="scope">
                {{ formatDateTime(scope.row.ends_at) }}
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="selectedUserId && !activeSubscription && !loadingSub" description="该用户暂无有效订阅" />

          <el-divider />

          <div class="section-title">订阅历史</div>
          <el-table :data="subscriptions" stripe style="width: 100%" v-loading="loadingHistory">
            <el-table-column prop="plan_name" label="套餐" min-width="140" />
            <el-table-column prop="plan_code" label="套餐编码" min-width="140" />
            <el-table-column label="状态" width="120">
              <template #default="scope">
                {{ subscriptionStatusLabel(scope.row.status) }}
              </template>
            </el-table-column>
            <el-table-column prop="quota_total" label="总额度" width="120" />
            <el-table-column prop="quota_remaining" label="剩余额度" width="120" />
            <el-table-column label="开始时间" min-width="180">
              <template #default="scope">
                {{ formatDateTime(scope.row.starts_at) }}
              </template>
            </el-table-column>
            <el-table-column label="结束时间" min-width="180">
              <template #default="scope">
                {{ formatDateTime(scope.row.ends_at) }}
              </template>
            </el-table-column>
            <el-table-column label="市场/模型" min-width="260">
              <template #default="scope">
                <div class="small-muted">markets: {{ (scope.row.markets_allowed || []).join(', ') }}</div>
                <div class="small-muted">
                  models: {{ (scope.row.models_allowed || []).map((m: any) => `${m.provider}/${m.model_name}`).join(', ') }}
                </div>
              </template>
            </el-table-column>
          </el-table>
        </el-collapse-item>

        <el-collapse-item name="usage">
          <template #title>
            <div class="collapse-title" id="section-usage-logs">
              <span>额度审计流水</span>
              <span class="small-muted" style="margin-left: 10px;">{{ usageLogs.length }} 条</span>
            </div>
          </template>

          <div class="header-row" style="margin: 8px 0 10px 0;">
            <div class="section-title" style="margin: 0;">额度审计流水</div>
            <div class="actions">
              <el-input-number v-model="usageLogsLimit" :min="1" :max="1000" controls-position="right" style="width: 140px;" />
              <el-button style="margin-left: 8px" :disabled="!selectedUserId" :loading="loadingUsageLogs" @click="loadUsageLogs">
                刷新流水
              </el-button>
            </div>
          </div>
          <el-table :data="usageLogs" stripe style="width: 100%" v-loading="loadingUsageLogs">
            <el-table-column label="时间" min-width="180">
              <template #default="scope">
                {{ formatDateTime(scope.row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="动作" width="150">
              <template #default="scope">
                {{ quotaActionLabel(scope.row.action) }}
              </template>
            </el-table-column>
            <el-table-column prop="amount" label="额度" width="90" />
            <el-table-column label="原因" min-width="160">
              <template #default="scope">
                {{ quotaReasonLabel(scope.row.reason) }}
              </template>
            </el-table-column>
            <el-table-column prop="task_id" label="任务ID" min-width="160" />
            <el-table-column prop="subscription_id" label="订阅ID" min-width="180" />
            <el-table-column label="状态变更" min-width="180">
              <template #default="scope">
                <div class="small-muted">
                  {{ quotaStatusLabel(scope.row.status_before) }} -> {{ quotaStatusLabel(scope.row.status_after) }}
                </div>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="selectedUserId && !loadingUsageLogs && usageLogs.length === 0" description="暂无额度流水" />
        </el-collapse-item>

        <el-collapse-item name="repair">
          <template #title>
            <div class="collapse-title" id="section-reservation-repair">
              <span>额度预扣修复</span>
              <span class="small-muted" style="margin-left: 10px;">悬挂 {{ staleReservations.length }} 条</span>
            </div>
          </template>

          <div class="header-row" style="margin: 8px 0 10px 0;">
            <div class="section-title" style="margin: 0;">额度预扣修复</div>
            <div class="actions">
              <el-input-number v-model="recoverExpiredLimit" :min="1" :max="5000" controls-position="right" style="width: 160px;" />
              <el-button style="margin-left: 8px" :loading="loadingRecoverExpired" @click="recoverExpired">
                回收过期
              </el-button>
              <el-input-number v-model="staleMinAgeMinutes" :min="0" :max="1440" controls-position="right" style="width: 160px;" />
              <el-button style="margin-left: 8px" :loading="loadingStaleReservations" @click="loadStaleReservations">
                刷新悬挂
              </el-button>
            </div>
          </div>

      <el-form label-width="90px" style="margin-bottom: 10px;">
        <el-form-item label="任务ID">
          <el-input v-model="repairTaskId" placeholder="输入 task_id" style="width: 420px" />
          <el-button style="margin-left: 8px" :disabled="!selectedUserId || !repairTaskId" :loading="loadingReservationDetail" @click="loadReservationDetail">
            查询
          </el-button>
          <el-button style="margin-left: 8px" :disabled="!selectedUserId || !repairTaskId" :loading="loadingForceCommit" type="success" plain @click="forceCommit">
            强制确认
          </el-button>
          <el-button style="margin-left: 8px" :disabled="!selectedUserId || !repairTaskId" :loading="loadingForceRelease" type="danger" plain @click="forceRelease">
            强制释放
          </el-button>
        </el-form-item>
      </el-form>

      <el-table :data="reservationDetail ? [reservationDetail] : []" stripe style="width: 100%" v-loading="loadingReservationDetail">
        <el-table-column prop="task_id" label="任务ID" min-width="160" />
        <el-table-column prop="user_id" label="用户ID" min-width="140" />
        <el-table-column prop="subscription_id" label="订阅ID" min-width="180" />
        <el-table-column prop="amount" label="额度" width="90" />
        <el-table-column label="状态" width="120">
          <template #default="scope">
            {{ quotaStatusLabel(scope.row.status) }}
          </template>
        </el-table-column>
        <el-table-column label="创建时间" min-width="180">
          <template #default="scope">
            {{ formatDateTime(scope.row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="过期时间" min-width="180">
          <template #default="scope">
            {{ formatDateTime(scope.row.expires_at) }}
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loadingReservationDetail && repairTaskId && !reservationDetail" description="未找到该任务的预扣记录" />

      <div class="section-title" style="margin-top: 10px;">悬挂预扣列表（超过 {{ staleMinAgeMinutes }} 分钟，0=全部预扣）</div>
      <el-table :data="staleReservations" stripe style="width: 100%" v-loading="loadingStaleReservations">
        <el-table-column prop="task_id" label="任务ID" min-width="160" />
        <el-table-column prop="user_id" label="用户ID" min-width="140" />
        <el-table-column prop="subscription_id" label="订阅ID" min-width="180" />
        <el-table-column prop="amount" label="额度" width="90" />
        <el-table-column label="状态" width="120">
          <template #default="scope">
            {{ quotaStatusLabel(scope.row.status) }}
          </template>
        </el-table-column>
        <el-table-column label="创建时间" min-width="180">
          <template #default="scope">
            {{ formatDateTime(scope.row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="过期时间" min-width="180">
          <template #default="scope">
            {{ formatDateTime(scope.row.expires_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="scope">
            <el-button size="small" type="success" plain @click="forceCommitRow(scope.row)">确认</el-button>
            <el-button size="small" type="danger" plain @click="forceReleaseRow(scope.row)">释放</el-button>
            <el-button size="small" plain @click="prefillTask(scope.row)">填入</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loadingStaleReservations && staleReservations.length === 0" description="暂无悬挂预扣" />

        </el-collapse-item>

        <el-collapse-item name="grant">
          <template #title>
            <div class="collapse-title" id="grant-subscription-section">
              <span>开通/续期订阅</span>
              <span class="small-muted" style="margin-left: 10px;">当前选择模板：{{ selectedPlan?.plan_code || '-' }}</span>
            </div>
          </template>

          <el-alert
            title="提示"
            type="info"
            description="会直接创建一条新的订阅记录（并不会覆盖历史记录）。若要续期，建议使用相同 plan_code/plan_name，设置新的有效期。"
            :closable="false"
            style="margin-bottom: 12px;"
          />

          <el-form ref="formRef" :model="form" :rules="rules" label-width="110px">
            <el-form-item label="套餐模板" prop="plan_id">
              <el-select
                v-model="form.plan_id"
                filterable
                clearable
                placeholder="请选择套餐模板"
                style="width: 520px"
                :loading="loadingPlans"
                @change="onPlanChange"
              >
                <el-option
                  v-for="p in plans.filter((x:any) => !!x && !!x._id && !x.deleted_at)"
                  :key="String(p._id)"
                  :label="(p.plan_name || p.plan_code) + ' [' + (p.billing_type || '-') + ']'"
                  :value="String(p._id)"
                />
              </el-select>
            </el-form-item>

            <el-form-item v-if="selectedPlan" label="模板预览">
              <el-descriptions :column="1" border style="width: 520px">
                <el-descriptions-item label="编码">{{ selectedPlan.plan_code }}</el-descriptions-item>
                <el-descriptions-item label="名称">{{ selectedPlan.plan_name }}</el-descriptions-item>
                <el-descriptions-item label="计费">{{ selectedPlan.billing_type }}</el-descriptions-item>
                <el-descriptions-item label="价格">
                  {{ selectedPlan.price_cents != null ? (Number(selectedPlan.price_cents) / 100).toFixed(2) : '-' }}
                  {{ selectedPlan.currency || '' }}
                </el-descriptions-item>
                <el-descriptions-item label="有效期(天)">{{ selectedPlan.duration_days ?? '-' }}</el-descriptions-item>
                <el-descriptions-item label="总额度">{{ selectedPlan.quota_total ?? '-' }}</el-descriptions-item>
                <el-descriptions-item label="市场">{{ (selectedPlan.markets_allowed || []).join(', ') || '-' }}</el-descriptions-item>
                <el-descriptions-item label="模型">
                  {{ (selectedPlan.models_allowed || []).map((m:any)=>`${m.provider}/${m.model_name}`).join(', ') || '-' }}
                </el-descriptions-item>
              </el-descriptions>
            </el-form-item>

            <el-form-item>
              <el-button type="primary" :loading="submitting" :disabled="!selectedUserId || !form.plan_id" @click="submitGrant">
                开通/续期
              </el-button>
            </el-form-item>
          </el-form>
        </el-collapse-item>
      </el-collapse>
    </el-card>

    <el-dialog v-model="editDialogVisible" title="编辑当前订阅" width="680px" :close-on-click-modal="false">
      <el-form :model="editForm" label-width="120px">
        <el-form-item label="结束时间">
          <el-date-picker v-model="editForm.ends_at" type="datetime" placeholder="选择结束时间" style="width: 320px" />
        </el-form-item>
        <el-form-item label="总额度">
          <el-input-number v-model="editForm.quota_total" :min="0" :max="1000000" />
        </el-form-item>
        <el-form-item label="剩余额度">
          <el-input-number v-model="editForm.quota_remaining" :min="0" :max="1000000" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="editForm.status" placeholder="选择状态" style="width: 200px">
            <el-option label="生效中" value="active" />
            <el-option label="已过期" value="expired" />
            <el-option label="已取消" value="canceled" />
          </el-select>
        </el-form-item>
        <el-form-item label="市场白名单">
          <el-select v-model="editForm.markets_allowed" multiple filterable style="width: 520px">
            <el-option
              v-for="m in marketOptions"
              :key="m.id"
              :label="(m.display_name || m.name) + ' (' + m.id + ')'"
              :value="m.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="模型白名单">
          <el-select v-model="editForm.models_allowed" multiple filterable style="width: 520px">
            <el-option
              v-for="m in llmOptions"
              :key="modelKey(m.provider, m.model_name)"
              :label="(m.model_display_name || m.model_name) + ' [' + m.provider + ']'"
              :value="modelKey(m.provider, m.model_name)"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="editSubmitting" @click="submitEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import { authApi } from '@/api/auth'
import { subscriptionApi, type SubscriptionDoc } from '@/api/subscription'
import { configApi, type MarketCategory, type LLMConfig } from '@/api/config'
import { quotaAdminApi, type QuotaUsageLogRecord, type QuotaReservationRecord } from '@/api/quotaAdmin'
import { subscriptionPlanApi, type SubscriptionPlanDoc, type BillingType } from '@/api/subscriptionPlan'

type AdminUserRow = {
  id: string
  username: string
  email: string
  is_admin: boolean
  is_active: boolean
  created_at?: string
}

const loadingUsers = ref(false)
const users = ref<AdminUserRow[]>([])
const selectedUserId = ref<string>('')

const loadingSub = ref(false)
const activeSubscription = ref<SubscriptionDoc | null>(null)

const loadingHistory = ref(false)
const subscriptions = ref<SubscriptionDoc[]>([])

const loadingUsageLogs = ref(false)
const usageLogs = ref<QuotaUsageLogRecord[]>([])
const usageLogsLimit = ref<number>(200)

const loadingReservationDetail = ref(false)
const reservationDetail = ref<QuotaReservationRecord | null>(null)
const repairTaskId = ref<string>('')
const loadingForceCommit = ref(false)
const loadingForceRelease = ref(false)

const loadingStaleReservations = ref(false)
const staleReservations = ref<QuotaReservationRecord[]>([])
const staleMinAgeMinutes = ref<number>(30)

const loadingRecoverExpired = ref(false)
const recoverExpiredLimit = ref<number>(500)

const marketOptions = ref<MarketCategory[]>([])
const llmOptions = ref<LLMConfig[]>([])

const loadingPlans = ref(false)
const plans = ref<SubscriptionPlanDoc[]>([])

const plansEnabledOnly = ref(false)
const plansIncludeDeleted = ref(false)

const activePanels = ref<string[]>(['plan', 'grant', 'subscriptions'])
const selectedPlanRowId = ref<string>('')
const highlightActiveSub = ref(false)
 

const planDialogVisible = ref(false)
const planDialogMode = ref<'create' | 'edit'>('create')
const planSubmitting = ref(false)
const togglingPlanId = ref('')
const editingPlanId = ref('')
const planDialogTitle = ref('')
const planForm = ref({
  plan_code: '',
  plan_name: '',
  billing_type: 'per_use' as BillingType,
  price_yuan: 0,
  currency: 'CNY',
  duration_days: 30,
  quota_total: 0,
  markets_allowed: [] as string[],
  models_allowed: [] as string[],
  enabled: true
})

const modelKey = (provider: string, modelName: string) => `${provider}::${modelName}`
const parseModelKey = (key: string) => {
  const parts = String(key || '').split('::')
  return { provider: parts[0] || '', model_name: parts[1] || '' }
}

const pad2 = (n: number) => String(n).padStart(2, '0')
const formatDateTime = (value: any) => {
  if (!value) return ''
  let v: any = value
  if (typeof v === 'string') {
    const s = v.trim()
    const hasTimeZone = /([zZ]|[+-]\d{2}:?\d{2})$/.test(s)
    if (!hasTimeZone && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/.test(s)) {
      v = `${s}Z`
    }
  }
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(value)
  const y = d.getFullYear()
  const m = pad2(d.getMonth() + 1)
  const dd = pad2(d.getDate())
  const hh = pad2(d.getHours())
  const mm = pad2(d.getMinutes())
  return `${y}-${m}-${dd} ${hh}:${mm}`
}

const subscriptionStatusLabel = (status: any) => {
  const s = String(status || '').trim().toLowerCase()
  if (s === 'active') return '生效中'
  if (s === 'expired') return '已过期'
  if (s === 'canceled' || s === 'cancelled') return '已取消'
  if (!s) return ''
  return s
}

const quotaStatusLabel = (status: any) => {
  const s = String(status || '').trim().toLowerCase()
  if (s === 'reserved') return '已预扣'
  if (s === 'committed') return '已确认'
  if (s === 'released') return '已释放'
  if (!s) return ''
  return s
}

const quotaActionLabel = (action: any) => {
  const a = String(action || '').trim().toLowerCase()
  if (a === 'reserve') return '预扣'
  if (a === 'reserve_idempotent') return '预扣(幂等)'
  if (a === 'commit') return '确认'
  if (a === 'release') return '释放'
  if (a === 'recover_expired') return '超时回收'
  if (!a) return ''
  return a
}

const quotaReasonLabel = (reason: any) => {
  const r = String(reason || '').trim().toLowerCase()
  if (r === 'analysis_submit') return '提交分析'
  if (r === 'analysis_success') return '分析成功'
  if (r === 'analysis_failed') return '分析失败'
  if (r === 'expired_timeout') return '超时释放'
  if (r === 'idempotent') return '幂等'
  if (!r) return ''
  return r
}

const formRef = ref()
const submitting = ref(false)

const form = ref({
  plan_id: ''
})

const selectedPlan = ref<any>(null)

const onPlanChange = (planId: string) => {
  if (!planId) {
    selectedPlan.value = null
    selectedPlanRowId.value = ''
    return
  }
  const p: any = (plans.value || []).find((x: any) => String(x?._id) === String(planId))
  selectedPlan.value = p || null
  selectedPlanRowId.value = String(planId)
}

const onPlanRowClick = (row: any) => {
  const id = String(row?._id || '')
  if (!id) return
  if (row?.deleted_at) {
    ElMessage.warning('该模板已删除，无法使用')
    return
  }
  usePlan(row)
}

const planRowClassName = ({ row }: any) => {
  const id = String(row?._id || '')
  if (id && selectedPlanRowId.value && id === selectedPlanRowId.value) return 'row-selected'
  return ''
}

const activeSubRowClassName = () => {
  return highlightActiveSub.value ? 'row-highlight' : ''
}

const scrollToSection = (id: string) => {
  if (id === 'section-plan-admin') {
    if (!activePanels.value.includes('plan')) activePanels.value = [...activePanels.value, 'plan']
  }
  if (id === 'grant-subscription-section') {
    if (!activePanels.value.includes('grant')) activePanels.value = [...activePanels.value, 'grant']
  }
  if (id === 'section-subscriptions' || id === 'section-active-subscription') {
    if (!activePanels.value.includes('subscriptions')) activePanels.value = [...activePanels.value, 'subscriptions']
  }
  if (id === 'section-usage-logs') {
    if (!activePanels.value.includes('usage')) activePanels.value = [...activePanels.value, 'usage']
  }
  if (id === 'section-reservation-repair') {
    if (!activePanels.value.includes('repair')) activePanels.value = [...activePanels.value, 'repair']
  }
  setTimeout(() => {
    const el = document.getElementById(id)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, 30)
}

const loadPlans = async () => {
  loadingPlans.value = true
  try {
    const res: any = await subscriptionPlanApi.adminListPlans({
      enabled_only: plansEnabledOnly.value,
      include_deleted: plansIncludeDeleted.value,
      limit: 500
    })
    plans.value = res?.data?.plans || []
    if (form.value.plan_id) {
      const p: any = (plans.value || []).find((x: any) => String(x?._id) === String(form.value.plan_id))
      selectedPlan.value = p || null
      selectedPlanRowId.value = p ? String(form.value.plan_id) : ''
    } else {
      selectedPlan.value = null
      selectedPlanRowId.value = ''
    }
  } catch (e: any) {
    plans.value = []
    selectedPlan.value = null
    selectedPlanRowId.value = ''
  } finally {
    loadingPlans.value = false
  }
}

watch(
  () => [plansEnabledOnly.value, plansIncludeDeleted.value],
  async () => {
    await loadPlans()
  }
)

const usePlan = (row: any) => {
  const id = String(row?._id || '')
  if (!id) return
  if (row?.deleted_at) {
    ElMessage.warning('该模板已删除，无法使用')
    return
  }
  form.value.plan_id = id
  onPlanChange(id)
  setTimeout(() => {
    const el = document.getElementById('grant-subscription-section')
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, 30)
}

const deletePlan = async (row: any, hard: boolean = false) => {
  const id = String(row?._id || '')
  if (!id) return
  try {
    await ElMessageBox.confirm(
      hard
        ? '确认彻底删除该套餐模板？（不可恢复；若已被订阅引用将被拒绝）'
        : '确认删除该套餐模板？（默认软删除，可在列表中使用“恢复”撤销删除）',
      '删除确认',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消'
      }
    )
  } catch {
    return
  }

  try {
    const res: any = await subscriptionPlanApi.adminDeletePlan(id, hard ? { hard: true } : undefined)
    if (res?.success) {
      ElMessage.success('已删除')
      if (form.value.plan_id && String(form.value.plan_id) === id) {
        form.value.plan_id = ''
        selectedPlan.value = null
      }
      await loadPlans()
    } else {
      ElMessage.error(res?.message || '删除失败')
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '删除失败')
  }
}

const restorePlan = async (row: any) => {
  const id = String(row?._id || '')
  if (!id) return
  try {
    await ElMessageBox.confirm('确认恢复该套餐模板？（恢复后默认仍为禁用状态）', '恢复确认', {
      type: 'warning',
      confirmButtonText: '恢复',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }

  try {
    const res: any = await subscriptionPlanApi.adminRestorePlan(id)
    if (res?.success) {
      ElMessage.success('已恢复')
      await loadPlans()
    } else {
      ElMessage.error(res?.message || '恢复失败')
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '恢复失败')
  }
}

const openCreatePlan = () => {
  planDialogMode.value = 'create'
  editingPlanId.value = ''
  planDialogTitle.value = '新建套餐模板'
  planForm.value = {
    plan_code: '',
    plan_name: '',
    billing_type: 'per_use',
    price_yuan: 0,
    currency: 'CNY',
    duration_days: 30,
    quota_total: 0,
    markets_allowed: [],
    models_allowed: [],
    enabled: true
  }
  planDialogVisible.value = true
}

const openEditPlan = (row: any) => {
  const id = String(row?._id || '')
  if (!id) return
  planDialogMode.value = 'edit'
  editingPlanId.value = id
  planDialogTitle.value = '编辑套餐模板'
  planForm.value = {
    plan_code: String(row?.plan_code || ''),
    plan_name: String(row?.plan_name || ''),
    billing_type: (row?.billing_type || 'per_use') as BillingType,
    price_yuan: row?.price_cents != null ? Number(row.price_cents) / 100 : 0,
    currency: String(row?.currency || 'CNY'),
    duration_days: Number(row?.duration_days ?? 30),
    quota_total: Number(row?.quota_total ?? 0),
    markets_allowed: Array.isArray(row?.markets_allowed) ? [...row.markets_allowed] : [],
    models_allowed: Array.isArray(row?.models_allowed)
      ? row.models_allowed.map((m: any) => modelKey(String(m.provider || ''), String(m.model_name || '')))
      : [],
    enabled: !!row?.enabled
  }
  planDialogVisible.value = true
}

const submitPlan = async () => {
  planSubmitting.value = true
  try {
    const payload: any = {
      plan_name: planForm.value.plan_name,
      billing_type: planForm.value.billing_type,
      price_cents: Math.round(Number(planForm.value.price_yuan || 0) * 100),
      currency: planForm.value.currency,
      duration_days: planForm.value.duration_days,
      quota_total: planForm.value.quota_total,
      markets_allowed: planForm.value.markets_allowed,
      models_allowed: (planForm.value.models_allowed || [])
        .map((k: string) => parseModelKey(k))
        .filter((m: any) => !!m.provider && !!m.model_name),
      enabled: planForm.value.enabled
    }

    if (planDialogMode.value === 'create') {
      if (!planForm.value.plan_code || !planForm.value.plan_name) {
        ElMessage.warning('请填写套餐编码与名称')
        return
      }
      const createPayload: any = {
        plan_code: planForm.value.plan_code,
        ...payload
      }
      const res: any = await subscriptionPlanApi.adminCreatePlan(createPayload)
      if (!res?.success) {
        ElMessage.error(res?.message || '创建失败')
        return
      }
      ElMessage.success('创建成功')
    } else {
      const planId = editingPlanId.value
      if (!planId) return
      const res: any = await subscriptionPlanApi.adminUpdatePlan(planId, payload)
      if (!res?.success) {
        ElMessage.error(res?.message || '更新失败')
        return
      }
      ElMessage.success('更新成功')
    }

    planDialogVisible.value = false
    await loadPlans()
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败')
  } finally {
    planSubmitting.value = false
  }
}

const togglePlan = async (row: any) => {
  const id = String(row?._id || '')
  if (!id) return
  togglingPlanId.value = id
  try {
    const res: any = await subscriptionPlanApi.adminUpdatePlan(id, { enabled: !row?.enabled })
    if (!res?.success) {
      ElMessage.error(res?.message || '更新失败')
      return
    }
    await loadPlans()
  } catch (e: any) {
    ElMessage.error(e?.message || '更新失败')
  } finally {
    togglingPlanId.value = ''
  }
}

const rules = {
  plan_id: [{ required: true, message: '请选择套餐模板', trigger: 'change' }]
}

const loadUsers = async () => {
  loadingUsers.value = true
  try {
    const res = await authApi.listUsers({ skip: 0, limit: 500 })
    if (res.success) {
      users.value = (res.data?.users || []) as AdminUserRow[]
    } else {
      ElMessage.error(res.message || '获取用户列表失败')
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '获取用户列表失败')
  } finally {
    loadingUsers.value = false
  }
}

const loadReservationDetail = async () => {
  if (!selectedUserId.value || !repairTaskId.value) {
    reservationDetail.value = null
    return
  }
  loadingReservationDetail.value = true
  try {
    const res: any = await quotaAdminApi.getReservationDetail({
      user_id: selectedUserId.value,
      task_id: repairTaskId.value
    })
    reservationDetail.value = res?.data?.reservation || null
  } catch (e: any) {
    reservationDetail.value = null
    ElMessage.error(e?.message || '查询预扣记录失败')
  } finally {
    loadingReservationDetail.value = false
  }
}

const loadStaleReservations = async () => {
  loadingStaleReservations.value = true
  try {
    const res: any = await quotaAdminApi.listStaleReservations({
      min_age_minutes: staleMinAgeMinutes.value,
      limit: 200
    })
    staleReservations.value = res?.data?.records || []
  } catch (e: any) {
    staleReservations.value = []
    ElMessage.error(e?.message || '加载悬挂预扣失败')
  } finally {
    loadingStaleReservations.value = false
  }
}

const recoverExpired = async () => {
  loadingRecoverExpired.value = true
  try {
    const res: any = await quotaAdminApi.recoverExpiredReservations({
      limit: recoverExpiredLimit.value
    })
    const recovered = res?.data?.recovered ?? res?.data?.checked_limit
    ElMessage.success(`已回收过期预扣：${recovered ?? 0} 条`)
    await loadUsageLogs()
    await loadStaleReservations()
  } catch (e: any) {
    ElMessage.error(e?.message || '回收过期预扣失败')
  } finally {
    loadingRecoverExpired.value = false
  }
}

const forceCommit = async () => {
  if (!selectedUserId.value || !repairTaskId.value) return
  loadingForceCommit.value = true
  try {
    const res: any = await quotaAdminApi.forceCommitReservation({
      user_id: selectedUserId.value,
      task_id: repairTaskId.value
    })
    reservationDetail.value = res?.data?.reservation || null
    ElMessage.success('已提交强制确认')
    await loadUsageLogs()
    await loadStaleReservations()
  } catch (e: any) {
    ElMessage.error(e?.message || '强制确认失败')
  } finally {
    loadingForceCommit.value = false
  }
}

const forceRelease = async () => {
  if (!selectedUserId.value || !repairTaskId.value) return
  loadingForceRelease.value = true
  try {
    const res: any = await quotaAdminApi.forceReleaseReservation({
      user_id: selectedUserId.value,
      task_id: repairTaskId.value
    })
    reservationDetail.value = res?.data?.reservation || null
    ElMessage.success('已提交强制释放')
    await loadUsageLogs()
    await loadStaleReservations()
  } catch (e: any) {
    ElMessage.error(e?.message || '强制释放失败')
  } finally {
    loadingForceRelease.value = false
  }
}

const forceCommitRow = async (row: any) => {
  if (!row?.user_id || !row?.task_id) return
  loadingStaleReservations.value = true
  try {
    await quotaAdminApi.forceCommitReservation({ user_id: String(row.user_id), task_id: String(row.task_id) })
    ElMessage.success('已确认')
    await loadUsageLogs()
    await loadStaleReservations()
  } catch (e: any) {
    ElMessage.error(e?.message || '确认失败')
  } finally {
    loadingStaleReservations.value = false
  }
}

const forceReleaseRow = async (row: any) => {
  if (!row?.user_id || !row?.task_id) return
  loadingStaleReservations.value = true
  try {
    await quotaAdminApi.forceReleaseReservation({ user_id: String(row.user_id), task_id: String(row.task_id) })
    ElMessage.success('已释放')
    await loadUsageLogs()
    await loadStaleReservations()
  } catch (e: any) {
    ElMessage.error(e?.message || '释放失败')
  } finally {
    loadingStaleReservations.value = false
  }
}

const prefillTask = (row: any) => {
  repairTaskId.value = String(row?.task_id || '')
  if (row?.user_id) {
    selectedUserId.value = String(row.user_id)
  }
  reservationDetail.value = null
}

const loadActiveSubscription = async () => {
  if (!selectedUserId.value) return
  loadingSub.value = true
  activeSubscription.value = null
  try {
    const res = await subscriptionApi.adminGetActiveSubscription(selectedUserId.value)
    if (res.success) {
      activeSubscription.value = (res.data?.subscription || null) as SubscriptionDoc | null
    } else {
      ElMessage.error(res.message || '获取订阅失败')
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '获取订阅失败')
  } finally {
    loadingSub.value = false
  }
}

const loadSubscriptionHistory = async () => {
  if (!selectedUserId.value) return
  loadingHistory.value = true
  subscriptions.value = []
  try {
    const res = await subscriptionApi.adminListSubscriptions(selectedUserId.value, 200)
    if (res.success) {
      subscriptions.value = (res.data?.subscriptions || []) as SubscriptionDoc[]
    } else {
      ElMessage.error(res.message || '获取订阅历史失败')
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '获取订阅历史失败')
  } finally {
    loadingHistory.value = false
  }
}

const handleUserChange = async () => {
  reservationDetail.value = null
  repairTaskId.value = ''
  activePanels.value = ['subscriptions', 'grant']
  await loadActiveSubscription()
  await loadSubscriptionHistory()
  await loadUsageLogs()
  await loadStaleReservations()
}

const loadUsageLogs = async () => {
  if (!selectedUserId.value) {
    usageLogs.value = []
    return
  }
  loadingUsageLogs.value = true
  try {
    const res: any = await quotaAdminApi.listQuotaUsageLogs({
      user_id: selectedUserId.value,
      limit: usageLogsLimit.value
    })
    usageLogs.value = res?.data?.records || []
  } catch (e: any) {
    usageLogs.value = []
    ElMessage.error(e?.message || '加载额度流水失败')
  } finally {
    loadingUsageLogs.value = false
  }
}

const editDialogVisible = ref(false)
const editSubmitting = ref(false)
const editForm = ref({
  ends_at: null as any,
  quota_total: 0,
  quota_remaining: 0,
  status: 'active',
  markets_allowed: [] as string[],
  models_allowed: [] as string[]
})

const openEditDialog = () => {
  if (!activeSubscription.value) return
  const sub: any = activeSubscription.value
  editForm.value = {
    ends_at: sub.ends_at ? new Date(sub.ends_at) : null,
    quota_total: Number(sub.quota_total ?? 0),
    quota_remaining: Number(sub.quota_remaining ?? 0),
    status: String(sub.status || 'active'),
    markets_allowed: Array.isArray(sub.markets_allowed) ? [...sub.markets_allowed] : [],
    models_allowed: Array.isArray(sub.models_allowed)
      ? sub.models_allowed.map((m: any) => modelKey(String(m.provider || ''), String(m.model_name || '')))
      : []
  }
  editDialogVisible.value = true
}

const submitEdit = async () => {
  if (!activeSubscription.value) return
  const sub: any = activeSubscription.value
  const subId = sub._id
  if (!subId) {
    ElMessage.error('订阅ID缺失')
    return
  }

  editSubmitting.value = true
  try {
    const payload: any = {
      ends_at: editForm.value.ends_at ? (editForm.value.ends_at as Date).toISOString() : null,
      quota_total: editForm.value.quota_total,
      quota_remaining: editForm.value.quota_remaining,
      status: editForm.value.status,
      markets_allowed: editForm.value.markets_allowed,
      models_allowed: (editForm.value.models_allowed || [])
        .map((k: string) => parseModelKey(k))
        .filter((m: any) => !!m.provider && !!m.model_name)
    }
    const res = await subscriptionApi.adminUpdateSubscription(subId, payload)
    if (res.success) {
      ElMessage.success('订阅已更新')
      editDialogVisible.value = false
      await handleUserChange()
    } else {
      ElMessage.error(res.message || '订阅更新失败')
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '订阅更新失败')
  } finally {
    editSubmitting.value = false
  }
}

const submitGrant = async () => {
  if (!selectedUserId.value) {
    ElMessage.warning('请先选择用户')
    return
  }
  if (!form.value.plan_id) {
    ElMessage.warning('请选择套餐模板')
    return
  }
  if (!formRef.value) return

  await formRef.value.validate(async (valid: boolean) => {
    if (!valid) return

    submitting.value = true
    try {
      const payload = {
        user_id: selectedUserId.value,
        plan_id: form.value.plan_id
      }

      const res = await subscriptionApi.adminGrantSubscription(payload)
      if (res.success) {
        ElMessage.success('订阅已开通')
        await loadActiveSubscription()
        await loadSubscriptionHistory()

        highlightActiveSub.value = true
        scrollToSection('section-active-subscription')
        setTimeout(() => {
          highlightActiveSub.value = false
        }, 1200)
      } else {
        ElMessage.error(res.message || '订阅开通失败')
      }
    } catch (e: any) {
      ElMessage.error(e?.message || '订阅开通失败')
    } finally {
      submitting.value = false
    }
  })
}

onMounted(async () => {
  await loadUsers()

  await loadPlans()

  try {
    const categories = await configApi.getMarketCategories()
    marketOptions.value = (categories || []).filter((c: any) => c && c.enabled)
  } catch (e) {
    marketOptions.value = []
  }

  try {
    const models = await configApi.getLLMConfigs()
    llmOptions.value = (models || []).filter((m: any) => m && m.enabled)
  } catch (e) {
    llmOptions.value = []
  }
})
</script>

<style scoped>
.header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.collapse-title {
  display: flex;
  align-items: center;
}

.row-selected td {
  background-color: #f0f9eb !important;
}

.row-highlight td {
  background-color: #fff7e6 !important;
  transition: background-color 0.3s ease;
}

.title {
  font-size: 16px;
  font-weight: 600;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 10px;
}

.model-row {
  display: flex;
  align-items: center;
  margin-bottom: 10px;
}
</style>
