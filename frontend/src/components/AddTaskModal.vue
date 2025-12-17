<script setup lang="ts">
import { ref, computed, watch, h } from 'vue'
import { NModal, NForm, NFormItem, NInput, NSelect, NDatePicker, NButton, NSpace, NDivider, NIcon } from 'naive-ui'
import type { FormInst, FormRules } from 'naive-ui'
import type { TaskPriority } from '@/api/task'
import type { UserInfoData } from '@/api/auth'
import RichTextEditor from './RichTextEditor.vue'

const props = defineProps<{
  show: boolean
  listId: number
  members: UserInfoData[]
}>()

const emit = defineEmits<{
  'update:show': [value: boolean]
  submit: [data: {
    title: string
    description: string
    priority: TaskPriority
    due_date: string
    assignee_id: number
    participant_ids: number[]
    items: string[]
  }]
}>()

const formRef = ref<FormInst | null>(null)

// 表单数据
const formData = ref({
  title: '',
  description: '',
  priority: 'none' as TaskPriority,
  due_date: null as number | null,
  assignee_id: null as number | null,
  participant_ids: [] as number[],
})

// 子任务列表
const subTasks = ref<string[]>([])
const newSubTask = ref('')

const priorityColors: Record<TaskPriority, string> = {
  high: '#ff4d4f',
  medium: '#faad14',
  low: '#52c41a',
  none: '#d9d9d9',
}

// 优先级选项
const priorityOptions = [
  { label: '无', value: 'none' },
  { label: '低', value: 'low' },
  { label: '中', value: 'medium' },
  { label: '高', value: 'high' },
]

const renderPriorityLabel = (option: { label: string | number; value: TaskPriority }) => {
  return h('div', {
    style: {
      display: 'flex',
      alignItems: 'center',
      gap: '8px'
    }
  }, [
    h('span', {
      style: {
        width: '10px',
        height: '10px',
        borderRadius: '50%',
        display: 'inline-block',
        backgroundColor: priorityColors[option.value] || '#d9d9d9'
      }
    }),
    h('span', {
      style: {
        fontSize: '14px',
        color: '#333'
      }
    }, option.label as string)
  ])
}

// 成员选项（负责人）
const memberOptions = computed(() => 
  props.members.map(m => ({
    label: m.display_name || m.username,
    value: m.id,
  }))
)

// 参与人选项（排除已选择的负责人）
const participantMemberOptions = computed(() => 
  props.members
    .filter(m => m.id !== formData.value.assignee_id)
    .map(m => ({
      label: m.display_name || m.username,
      value: m.id,
    }))
)

// 表单验证规则
const rules: FormRules = {
  title: { required: true, message: '请输入任务标题', trigger: 'blur' },
  priority: { required: true, message: '请选择优先级', trigger: 'change' },
  due_date: { required: true, type: 'number', message: '请选择截止日期', trigger: 'change' },
  assignee_id: { required: true, type: 'number', message: '请选择负责人', trigger: 'change' },
}

// 添加子任务
function addSubTask() {
  const title = newSubTask.value.trim()
  if (title) {
    subTasks.value.push(title)
    newSubTask.value = ''
  }
}

// 删除子任务
function removeSubTask(index: number) {
  subTasks.value.splice(index, 1)
}

// 子任务输入回车
function handleSubTaskKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter') {
    e.preventDefault()
    addSubTask()
  }
}

// 提交表单
async function handleSubmit() {
  try {
    await formRef.value?.validate()
    
    emit('submit', {
      title: formData.value.title,
      description: formData.value.description,
      priority: formData.value.priority,
      due_date: formData.value.due_date ? new Date(formData.value.due_date).toISOString() : '',
      assignee_id: formData.value.assignee_id!,
      participant_ids: formData.value.participant_ids,
      items: subTasks.value,
    })
  } catch {
    // 验证失败
  }
}

// 关闭弹窗
function handleClose() {
  emit('update:show', false)
}

// 重置表单
watch(() => props.show, (val) => {
  if (val) {
    formData.value = {
      title: '',
      description: '',
      priority: 'none',
      due_date: null,
      assignee_id: null,
      participant_ids: [],
    }
    subTasks.value = []
    newSubTask.value = ''
  }
})

// 当负责人改变时，从参与人列表中移除
watch(() => formData.value.assignee_id, (newAssigneeId) => {
  if (newAssigneeId !== null) {
    formData.value.participant_ids = formData.value.participant_ids.filter(id => id !== newAssigneeId)
  }
})
</script>

<template>
  <NModal
    :show="show"
    preset="card"
    title="添加任务"
    style="width: 810px;"
    :mask-closable="false"
    draggable
    @update:show="handleClose"
  >
    <NForm ref="formRef" :model="formData" :rules="rules" label-placement="left" label-width="80">
      <NFormItem label="标题" path="title">
        <NInput v-model:value="formData.title" placeholder="输入任务标题" />
      </NFormItem>
      
      <NFormItem label="优先级" path="priority">
        <NSelect
          v-model:value="formData.priority"
          :options="priorityOptions"
          :render-label="renderPriorityLabel"
        />
      </NFormItem>
      
      <NFormItem label="截止日期" path="due_date">
        <NDatePicker 
          v-model:value="formData.due_date" 
          type="datetime" 
          style="width: 100%;" 
          placeholder="选择截止日期"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
        />
      </NFormItem>
      
      <NFormItem label="负责人" path="assignee_id">
        <NSelect v-model:value="formData.assignee_id" :options="memberOptions" placeholder="选择负责人" />
      </NFormItem>
      
      <NFormItem label="参与人">
        <NSelect 
          v-model:value="formData.participant_ids" 
          :options="participantMemberOptions" 
          multiple 
          placeholder="选择参与人（可选）" 
        />
      </NFormItem>
      
      <NFormItem label="描述">
        <RichTextEditor
          v-model="formData.description"
          placeholder="任务描述（可选）"
        />
      </NFormItem>
      
      <NDivider>子任务</NDivider>
      
      <!-- 已添加的子任务 -->
      <div v-for="(item, index) in subTasks" :key="index" class="sub-task-item">
        <span class="sub-task-title">{{ item }}</span>
        <NButton text size="small" type="error" @click="removeSubTask(index)">
          <NIcon size="16">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
              <path fill="currentColor" d="M19 6.41L17.59 5L12 10.59L6.41 5L5 6.41L10.59 12L5 17.59L6.41 19L12 13.41L17.59 19L19 17.59L13.41 12L19 6.41z"/>
            </svg>
          </NIcon>
        </NButton>
      </div>
      
      <!-- 添加子任务输入框 -->
      <div class="add-sub-task">
        <NInput 
          v-model:value="newSubTask" 
          placeholder="输入子任务标题，回车添加" 
          @keydown="handleSubTaskKeydown"
        />
        <NButton type="primary" secondary size="small" @click="addSubTask">添加</NButton>
      </div>
    </NForm>
    
    <template #footer>
      <NSpace justify="end">
        <NButton @click="handleClose">取消</NButton>
        <NButton type="primary" @click="handleSubmit">创建</NButton>
      </NSpace>
    </template>
  </NModal>
</template>

<style scoped>
.sub-task-item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  padding: 8px 12px;
  background: #f5f5f5;
  border-radius: 4px;
  margin-bottom: 8px;
}

.sub-task-title {
  flex: 1;
  min-width: 0;
  color: #333;
  word-break: break-word;
}

.add-sub-task {
  display: flex;
  gap: 8px;
}
</style>

