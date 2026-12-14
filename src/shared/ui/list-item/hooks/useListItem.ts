import type {
  ListItemController,
  ListItemProps,
  ListItemSwipePosition,
} from '../models/list-item.model'

export function useListItem({
  mark,
  tone = 'primary',
  title,
  description = '',
  trailing = '',
  unread = false,
  selected = false,
  actions = [],
  open = 'cell',
  onSwipeOpen,
  onSwipeClose,
  onAction,
  onPress,
  onLongPress,
  className = '',
}: ListItemProps): ListItemController {
  const handleOpen = (position: ListItemSwipePosition) => {
    if (position === 'left' || position === 'right') {
      onSwipeOpen?.(position)
    }
  }

  return {
    model: {
      mark,
      tone,
      title,
      description,
      trailing,
      unread,
      selected,
      actions,
      open,
      className,
    },
    actions: {
      handleOpen,
      handleClose: () => {
        onSwipeClose?.()
      },
      handleAction: (action) => {
        onAction?.(action.id)
      },
      handlePress: () => {
        onPress?.()
      },
      handleLongPress: () => {
        onLongPress?.()
      },
    },
  }
}
