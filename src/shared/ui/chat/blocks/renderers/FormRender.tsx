import type { ReactElement } from 'react'

import { ChatForm } from '../../form/ChatForm'

import type { FormRenderProps } from './form-render.model'

export function FormRender({ render, context }: FormRenderProps): ReactElement {
  const onSubmit = context?.onFormSubmit
  return (
    <ChatForm
      disabled={onSubmit === undefined}
      form={{
        ...(render.title !== undefined ? { title: render.title } : {}),
        ...(render.submitLabel !== undefined ? { submitLabel: render.submitLabel } : {}),
        fields: render.fields,
      }}
      resolveFormOptions={context?.resolveFormOptions}
      onSubmit={(values) => {
        void onSubmit?.(values)
      }}
    />
  )
}
