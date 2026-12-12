import type { ReactElement } from 'react'

import { ListItem } from '@/shared/ui/list-item/ListItem'
import { View } from '@/shared/ui/shell'

import '@/styles/features/chat/ui/conversation-list/conversation-list.scss'

import type { ConversationListProps } from './ConversationList.model'
import { useConversationList } from './useConversationList'

export default function ConversationList(props: ConversationListProps): ReactElement {
  const { conversations } = props
  const { handleOpen, handleManage } = useConversationList(props)

  return (
    <View className='conversation-list'>
      {conversations.map((conversation) => (
        <ListItem
          key={conversation.id}
          className='conversation-list__item'
          description={conversation.preview}
          mark='AI'
          title={conversation.title}
          tone='primary'
          trailing={conversation.timeLabel}
          onLongPress={() => {
            handleManage(conversation)
          }}
          onPress={() => {
            handleOpen(conversation.id)
          }}
        />
      ))}
    </View>
  )
}
