<template>
  <div
    :class="[
      'glow-input',
      {
        'glow-input--focused': isFocused,
        'glow-input--disabled': disabled,
        'glow-input--error': error
      }
    ]"
  >
    <!-- 标签 -->
    <label v-if="label" class="glow-input__label">
      {{ label }}
      <span v-if="required" class="glow-input__required">*</span>
    </label>
    
    <!-- 输入框容器 -->
    <div class="glow-input__wrapper">
      <!-- 前置图标 -->
      <span v-if="prefixIcon" class="glow-input__icon glow-input__icon--prefix">
        <component :is="prefixIcon" />
      </span>
      
      <!-- 输入框 -->
      <input
        v-if="type !== 'textarea'"
        ref="inputRef"
        :type="showPassword ? 'text' : type"
        :value="modelValue"
        :placeholder="placeholder"
        :disabled="disabled"
        :readonly="readonly"
        :maxlength="maxlength"
        class="glow-input__input"
        @input="handleInput"
        @focus="handleFocus"
        @blur="handleBlur"
        @keyup.enter="handleEnter"
      />
      
      <!-- 文本域 -->
      <textarea
        v-else
        ref="textareaRef"
        :value="modelValue"
        :placeholder="placeholder"
        :disabled="disabled"
        :readonly="readonly"
        :maxlength="maxlength"
        :rows="rows"
        class="glow-input__textarea"
        @input="handleInput"
        @focus="handleFocus"
        @blur="handleBlur"
      />
      
      <!-- 清除按钮 -->
      <button
        v-if="clearable && modelValue && !disabled"
        class="glow-input__clear"
        @click="handleClear"
      >
        <el-icon><CircleClose /></el-icon>
      </button>
      
      <!-- 密码显示/隐藏按钮 -->
      <button
        v-if="type === 'password' && showPasswordToggle"
        class="glow-input__password-toggle"
        @click="togglePassword"
      >
        <el-icon>
          <View v-if="!showPassword" />
          <Hide v-else />
        </el-icon>
      </button>
      
      <!-- 后置图标 -->
      <span v-if="suffixIcon" class="glow-input__icon glow-input__icon--suffix">
        <component :is="suffixIcon" />
      </span>
      
      <!-- 发光效果层 -->
      <span class="glow-input__glow"></span>
    </div>
    
    <!-- 错误提示 -->
    <div v-if="error" class="glow-input__error-message">
      {{ errorMessage }}
    </div>
    
    <!-- 字数统计 -->
    <div v-if="showCount && maxlength" class="glow-input__count">
      {{ (modelValue?.length || 0) }} / {{ maxlength }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, Component } from 'vue'
import { CircleClose, View, Hide } from '@element-plus/icons-vue'

/**
 * 发光输入框组件
 * 支持底部边框样式、聚焦发光效果、清除按钮、密码显示/隐藏
 */

interface Props {
  /** 输入框值 */
  modelValue?: string | number
  /** 输入框类型 */
  type?: 'text' | 'password' | 'number' | 'email' | 'tel' | 'url' | 'textarea'
  /** 标签 */
  label?: string
  /** 占位符 */
  placeholder?: string
  /** 是否必填 */
  required?: boolean
  /** 是否禁用 */
  disabled?: boolean
  /** 是否只读 */
  readonly?: boolean
  /** 是否可清除 */
  clearable?: boolean
  /** 是否显示密码切换按钮 */
  showPasswordToggle?: boolean
  /** 是否显示字数统计 */
  showCount?: boolean
  /** 最大长度 */
  maxlength?: number
  /** 文本域行数 */
  rows?: number
  /** 前置图标 */
  prefixIcon?: Component
  /** 后置图标 */
  suffixIcon?: Component
  /** 是否错误状态 */
  error?: boolean
  /** 错误提示信息 */
  errorMessage?: string
}

const props = withDefaults(defineProps<Props>(), {
  type: 'text',
  required: false,
  disabled: false,
  readonly: false,
  clearable: false,
  showPasswordToggle: true,
  showCount: false,
  rows: 3,
  error: false
})

const emit = defineEmits<{
  'update:modelValue': [value: string | number]
  focus: [event: FocusEvent]
  blur: [event: FocusEvent]
  enter: [event: KeyboardEvent]
  clear: []
}>()

const inputRef = ref<HTMLInputElement>()
const textareaRef = ref<HTMLTextAreaElement>()
const isFocused = ref(false)
const showPassword = ref(false)

const handleInput = (event: Event) => {
  const target = event.target as HTMLInputElement | HTMLTextAreaElement
  emit('update:modelValue', target.value)
}

const handleFocus = (event: FocusEvent) => {
  isFocused.value = true
  emit('focus', event)
}

const handleBlur = (event: FocusEvent) => {
  isFocused.value = false
  emit('blur', event)
}

const handleEnter = (event: KeyboardEvent) => {
  emit('enter', event)
}

const handleClear = () => {
  emit('update:modelValue', '')
  emit('clear')
  // 聚焦输入框
  if (props.type === 'textarea') {
    textareaRef.value?.focus()
  } else {
    inputRef.value?.focus()
  }
}

const togglePassword = () => {
  showPassword.value = !showPassword.value
}

// 暴露方法
defineExpose({
  focus: () => {
    if (props.type === 'textarea') {
      textareaRef.value?.focus()
    } else {
      inputRef.value?.focus()
    }
  },
  blur: () => {
    if (props.type === 'textarea') {
      textareaRef.value?.blur()
    } else {
      inputRef.value?.blur()
    }
  }
})
</script>

<style scoped lang="scss">
@import '@/styles/variables/index.scss';
@import '@/styles/mixins/responsive';

.glow-input {
  display: flex;
  flex-direction: column;
  gap: $spacing-2;
  
  // ============================================
  // 标签
  // ============================================
  
  &__label {
    font-size: $font-size-sm;
    font-weight: $font-weight-medium;
    color: var(--text-primary);
  }
  
  &__required {
    color: var(--color-danger);
    margin-left: $spacing-1;
  }
  
  // ============================================
  // 输入框容器
  // ============================================
  
  &__wrapper {
    position: relative;
    display: flex;
    align-items: center;
    gap: $spacing-2;
    padding: $spacing-3 $spacing-4;
    background: var(--bg-input);
    border: 1px solid var(--border-color);
    border-radius: $radius-lg;
    transition: all $duration-base $ease-in-out;
    
    // 发光效果层
    &::after {
      content: '';
      position: absolute;
      inset: -2px;
      border-radius: inherit;
      background: $gradient-primary;
      opacity: 0;
      z-index: -1;
      transition: opacity $duration-base $ease-in-out;
    }
  }
  
  // ============================================
  // 输入框
  // ============================================
  
  &__input,
  &__textarea {
    flex: 1;
    width: 100%;
    padding: 0;
    border: none;
    background: transparent;
    color: var(--text-primary);
    font-family: $font-family-base;
    font-size: $font-size-base;
    line-height: $line-height-normal;
    outline: none;
    
    &::placeholder {
      color: var(--text-tertiary);
    }
    
    &:disabled {
      cursor: not-allowed;
      opacity: 0.6;
    }
  }
  
  &__textarea {
    resize: vertical;
    min-height: 80px;
    line-height: $line-height-relaxed;
  }
  
  // ============================================
  // 图标
  // ============================================
  
  &__icon {
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--text-secondary);
    font-size: 1.2em;
    flex-shrink: 0;
  }
  
  // ============================================
  // 清除按钮
  // ============================================
  
  &__clear,
  &__password-toggle {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    padding: 0;
    border: none;
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;
    border-radius: $radius-base;
    transition: all $duration-fast $ease-in-out;
    flex-shrink: 0;
    
    &:hover {
      background: var(--bg-secondary);
      color: var(--text-primary);
    }
  }
  
  // ============================================
  // 错误提示
  // ============================================
  
  &__error-message {
    font-size: $font-size-sm;
    color: var(--color-danger);
  }
  
  // ============================================
  // 字数统计
  // ============================================
  
  &__count {
    font-size: $font-size-sm;
    color: var(--text-tertiary);
    text-align: right;
  }
  
  // ============================================
  // 状态样式
  // ============================================
  
  // 聚焦状态
  &--focused {
    .glow-input__wrapper {
      border-color: var(--color-primary);
      
      &::after {
        opacity: 0.2;
      }
    }
  }
  
  // 禁用状态
  &--disabled {
    .glow-input__wrapper {
      cursor: not-allowed;
      opacity: 0.6;
    }
  }
  
  // 错误状态
  &--error {
    .glow-input__wrapper {
      border-color: var(--color-danger);
      
      &::after {
        background: var(--color-danger);
      }
    }
  }
  
  // ============================================
  // 响应式
  // ============================================
  
  @include mobile {
    &__wrapper {
      padding: $spacing-3;
    }
    
    &__input,
    &__textarea {
      font-size: calc(#{$font-size-base} * var(--font-scale, 1));
    }
  }
}

// 简化模式：增大输入框
.simplified-mode {
  .glow-input {
    &__wrapper {
      padding: $spacing-4;
    }
    
    &__input,
    &__textarea {
      font-size: calc(#{$font-size-lg} * var(--font-scale, 1));
    }
  }
}
</style>
