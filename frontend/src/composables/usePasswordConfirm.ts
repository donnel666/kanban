import { ref, h } from 'vue'
import { useMessage, useDialog, NInput } from 'naive-ui'
import { verifyPassword } from '@/api/profile'

/**
 * 密码确认 composable
 * 用于需要密码验证的危险操作
 */
export function usePasswordConfirm() {
  const message = useMessage()
  const dialog = useDialog()

  /**
   * 显示密码确认对话框
   * @param onSuccess 密码验证成功后的回调
   */
  function confirmWithPassword(onSuccess: () => void | Promise<void>) {
    const passwordRef = ref('')

    dialog.warning({
      title: '输入密码',
      content: () => h(NInput, {
        type: 'password',
        placeholder: '请输入您的密码',
        value: passwordRef.value,
        onUpdateValue: (v: string) => { passwordRef.value = v }
      }),
      positiveText: '确定',
      negativeText: '取消',
      onPositiveClick: async () => {
        if (!passwordRef.value) {
          message.warning('请输入密码')
          return false
        }
        try {
          const res = await verifyPassword(passwordRef.value)
          if (!res.data.data.valid) {
            message.error('密码错误')
            return false
          }
          await onSuccess()
        } catch {
          message.error('密码验证失败')
          return false
        }
      }
    })
  }

  /**
   * 显示带确认文字和密码的双重确认对话框
   * @param confirmPhrase 需要输入的确认文字
   * @param onSuccess 验证成功后的回调
   */
  function confirmWithPhraseAndPassword(confirmPhrase: string, onSuccess: () => void | Promise<void>) {
    const confirmText = ref('')

    dialog.warning({
      title: '输入确认文字',
      content: () => h('div', [
        h('p', { style: 'margin-bottom: 8px' }, `请输入「${confirmPhrase}」以继续`),
        h(NInput, {
          placeholder: confirmPhrase,
          value: confirmText.value,
          onUpdateValue: (v: string) => { confirmText.value = v }
        })
      ]),
      positiveText: '下一步',
      negativeText: '取消',
      onPositiveClick: async () => {
        if (confirmText.value !== confirmPhrase) {
          message.warning('确认文字不正确')
          return false
        }
        confirmWithPassword(onSuccess)
      }
    })
  }

  return { confirmWithPassword, confirmWithPhraseAndPassword }
}
