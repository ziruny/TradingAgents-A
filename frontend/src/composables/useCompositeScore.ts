import { ref, computed, type Ref, watch } from 'vue'
import type { UnifiedStockProfile } from '@/types/engine'
import type { ResearchAssistantPreferences } from '@/types/auth'

const DEFAULT_WEIGHTS: Record<string, number> = { fundamental: 0.5, technical: 0.5 }
const DEFAULT_THEORY_WEIGHTS: Record<string, number> = {
  candlestick: 0.2,
  pattern: 0.2,
  volume_price: 0.2,
  market_structure: 0.15,
  fibonacci: 0.15,
  harmonic: 0.1
}

function mergeTheoryWeights(...sources: Array<Record<string, number> | null | undefined>) {
  const merged = { ...DEFAULT_THEORY_WEIGHTS }
  for (const source of sources) {
    if (!source) continue
    for (const [key, value] of Object.entries(source)) {
      if (typeof value === 'number' && Number.isFinite(value)) {
        merged[key] = value
      }
    }
  }
  return merged
}

export function useCompositeScore(
  profile: Ref<UnifiedStockProfile | null>,
  savedPreferences?: Ref<ResearchAssistantPreferences | null>
) {
  const userWeights = ref<Record<string, number>>({ ...DEFAULT_WEIGHTS })
  const theoryWeights = ref<Record<string, number>>({})

  // 舆情得分（仅展示，不参与加权）
  const sentimentScore = computed(() => profile.value?.composite?.sentiment_score ?? 0)

  const fundamentalScore = computed(() => profile.value?.composite?.fundamental_score ?? 0)

  // 二级：技术面 = Σ(理论得分 × 二级权重) / Σ二级权重
  const recalculatedTechnicalScore = computed(() => {
    const tscores = profile.value?.technical?.theory_scores
    if (!tscores || Object.keys(tscores).length === 0)
      return profile.value?.composite?.technical_score ?? 0

    const tw = theoryWeights.value
    if (Object.keys(tw).length === 0) {
      return profile.value?.composite?.technical_score ?? 0
    }

    let numerator = 0
    let denominator = 0
    for (const [tid, score] of Object.entries(tscores)) {
      const w = tw[tid] ?? 0
      numerator += score * w
      denominator += w
    }
    if (denominator <= 0) return 0
    return Math.round((numerator / denominator) * 10) / 10
  })

  // 参与加权计算的维度（fundamental + technical）
  const dimensionScores = computed(() => ({
    sentiment: sentimentScore.value,
    fundamental: fundamentalScore.value,
    technical: recalculatedTechnicalScore.value
  }))

  // 综合评分 = Σ(维度得分 × 权重) / Σ权重（仅基本面 + 技术面）
  const recalculatedScore = computed(() => {
    const scores = dimensionScores.value
    const w = userWeights.value
    let numerator = 0
    let denominator = 0
    for (const dim of ['fundamental', 'technical'] as const) {
      const weight = w[dim] ?? 0
      numerator += scores[dim] * weight
      denominator += weight
    }
    if (denominator <= 0) return 0
    return Math.round((numerator / denominator) * 10) / 10
  })

  const recalculatedRecommendation = computed(() => {
    const s = recalculatedScore.value
    if (s >= 80) return '强烈推荐'
    if (s >= 70) return '推荐'
    if (s >= 60) return '关注'
    if (s >= 50) return '观望'
    return '不推荐'
  })

  function resetWeights() {
    const p = profile.value
    const savedDimensionWeights = savedPreferences?.value?.dimension_weights
    const savedTheoryWeights = savedPreferences?.value?.theory_weights

    if (savedDimensionWeights && Object.keys(savedDimensionWeights).length > 0) {
      userWeights.value = { ...savedDimensionWeights }
    } else if (p?.composite?.weights && Object.keys(p.composite.weights).length > 0) {
      userWeights.value = { ...p.composite.weights }
    } else {
      userWeights.value = { ...DEFAULT_WEIGHTS }
    }

    theoryWeights.value = mergeTheoryWeights(
      p?.technical?.theory_weights,
      savedTheoryWeights
    )
  }

  function resetTheoryWeights() {
    const p = profile.value
    theoryWeights.value = mergeTheoryWeights(p?.technical?.theory_weights)
  }

  watch(
    () => [profile.value, savedPreferences?.value] as const,
    () => {
      resetWeights()
    },
    { immediate: true, deep: true }
  )

  return {
    userWeights,
    theoryWeights,
    sentimentScore,
    recalculatedScore,
    recalculatedTechnicalScore,
    recalculatedRecommendation,
    dimensionScores,
    resetWeights,
    resetTheoryWeights,
    defaultTheoryWeights: computed(() => mergeTheoryWeights(profile.value?.technical?.theory_weights))
  }
}
