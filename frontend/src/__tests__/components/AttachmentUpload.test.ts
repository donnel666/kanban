/**
 * AttachmentUpload组件测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, VueWrapper } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import AttachmentUpload from '@/components/AttachmentUpload.vue'

// 模拟API
vi.mock('@/api/task', () => ({
  uploadCommentAttachment: vi.fn().mockResolvedValue({
    data: {
      data: {
        id: 1,
        comment_id: 1,
        filename: 'test.png',
        content_type: 'image/png',
        size: 1024,
        created_at: '2024-01-01T00:00:00Z',
      },
    },
  }),
  getAttachmentSignedUrl: vi.fn((id: number) => Promise.resolve({
    data: { data: { url: `/api/attachments/${id}?token=test`, expires_at: Date.now() / 1000 + 3600 } }
  })),
  getTaskImageSignedUrl: vi.fn((id: number) => Promise.resolve({
    data: { data: { url: `/api/task-images/${id}?token=test`, expires_at: Date.now() / 1000 + 3600 } }
  })),
  deleteAttachment: vi.fn().mockResolvedValue({}),
}))

// 模拟naive-ui组件
vi.mock('naive-ui', () => ({
  NUpload: { template: '<div class="n-upload"><slot /></div>' },
  NButton: { template: '<button @click="$emit(\'click\')"><slot /></button>' },
  NIcon: { template: '<span><slot /></span>' },
  NSpace: { template: '<div><slot /></div>' },
  NImage: { template: '<img />' },
  NTooltip: { template: '<div><slot name="trigger" /><slot /></div>' },
  useMessage: () => ({
    success: vi.fn(),
    error: vi.fn(),
  }),
}))

describe('AttachmentUpload', () => {
  let wrapper: VueWrapper<any>
  const mockAttachments = [
    {
      id: 1,
      comment_id: 1,
      filename: 'test.png',
      content_type: 'image/png',
      size: 1024,
      created_at: '2024-01-01T00:00:00Z',
    },
    {
      id: 2,
      comment_id: 1,
      filename: 'document.pdf',
      content_type: 'application/pdf',
      size: 2048,
      created_at: '2024-01-01T00:00:00Z',
    },
  ]

  beforeEach(() => {
    setActivePinia(createPinia())
    wrapper = mount(AttachmentUpload, {
      props: {
        commentId: 1,
        attachments: mockAttachments,
        disabled: false,
      },
    })
  })

  it('正确渲染附件列表', () => {
    expect(wrapper.find('.attachment-upload').exists()).toBe(true)
    expect(wrapper.findAll('.attachment-item').length).toBe(2)
  })

  it('图片附件显示预览', () => {
    const attachmentItems = wrapper.findAll('.attachment-item')
    // 第一个是图片
    expect(attachmentItems[0].find('.attachment-preview').exists()).toBe(true)
  })

  it('非图片附件显示文件图标', () => {
    const attachmentItems = wrapper.findAll('.attachment-item')
    // 第二个是PDF
    expect(attachmentItems[1].find('.attachment-file').exists()).toBe(true)
    expect(attachmentItems[1].find('.file-icon').exists()).toBe(true)
  })

  it('显示上传按钮', () => {
    expect(wrapper.find('.upload-area').exists()).toBe(true)
    expect(wrapper.text()).toContain('添加附件')
  })

  it('禁用状态下隐藏上传按钮和删除按钮', async () => {
    await wrapper.setProps({ disabled: true })
    expect(wrapper.find('.upload-area').exists()).toBe(false)
  })

  it('格式化文件大小正确', () => {
    // 1024 bytes = 1.0 KB
    expect(wrapper.text()).toContain('1.0 KB')
    // 2048 bytes = 2.0 KB
    expect(wrapper.text()).toContain('2.0 KB')
  })

  it('显示文件名', () => {
    expect(wrapper.text()).toContain('test.png')
    expect(wrapper.text()).toContain('document.pdf')
  })

  it('空附件列表不显示附件区域', async () => {
    await wrapper.setProps({ attachments: [] })
    expect(wrapper.findAll('.attachment-item').length).toBe(0)
  })
})
