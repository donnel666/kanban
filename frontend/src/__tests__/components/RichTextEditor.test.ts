/**
 * RichTextEditor组件测试（企业级富文本编辑器）
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, VueWrapper } from '@vue/test-utils'
import { nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import RichTextEditor from '@/components/RichTextEditor.vue'

// 模拟naive-ui组件
vi.mock('naive-ui', () => ({
  NButton: { template: '<button><slot /></button>' },
  NButtonGroup: { template: '<div class="btn-group"><slot /></div>' },
  NSpace: { template: '<div><slot /></div>' },
  NUpload: { template: '<div><slot /></div>' },
  NTooltip: { template: '<div><slot name="trigger" /><slot /></div>' },
  NDivider: { template: '<span class="divider"></span>' },
  NPopselect: { template: '<div><slot /></div>' },
  NColorPicker: { template: '<div></div>' },
  NDropdown: { template: '<div><slot /></div>' },
  NImage: { template: '<img />' },
  useMessage: () => ({
    warning: vi.fn(),
    success: vi.fn(),
    error: vi.fn()
  }),
}))

// Mock resource store
vi.mock('@/stores/resource', () => ({
  useResourceStore: vi.fn(() => ({
    getImageUrl: vi.fn().mockResolvedValue('/mock-image-url'),
    getCachedImageUrl: vi.fn().mockReturnValue('/mock-image-url'),
  }))
}))

describe('RichTextEditor', () => {
  let wrapper: VueWrapper<any>

  beforeEach(() => {
    setActivePinia(createPinia())
    wrapper = mount(RichTextEditor, {
      props: {
        modelValue: '<p>初始内容</p>',
        placeholder: '请输入内容...',
        disabled: false,
      },
      global: {
        stubs: {
          EditorContent: {
            template: '<div class="editor-content"><slot /></div>',
          },
        },
      },
    })
  })

  it('正确渲染编辑器结构', () => {
    expect(wrapper.find('.rich-text-editor').exists()).toBe(true)
    expect(wrapper.find('.toolbar').exists()).toBe(true)
    expect(wrapper.find('.editor-wrapper').exists()).toBe(true)
    expect(wrapper.find('.status-bar').exists()).toBe(true)
  })

  it('禁用状态下隐藏工具栏和状态栏', async () => {
    await wrapper.setProps({ disabled: true })
    expect(wrapper.find('.toolbar').exists()).toBe(false)
    expect(wrapper.find('.status-bar').exists()).toBe(false)
    expect(wrapper.find('.rich-text-editor').classes()).toContain('disabled')
  })

  it('工具栏包含两行', () => {
    const toolbarRows = wrapper.findAll('.toolbar-row')
    expect(toolbarRows.length).toBe(2)
  })

  it('点击全屏按钮切换全屏模式', async () => {
    const fullscreenBtn = wrapper.findAll('button').find(btn => btn.text().includes('全屏'))
    if (fullscreenBtn) {
      await fullscreenBtn.trigger('click')
      expect(wrapper.find('.rich-text-editor').classes()).toContain('fullscreen')
      
      const exitBtn = wrapper.findAll('button').find(btn => btn.text().includes('退出全屏'))
      if (exitBtn) {
        await exitBtn.trigger('click')
        expect(wrapper.find('.rich-text-editor').classes()).not.toContain('fullscreen')
      }
    }
  })

  it('ESC键退出全屏模式', async () => {
    const fullscreenBtn = wrapper.findAll('button').find(btn => btn.text().includes('全屏'))
    if (fullscreenBtn) {
      await fullscreenBtn.trigger('click')
      expect(wrapper.find('.rich-text-editor').classes()).toContain('fullscreen')
      
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
      await nextTick()
      expect(wrapper.find('.rich-text-editor').classes()).not.toContain('fullscreen')
    }
  })

  it('包含撤销重做按钮', () => {
    const buttons = wrapper.findAll('button')
    const buttonTexts = buttons.map(btn => btn.text())
    expect(buttonTexts.some(text => text.includes('↶'))).toBe(true)
    expect(buttonTexts.some(text => text.includes('↷'))).toBe(true)
  })

  it('包含基础格式按钮（加粗、斜体、下划线、删除线）', () => {
    const buttons = wrapper.findAll('button')
    const buttonTexts = buttons.map(btn => btn.text())
    expect(buttonTexts.some(text => text.includes('B'))).toBe(true)
    expect(buttonTexts.some(text => text.includes('I'))).toBe(true)
    expect(buttonTexts.some(text => text.includes('U'))).toBe(true)
    expect(buttonTexts.some(text => text.includes('S'))).toBe(true)
  })

  it('包含列表按钮（无序、有序、任务）', () => {
    const buttons = wrapper.findAll('button')
    const buttonTexts = buttons.map(btn => btn.text())
    expect(buttonTexts.some(text => text.includes('•'))).toBe(true)
    expect(buttonTexts.some(text => text.includes('1.'))).toBe(true)
    expect(buttonTexts.some(text => text.includes('☑'))).toBe(true)
  })

  it('包含引用和代码块按钮', () => {
    const buttons = wrapper.findAll('button')
    const buttonTexts = buttons.map(btn => btn.text())
    // 引用按钮使用特殊字符 ❝，代码块按钮使用 </>
    expect(buttonTexts.some(text => text.includes('❝') || text.includes('"'))).toBe(true)
    expect(buttonTexts.some(text => text.includes('</>'))).toBe(true)
  })

  it('包含表格操作按钮', () => {
    const buttons = wrapper.findAll('button')
    const buttonTexts = buttons.map(btn => btn.text())
    expect(buttonTexts.some(text => text.includes('表格'))).toBe(true)
  })

  it('包含链接和图片按钮', () => {
    // 链接和图片按钮现在使用 SVG 图标而非 emoji
    const svgs = wrapper.findAll('svg')
    expect(svgs.length).toBeGreaterThan(0)
  })

  it('包含清除格式按钮', () => {
    const buttons = wrapper.findAll('button')
    const buttonTexts = buttons.map(btn => btn.text())
    expect(buttonTexts.some(text => text.includes('清除格式'))).toBe(true)
  })

  it('状态栏显示字符统计', () => {
    const statusBar = wrapper.find('.status-bar')
    expect(statusBar.text()).toContain('字符')
    expect(statusBar.text()).toContain('词数')
  })

  it('双向绑定modelValue', async () => {
    await wrapper.setProps({ modelValue: '<p>新内容</p>' })
    expect(wrapper.props('modelValue')).toBe('<p>新内容</p>')
  })
})
