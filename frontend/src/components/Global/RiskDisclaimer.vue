<template>
  <div class="risk-disclaimer">
    <button
      class="risk-disclaimer__bar"
      type="button"
      @click="expanded = !expanded"
      :aria-expanded="expanded"
    >
      <div class="risk-disclaimer__bar-left">
        <el-icon class="risk-disclaimer__icon"><WarningFilled /></el-icon>
        <span class="risk-disclaimer__title">重要风险提示与免责声明</span>
      </div>
      <span class="risk-disclaimer__action">{{ expanded ? '点击收起' : '点击展开' }}</span>
    </button>

    <div class="risk-disclaimer__body" v-show="expanded">
      <ul>
        <li><strong>工具性质：</strong>本系统为交易分析辅助工具，使用AI技术对公开市场数据进行分析，不具备证券投资咨询资质。</li>
        <li><strong>非投资建议：</strong>所有分析结果、评分、建议仅为技术分析参考，不构成任何买卖建议或投资决策依据。</li>
        <li><strong>数据局限性：</strong>分析基于历史数据和公开信息，可能存在延迟、不完整或不准确的情况，无法预测未来市场走势。</li>
        <li><strong>投资风险：</strong>股票投资存在市场风险、流动性风险、政策风险等多种风险，可能导致本金损失。</li>
        <li><strong>独立决策：</strong>投资者应基于自身风险承受能力、投资目标和财务状况独立做出投资决策。</li>
        <li><strong>专业咨询：</strong>重大投资决策建议咨询具有合法资质的专业投资顾问或金融机构。</li>
        <li><strong>责任声明：</strong>使用本工具产生的任何投资决策及其后果由投资者自行承担，本系统不承担任何责任。</li>
      </ul>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { WarningFilled } from '@element-plus/icons-vue'

const expanded = ref(false)
</script>

<style scoped lang="scss">
.risk-disclaimer {
  margin-bottom: 24px;
  animation: fadeInDown 0.5s ease-out;
}

.risk-disclaimer__bar {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid rgba(239, 68, 68, 0.55);
  background: linear-gradient(135deg, rgba(239, 68, 68, 0.18), rgba(239, 68, 68, 0.06));
  color: var(--el-text-color-primary);
  cursor: pointer;
  text-align: left;
  user-select: none;
  box-shadow: 0 6px 16px rgba(239, 68, 68, 0.12);
}

.risk-disclaimer__bar:active {
  transform: translateY(1px);
}

.risk-disclaimer__bar-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.risk-disclaimer__icon {
  font-size: 18px;
  color: #ef4444;
  flex: 0 0 auto;
}

.risk-disclaimer__title {
  font-size: 14px;
  font-weight: 800;
  color: #ef4444;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.risk-disclaimer__action {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  flex: 0 0 auto;
}

.risk-disclaimer__body {
  margin-top: 10px;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid var(--el-border-color-lighter);
  background: rgba(0, 0, 0, 0.02);
  color: var(--el-text-color-regular);
}

.risk-disclaimer__body ul {
  margin: 0;
  padding-left: 18px;
  line-height: 1.75;
  font-size: 13px;
}

.risk-disclaimer__body strong {
  color: var(--el-text-color-primary);
}
</style>
