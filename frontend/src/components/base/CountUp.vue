<template>
  <span ref="countUpRef" class="count-up">
    {{ displayValue }}
  </span>
</template>

<script setup lang="ts">
import { ref, watch, onMounted, computed } from 'vue'

/**
 * 数字滚动动画组件
 * 支持数字滚动动画、千分位格式化、小数位控制
 */

interface Props {
  /** 结束值 */
  endValue: number
  /** 开始值 */
  startValue?: number
  /** 动画持续时间（毫秒） */
  duration?: number
  /** 小数位数 */
  decimals?: number
  /** 是否使用千分位分隔符 */
  useGrouping?: boolean
  /** 千分位分隔符 */
  separator?: string
  /** 小数点符号 */
  decimal?: string
  /** 前缀 */
  prefix?: string
  /** 后缀 */
  suffix?: string
  /** 是否自动播放 */
  autoplay?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  startValue: 0,
  duration: 2000,
  decimals: 0,
  useGrouping: true,
  separator: ',',
  decimal: '.',
  prefix: '',
  suffix: '',
  autoplay: true
})

const emit = defineEmits<{
  complete: []
}>()

const countUpRef = ref<HTMLElement>()
const currentValue = ref(props.startValue)
const isAnimating = ref(false)

// 格式化数字
const formatNumber = (value: number): string => {
  let result = value.toFixed(props.decimals)
  
  // 替换小数点
  if (props.decimal !== '.') {
    result = result.replace('.', props.decimal)
  }
  
  // 添加千分位分隔符
  if (props.useGrouping) {
    const parts = result.split(props.decimal)
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, props.separator)
    result = parts.join(props.decimal)
  }
  
  return `${props.prefix}${result}${props.suffix}`
}

// 显示值
const displayValue = computed(() => formatNumber(currentValue.value))

// 执行动画
const animate = () => {
  if (isAnimating.value) return
  
  isAnimating.value = true
  const startTime = Date.now()
  const startValue = currentValue.value
  const endValue = props.endValue
  const duration = props.duration
  
  const step = () => {
    const now = Date.now()
    const progress = Math.min((now - startTime) / duration, 1)
    
    // 使用缓动函数（easeOutExpo）
    const easeProgress = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress)
    
    currentValue.value = startValue + (endValue - startValue) * easeProgress
    
    if (progress < 1) {
      requestAnimationFrame(step)
    } else {
      currentValue.value = endValue
      isAnimating.value = false
      emit('complete')
    }
  }
  
  requestAnimationFrame(step)
}

// 重置
const reset = () => {
  currentValue.value = props.startValue
  isAnimating.value = false
}

// 开始动画
const start = () => {
  reset()
  animate()
}

// 监听结束值变化 - 修复：添加 immediate 和更好的条件判断
watch(() => props.endValue, (newValue, oldValue) => {
  // 只有当值真正变化时才触发动画
  if (newValue !== oldValue && newValue !== currentValue.value) {
    if (props.autoplay) {
      // 如果当前值是初始值（0），直接从 0 开始动画
      if (currentValue.value === props.startValue) {
        animate()
      } else {
        // 否则先重置再动画
        currentValue.value = props.startValue
        setTimeout(() => animate(), 50)
      }
    }
  }
})

// 自动播放 - 只在 endValue 不为 0 时播放
onMounted(() => {
  if (props.autoplay && props.endValue !== props.startValue) {
    // 延迟一点点，确保组件完全挂载
    setTimeout(() => animate(), 100)
  }
})

// 暴露方法
defineExpose({
  start,
  reset
})
</script>

<style scoped lang="scss">
.count-up {
  display: inline-block;
  font-variant-numeric: tabular-nums;
  font-feature-settings: 'tnum';
}
</style>
