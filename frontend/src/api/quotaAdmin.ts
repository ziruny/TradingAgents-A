import { ApiClient } from './request'

export type QuotaUsageLogRecord = {
  id: string
  user_id: string
  task_id: string
  subscription_id: string
  action: string
  amount: number
  status_before: string
  status_after: string
  reason: string
  created_at: string | null
}

export type QuotaReservationRecord = {
  id: string
  user_id: string
  task_id: string
  subscription_id: string
  amount: number
  status: string
  created_at: string | null
  updated_at: string | null
  expires_at: string | null
}

export const quotaAdminApi = {
  listQuotaUsageLogs: (params: {
    user_id: string
    limit?: number
    task_id?: string
    subscription_id?: string
  }) =>
    ApiClient.get<{ records: QuotaUsageLogRecord[]; total: number }>(
      '/api/system/quota/usage-logs',
      params
    ),

  recoverExpiredReservations: (params?: { limit?: number }) =>
    ApiClient.post<{ recovered: number; checked_limit: number }>(
      '/api/system/quota/recover-expired',
      undefined,
      { params: params || {} }
    ),

  getReservationDetail: (params: { user_id: string; task_id: string }) =>
    ApiClient.get<{ reservation: QuotaReservationRecord | null }>(
      '/api/system/quota/reservations/detail',
      params
    ),

  listStaleReservations: (params?: { min_age_minutes?: number; limit?: number }) =>
    ApiClient.get<{ records: QuotaReservationRecord[]; total: number }>(
      '/api/system/quota/reservations/stale',
      params || {}
    ),

  forceCommitReservation: (params: { user_id: string; task_id: string }) =>
    ApiClient.post<{ reservation: QuotaReservationRecord | null }>(
      '/api/system/quota/reservations/force-commit',
      undefined,
      { params }
    ),

  forceReleaseReservation: (params: { user_id: string; task_id: string }) =>
    ApiClient.post<{ reservation: QuotaReservationRecord | null }>(
      '/api/system/quota/reservations/force-release',
      undefined,
      { params }
    )
}
