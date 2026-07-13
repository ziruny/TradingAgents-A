<template>
  <el-breadcrumb separator="/" class="breadcrumb">
    <el-breadcrumb-item
      v-for="item in breadcrumbList"
      :key="item.path"
      :to="item.path"
    >
      {{ item.title }}
    </el-breadcrumb-item>
  </el-breadcrumb>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()

const breadcrumbList = computed(() => {
  const matched = route.matched.filter(item => item.meta && item.meta.title)
  
  const breadcrumbs = matched.map(item => ({
    path: item.path,
    title: item.meta.title as string
  }))

  return breadcrumbs
})
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.breadcrumb {
  font-size: 14px;
  display: flex;
  align-items: center;
  min-width: 0;

  :deep(.el-breadcrumb__item) {
    min-width: 0;
  }

  :deep(.el-breadcrumb__inner) {
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: $clay-text-secondary-light;
    transition: $clay-transition-fast;
    
    html.dark & {
      color: $clay-text-secondary-dark;
    }
  }

  :deep(.el-breadcrumb__inner.is-link:hover) {
    color: $clay-primary;
  }

  :deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) {
    color: $clay-text-primary-light;
    font-weight: 600;
    
    html.dark & {
      color: $clay-text-primary-dark;
    }
  }

  :deep(.el-breadcrumb__separator) {
    color: $clay-text-tertiary-light;
    opacity: 0.6;
    
    html.dark & {
      color: $clay-text-tertiary-dark;
    }
  }
}
</style>
