<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { zhCN, dateZhCN } from 'naive-ui'
import DefaultLayout from '@/layouts/DefaultLayout.vue'

const route = useRoute()

// 登录页和激活页不使用默认布局
const showLayout = computed(() => route.name !== 'Login' && route.name !== 'Activate')
</script>

<template>
  <n-config-provider :locale="zhCN" :date-locale="dateZhCN">
    <n-message-provider>
      <n-dialog-provider>
        <DefaultLayout v-if="showLayout">
          <router-view v-slot="{ Component }">
            <keep-alive :include="['BoardsView', 'TeamsView']">
              <component :is="Component" />
            </keep-alive>
          </router-view>
        </DefaultLayout>
        <router-view v-else />
      </n-dialog-provider>
    </n-message-provider>
  </n-config-provider>
</template>
