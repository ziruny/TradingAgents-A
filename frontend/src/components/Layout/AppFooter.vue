<template>
  <div class="app-footer">
    <div class="footer-content">
      <div class="copyright">
        <span>© 2026 智投罗盘</span>
      </div>
      <div class="disclaimer-text">
        平台中的所有分析结果、评分、参考意见均由 AI 基于历史数据自动生成，仅供学习、娱乐及技术交流使用，不构成任何投资建议或决策依据。
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
// Footer组件逻辑
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.app-footer {
  .footer-content {
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    gap: 8px;
    padding: 16px 20px;
    text-align: center;
  }

  .copyright {
    color: $clay-text-secondary-light;
    font-size: 14px;
    font-weight: 500;
    
    html.dark & {
      color: $clay-text-secondary-dark;
    }
  }

  .rights {
    margin-left: 4px;
    opacity: 0.8;
  }

  .disclaimer-text {
    color: $clay-text-tertiary-light;
    font-size: 12px;
    line-height: 1.7;
    max-width: 1100px;
    opacity: 0.9;
    
    html.dark & {
      color: $clay-text-tertiary-dark;
    }
  }
}
</style>

