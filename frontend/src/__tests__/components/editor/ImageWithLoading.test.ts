import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ImageWithLoading from '@/components/editor/ImageWithLoading.vue'

// Mock @tiptap/vue-3
vi.mock('@tiptap/vue-3', () => ({
  NodeViewWrapper: {
    name: 'NodeViewWrapper',
    template: '<span class="node-view-wrapper"><slot /></span>',
    props: ['as'],
  },
}))

describe('ImageWithLoading', () => {
  const defaultProps = {
    node: {
      attrs: {
        src: 'https://example.com/image.jpg',
        alt: 'Test image',
        title: 'Test title',
      },
    },
  }

  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should render with loading state initially', () => {
    const wrapper = mount(ImageWithLoading, {
      props: defaultProps,
    })

    expect(wrapper.find('.image-placeholder').exists()).toBe(true)
    expect(wrapper.find('.image-hidden').exists()).toBe(true)
  })

  it('should render image with correct attributes', () => {
    const wrapper = mount(ImageWithLoading, {
      props: defaultProps,
    })

    const img = wrapper.find('img')
    expect(img.attributes('src')).toBe('https://example.com/image.jpg')
    expect(img.attributes('alt')).toBe('Test image')
    expect(img.attributes('title')).toBe('Test title')
  })

  it('should handle empty alt and title', () => {
    const wrapper = mount(ImageWithLoading, {
      props: {
        node: {
          attrs: {
            src: 'https://example.com/image.jpg',
          },
        },
      },
    })

    const img = wrapper.find('img')
    expect(img.attributes('alt')).toBe('')
    expect(img.attributes('title')).toBe('')
  })

  it('should show loaded state after image loads', async () => {
    const wrapper = mount(ImageWithLoading, {
      props: defaultProps,
    })

    const img = wrapper.find('img')
    await img.trigger('load')

    expect(wrapper.find('.image-placeholder').exists()).toBe(false)
    expect(wrapper.find('.image-loaded').exists()).toBe(true)
  })

  it('should show error state when image fails to load', async () => {
    const wrapper = mount(ImageWithLoading, {
      props: defaultProps,
    })

    const img = wrapper.find('img')
    await img.trigger('error')

    expect(wrapper.find('.image-placeholder').exists()).toBe(false)
    expect(wrapper.find('.image-error-base').exists()).toBe(true)
    expect(wrapper.text()).toContain('图片加载失败')
  })

  it('should reset state when src changes', async () => {
    const wrapper = mount(ImageWithLoading, {
      props: defaultProps,
    })

    // First load the image
    const img = wrapper.find('img')
    await img.trigger('load')
    expect(wrapper.find('.image-loaded').exists()).toBe(true)

    // Change src
    await wrapper.setProps({
      node: {
        attrs: {
          src: 'https://example.com/new-image.jpg',
        },
      },
    })

    // Should be back to loading state
    expect(wrapper.find('.image-placeholder').exists()).toBe(true)
  })

  it('should not show error when loading', async () => {
    const wrapper = mount(ImageWithLoading, {
      props: defaultProps,
    })

    // Initially loading
    expect(wrapper.find('.image-error-base').exists()).toBe(false)
  })

  it('should have correct CSS classes', () => {
    const wrapper = mount(ImageWithLoading, {
      props: defaultProps,
    })

    expect(wrapper.find('.node-view-wrapper').exists()).toBe(true)
  })
})
