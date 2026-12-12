import type { ReactElement } from 'react'

import { Cell, CellGroup, Chat, View } from '@/shared/ui/shell'

import type { ConversationListProps } from './ConversationList.model'
import { useConversationList } from './useConversationList'

import './conversation-list.scss'

export default function ConversationList(props: ConversationListProps): ReactElement {
  const { conversations } = props
  const { handleOpen, handleManage } = useConversationList(props)

  return (
    <CellGroup
      className='conversation-list'
      bordered={false}
      inset
    >
      {conversations.map((conversation) => (
        <Cell
          key={conversation.id}
          brief={conversation.preview}
          briefClass='conversation-list__preview'
          className='conversation-list__item'
          clickable
          extra={conversation.timeLabel}
          icon={
            <View className='conversation-list__icon'>
              <Chat
                color='#087f68'
                size={32}
              />
            </View>
          }
          onClick={() => {
            handleOpen(conversation.id)
          }}
          onLongPress={() => {
            handleManage(conversation)
          }}
          size='large'
          title={conversation.title}
          titleClass='conversation-list__title'
          valueClass='conversation-list__time'
        />
      ))}
    </CellGroup>
  )
}
