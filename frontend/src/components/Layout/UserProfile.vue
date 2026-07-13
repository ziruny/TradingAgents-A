<template>
  <div class="user-profile" :class="{ collapsed: appStore.sidebarCollapsed }">
    <el-dropdown trigger="click" @command="handleCommand">
      <div class="profile-info">
        <el-avatar :size="32" :src="userAvatar">
          <el-icon><User /></el-icon>
        </el-avatar>
        <div v-if="!appStore.sidebarCollapsed" class="user-info">
          <div class="username">{{ userDisplayName }}</div>
          <div class="user-role">{{ userRole }}</div>
        </div>
      </div>
      
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item command="settings">
            <el-icon><Setting /></el-icon>
            设置
          </el-dropdown-item>
          <el-dropdown-item divided command="logout">
            <el-icon><SwitchButton /></el-icon>
            退出登录
          </el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'
import { User, Setting, SwitchButton } from '@element-plus/icons-vue'

const router = useRouter()
const appStore = useAppStore()
const authStore = useAuthStore()

// 用户头像：优先使用用户设置的头像，否则返回 undefined 使用 el-avatar 的默认图标
const userAvatar = computed(() => authStore.user?.avatar || undefined)
const userDisplayName = computed(() => authStore.user?.username || '未登录')
const userRole = computed(() => {
  if (!authStore.user) return '未登录'
  return '用户'
})

const handleCommand = async (command: string) => {
  switch (command) {
    case 'settings':
      router.push('/settings')
      break
    case 'logout':
      await authStore.logout()
      ElMessage.success('已退出登录')
      router.push('/login')
      break
  }
}
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.user-profile {
  padding: 12px 8px;

  &.collapsed {
    padding: 8px;
    text-align: center;
  }

  .profile-info {
    @include clay-base($clay-radius-base);
    display: flex;
    align-items: center;
    gap: 12px;
    cursor: pointer;
    padding: 10px;
    background: transparent;

    &:hover {
      @include clay-raised('sm', $clay-radius-base);
    }
    
    &:active {
      @include clay-inset('sm', $clay-radius-base);
      transform: translateY(1px);
    }

    :deep(.el-avatar) {
      @include clay-raised('sm', 50%);
      border: 2px solid $clay-bg-light-elevated;
      
      html.dark & {
        border-color: $clay-bg-dark-elevated;
      }
    }

    .user-info {
      flex: 1;
      min-width: 0;

      .username {
        font-size: 14px;
        font-weight: 600;
        color: $clay-text-primary-light;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        margin-bottom: 2px;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
      }

      .user-role {
        font-size: 12px;
        color: $clay-text-tertiary-light;
        
        html.dark & {
          color: $clay-text-tertiary-dark;
        }
      }
    }
  }
  
  // 下拉菜单样式
  :deep(.el-dropdown-menu) {
    @include clay-card(8px, $clay-radius-lg);
    border: none;
    
    .el-dropdown-menu__item {
      @include clay-base($clay-radius-base);
      margin: 4px 8px;
      padding: 10px 12px;
      color: $clay-text-secondary-light;
      
      html.dark & {
        color: $clay-text-secondary-dark;
      }
      
      &:hover {
        @include clay-raised('sm', $clay-radius-base);
        background: transparent;
        color: $clay-text-primary-light;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
      }
      
      .el-icon {
        margin-right: 8px;
      }
    }
  }
}
</style>
