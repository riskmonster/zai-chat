import type { ReactElement } from 'react'

import { useCascaderField } from './hooks/useCascaderField'
import type { CascaderFieldProps } from './models/cascader-field.model'
import CascaderFieldView from './views/CascaderFieldView'

export function CascaderField(props: CascaderFieldProps): ReactElement {
  const controller = useCascaderField(props)

  return <CascaderFieldView {...controller} />
}
