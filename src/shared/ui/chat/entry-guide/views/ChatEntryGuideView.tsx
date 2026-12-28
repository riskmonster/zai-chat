import type { ReactElement } from 'react'

import { ArrowDown, ArrowRight, Button, Flex, Tag, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/entry-guide.scss'

import type {
  ChatCatalogDiscipline,
  ChatCatalogItem,
  ChatCatalogItemSelection,
  ChatGreeting,
} from '../models/chat-entry-guide.model'
import {
  CHAT_CATALOG_LANG_GROUP_LABELS,
  CHAT_ENTRY_GUIDE_COPY,
  catalogItemMeta,
  catalogItemSelection,
  catalogKindLabel,
  CHAT_CATALOG_LANG_LABELS,
} from '../models/chat-entry-guide.model'

import type { ChatEntryGuideViewProps } from './chat-entry-guide-view.model'

function CatalogItemRow({
  disciplineName,
  item,
  onPress,
}: {
  disciplineName: string
  item: ChatCatalogItem
  onPress: ((selection: ChatCatalogItemSelection) => void) | undefined
}): ReactElement {
  const meta = catalogItemMeta(item)
  const selection = catalogItemSelection(disciplineName, item)
  const head = (
    <Flex
      align='center'
      className='chat-entry-guide__catalog-item-head'
      justify='space-between'
    >
      <Text className='chat-entry-guide__catalog-item-title'>{item.title}</Text>
      <Flex
        align='center'
        className='chat-entry-guide__catalog-item-tags'
        gutter={8}
      >
        <Tag
          shape='rounded'
          size='medium'
          variant='outlined'
        >
          {CHAT_CATALOG_LANG_LABELS[item.lang]}
        </Tag>
        <Tag
          shape='rounded'
          size='medium'
          variant='outlined'
        >
          {catalogKindLabel(item.kind)}
        </Tag>
      </Flex>
    </Flex>
  )
  return (
    <View className='chat-entry-guide__catalog-item'>
      {selection !== undefined && onPress !== undefined ? (
        <View
          onClick={() => {
            onPress(selection)
          }}
        >
          {head}
        </View>
      ) : (
        head
      )}
      {meta.length > 0 ? <Text className='chat-entry-guide__catalog-item-meta'>{meta}</Text> : null}
    </View>
  )
}

function DisciplineRow({
  discipline,
  isExpanded,
  onToggle,
  onItemPress,
}: {
  discipline: ChatCatalogDiscipline
  isExpanded: boolean
  onToggle: () => void
  onItemPress: ((selection: ChatCatalogItemSelection) => void) | undefined
}): ReactElement {
  return (
    <View className='chat-entry-guide__catalog-discipline'>
      <Flex
        align='center'
        className='chat-entry-guide__catalog-discipline-head'
        justify='space-between'
        onClick={onToggle}
      >
        <Flex
          align='center'
          gutter={12}
        >
          <Text className='chat-entry-guide__catalog-discipline-name'>{discipline.name}</Text>
          <Tag
            size='small'
            variant='outlined'
          >
            {String(discipline.items.length)}
          </Tag>
        </Flex>
        {isExpanded ? <ArrowDown size={28} /> : <ArrowRight size={28} />}
      </Flex>
      {isExpanded ? (
        <View className='chat-entry-guide__catalog-items'>
          {discipline.items.map((item, index) => (
            <CatalogItemRow
              key={`${item.corpusPath}-${String(index)}`}
              disciplineName={discipline.name}
              item={item}
              onPress={onItemPress}
            />
          ))}
        </View>
      ) : null}
    </View>
  )
}

function GreetingSection({
  greeting,
  onStepPress,
}: {
  greeting: ChatGreeting
  onStepPress: (prompt: string) => void
}): ReactElement {
  return (
    <View className='chat-entry-guide__section'>
      <Text className='chat-entry-guide__title'>{greeting.title}</Text>
      {greeting.subtitle.length > 0 ? (
        <Text className='chat-entry-guide__subtitle'>{greeting.subtitle}</Text>
      ) : null}
      {greeting.steps.length > 0 ? (
        <View className='chat-entry-guide__block'>
          <Text className='chat-entry-guide__block-title'>{CHAT_ENTRY_GUIDE_COPY.stepsTitle}</Text>
          <View className='chat-entry-guide__steps'>
            {greeting.steps.map((step, index) => (
              <Button
                key={step.title}
                className='chat-entry-guide__step'
                variant='outlined'
                onClick={() => {
                  onStepPress(step.prompt)
                }}
              >
                <Flex
                  align='start'
                  className='chat-entry-guide__step-inner'
                  direction='column'
                  gutter={[0, 4]}
                >
                  <Flex
                    align='center'
                    gutter={12}
                  >
                    <Tag
                      color='primary'
                      shape='rounded'
                      size='small'
                    >
                      {index + 1}
                    </Tag>
                    <Text className='chat-entry-guide__step-title'>{step.title}</Text>
                  </Flex>
                  {step.hint.length > 0 ? (
                    <Text className='chat-entry-guide__step-hint'>{step.hint}</Text>
                  ) : null}
                </Flex>
              </Button>
            ))}
          </View>
        </View>
      ) : null}
      {greeting.capabilities.length > 0 ? (
        <View className='chat-entry-guide__block'>
          <Text className='chat-entry-guide__block-title'>
            {CHAT_ENTRY_GUIDE_COPY.capabilityTitle}
          </Text>
          <Flex
            className='chat-entry-guide__capabilities'
            wrap='wrap'
          >
            {greeting.capabilities.map((item) => (
              <View
                key={item.label}
                className='chat-entry-guide__capability'
              >
                <Text className='chat-entry-guide__capability-label'>{item.label}</Text>
                {item.description.length > 0 ? (
                  <Text className='chat-entry-guide__capability-desc'>{item.description}</Text>
                ) : null}
              </View>
            ))}
          </Flex>
        </View>
      ) : null}
    </View>
  )
}

function CatalogSection({
  catalogGroups,
  expandedDisciplines,
  onToggle,
  onItemPress,
}: {
  catalogGroups: ChatEntryGuideViewProps['model']['catalogGroups']
  expandedDisciplines: Record<string, boolean>
  onToggle: (key: string) => void
  onItemPress: ((selection: ChatCatalogItemSelection) => void) | undefined
}): ReactElement | null {
  if (catalogGroups === undefined) {
    return (
      <View className='chat-entry-guide__section'>
        <Text className='chat-entry-guide__block-title'>{CHAT_ENTRY_GUIDE_COPY.catalogTitle}</Text>
        <Text className='chat-entry-guide__catalog-status'>
          {CHAT_ENTRY_GUIDE_COPY.catalogLoading}
        </Text>
      </View>
    )
  }
  if (catalogGroups.length === 0) {
    return null
  }
  return (
    <View className='chat-entry-guide__section'>
      <Text className='chat-entry-guide__block-title'>{CHAT_ENTRY_GUIDE_COPY.catalogTitle}</Text>
      <Text className='chat-entry-guide__catalog-hint'>{CHAT_ENTRY_GUIDE_COPY.catalogHint}</Text>
      {catalogGroups.map((group) => (
        <View
          key={group.lang}
          className='chat-entry-guide__catalog-lang'
        >
          <Text className='chat-entry-guide__catalog-lang-title'>
            {CHAT_CATALOG_LANG_GROUP_LABELS[group.lang]}
          </Text>
          <View className='chat-entry-guide__catalog'>
            {group.disciplines.map((discipline) => {
              const disciplineKey = `${group.lang}:${discipline.name}`
              return (
                <DisciplineRow
                  key={disciplineKey}
                  discipline={discipline}
                  isExpanded={expandedDisciplines[disciplineKey] === true}
                  onToggle={() => {
                    onToggle(disciplineKey)
                  }}
                  onItemPress={onItemPress}
                />
              )
            })}
          </View>
        </View>
      ))}
    </View>
  )
}

export default function ChatEntryGuideView({
  model,
  actions,
}: ChatEntryGuideViewProps): ReactElement {
  const { greeting, catalogGroups, expandedDisciplines } = model
  return (
    <View
      className='chat-entry-guide'
      id='chat-entry-guide'
    >
      {greeting !== undefined ? (
        <GreetingSection
          greeting={greeting}
          onStepPress={actions.pressStep}
        />
      ) : null}
      <CatalogSection
        catalogGroups={catalogGroups}
        expandedDisciplines={expandedDisciplines}
        onToggle={actions.toggleDiscipline}
        onItemPress={actions.pressCatalogItem}
      />
    </View>
  )
}
