import type { ReactElement, ReactNode } from 'react'

import { Badge, Button, SwipeCell, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/list-item/index.scss'

import type { ListItemActionTone } from '../models/list-item.model'
import type { ListItemViewProps } from './list-item-view.model'

const ACTION_BUTTON_COLORS: Record<ListItemActionTone, string> = {
  primary: 'primary',
  accent: 'warning',
  neutral: 'default',
  danger: 'danger',
}

export default function ListItemView({ model, actions }: ListItemViewProps): ReactElement {
  let trailing: ReactNode = null
  if (model.trailing.length > 0) {
    trailing = model.unread ? (
      <Badge dot>
        <Text className='list-item__trailing'>{model.trailing}</Text>
      </Badge>
    ) : (
      <Text className='list-item__trailing'>{model.trailing}</Text>
    )
  }

  return (
    <SwipeCell
      className={model.className}
      open={model.open}
      onClose={actions.handleClose}
      onOpen={actions.handleOpen}
    >
      {model.actions.length > 0 ? (
        <SwipeCell.Actions
          side='right'
          className='list-item__actions'
        >
          {model.actions.map((action) => (
            <Button
              key={action.id}
              className={`list-item__action list-item__action--${action.tone}`}
              color={ACTION_BUTTON_COLORS[action.tone]}
              size='small'
              onClick={() => {
                actions.handleAction(action)
              }}
            >
              {action.label}
            </Button>
          ))}
        </SwipeCell.Actions>
      ) : null}

      <View
        className={`list-item${model.selected ? ' list-item--selected' : ''}`}
        onClick={actions.handlePress}
        onLongPress={actions.handleLongPress}
      >
        <View className={`list-item__mark list-item__mark--${model.tone}`}>
          <Text className='list-item__mark-text'>{model.mark}</Text>
        </View>
        <View className='list-item__copy'>
          <View className='list-item__headline'>
            <Text className='list-item__title'>{model.title}</Text>
            {trailing}
          </View>
          {model.description.length > 0 ? (
            <Text className='list-item__desc'>{model.description}</Text>
          ) : null}
        </View>
      </View>
    </SwipeCell>
  )
}
