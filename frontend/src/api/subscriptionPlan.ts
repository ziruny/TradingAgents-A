import { ApiClient } from './request'

export type BillingType = 'per_use' | 'monthly_quota' | 'monthly_unlimited'

export type SubscriptionPlanDoc = {
  _id?: string
  plan_code: string
  plan_name: string
  billing_type: BillingType
  price_cents?: number | null
  currency?: string | null
  duration_days?: number | null
  quota_total?: number | null
  markets_allowed: string[]
  models_allowed: Array<{ provider: string; model_name: string }>
  enabled: boolean
  deleted_at?: string | null
  created_at?: string
  updated_at?: string
}

export type SubscriptionPlanCreateRequest = {
  plan_code: string
  plan_name: string
  billing_type: BillingType
  price_cents?: number | null
  currency?: string | null
  duration_days?: number | null
  quota_total?: number | null
  markets_allowed?: string[]
  models_allowed?: Array<{ provider: string; model_name: string }>
  enabled?: boolean
}

export type SubscriptionPlanUpdateRequest = Partial<Omit<SubscriptionPlanCreateRequest, 'plan_code'>>

export const subscriptionPlanApi = {
  adminListPlans: (params?: { enabled_only?: boolean; include_deleted?: boolean; limit?: number }) =>
    ApiClient.get<{ plans: SubscriptionPlanDoc[] }>(
      '/api/admin/subscription-plans',
      params || {}
    ),

  adminCreatePlan: (payload: SubscriptionPlanCreateRequest) =>
    ApiClient.post<SubscriptionPlanDoc>('/api/admin/subscription-plans', payload),

  adminUpdatePlan: (planId: string, payload: SubscriptionPlanUpdateRequest) =>
    ApiClient.patch<SubscriptionPlanDoc>(`/api/admin/subscription-plans/${planId}`, payload),

  adminDeletePlan: (planId: string, params?: { hard?: boolean }) =>
    ApiClient.delete<{ deleted: boolean; hard?: boolean }>(`/api/admin/subscription-plans/${planId}`, {
      params: params || {}
    }),

  adminRestorePlan: (planId: string) =>
    ApiClient.post<{ restored: boolean }>(`/api/admin/subscription-plans/${planId}/restore`, {})
}
