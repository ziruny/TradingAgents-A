import { ApiClient } from './request'

export type AllowedModelRef = {
  provider: string
  model_name: string
}

export type AdminGrantSubscriptionRequest = {
  user_id: string
  plan_id?: string
  plan_code?: string
  plan_name?: string
  is_trial?: boolean
  duration_days?: number
  starts_at?: string
  ends_at?: string
  markets_allowed?: string[]
  models_allowed?: AllowedModelRef[]
  quota_total?: number
}

export type SubscriptionDoc = {
  _id?: string
  user_id: string
  plan_id?: string | null
  plan_snapshot?: any
  plan_code: string
  plan_name: string
  is_trial: boolean
  starts_at: string
  ends_at?: string | null
  markets_allowed: string[]
  models_allowed: AllowedModelRef[]
  quota_total: number
  quota_remaining: number
  status: string
  created_at?: string
  updated_at?: string
}

export const subscriptionApi = {
  getMySubscription: () => ApiClient.get<any>('/api/subscription/me'),

  adminGetActiveSubscription: (userId: string) =>
    ApiClient.get<{ subscription: SubscriptionDoc | null }>('/api/admin/subscriptions/active', {
      user_id: userId
    }),

  adminGrantSubscription: (data: AdminGrantSubscriptionRequest) =>
    ApiClient.post<SubscriptionDoc>('/api/admin/subscriptions', data)

  ,

  adminListSubscriptions: (userId: string, limit: number = 200) =>
    ApiClient.get<{ subscriptions: SubscriptionDoc[] }>('/api/admin/subscriptions/list', {
      user_id: userId,
      limit
    })

  ,

  adminUpdateSubscription: (subscriptionId: string, data: Partial<SubscriptionDoc>) =>
    ApiClient.patch<SubscriptionDoc>(`/api/admin/subscriptions/${subscriptionId}`, data)
}
