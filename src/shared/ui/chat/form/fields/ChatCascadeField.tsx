import type { ReactElement } from 'react'

import { CascaderField } from '@/shared/ui/cascader-field/CascaderField'
import { Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/form.scss'

import { useChatCascadeField } from '../hooks/useChatCascadeField'
import type { ChatFormCascadeFieldControlProps } from './fields.model'

export function ChatCascadeField({
  field,
  value,
  error,
  disabled,
  onChange,
  resolveOptions,
}: ChatFormCascadeFieldControlProps): ReactElement {
  const { path, rootOptions, loadData, onPathChange } = useChatCascadeField({
    field,
    value,
    onChange,
    resolveOptions,
  })
  return (
    <View className='chat-form__field'>
      <CascaderField
        disabled={disabled}
        label={field.label}
        levelLabels={field.levels?.map((level) => level.label) ?? []}
        loadData={loadData}
        options={rootOptions}
        placeholder='请选择'
        variant='inline'
        value={path}
        onChange={onPathChange}
      />
      {error.length > 0 ? <Text className='chat-form__error'>{error}</Text> : null}
    </View>
  )
}
