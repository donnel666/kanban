/**
 * HelloWorld组件测试
 */
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import HelloWorld from '@/components/HelloWorld.vue'

describe('HelloWorld', () => {
  it('展示消息并可点击计数', async () => {
    const wrapper = mount(HelloWorld, { props: { msg: '测试标题' } })
    expect(wrapper.text()).toContain('测试标题')
    await wrapper.find('button').trigger('click')
    expect(wrapper.text()).toContain('count is 1')
  })
})
