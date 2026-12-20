import type { ReactElement } from 'react'

import { Button, Cell, CellGroup, Progress, Text, View } from '@/shared/ui/shell'
import { Markdown } from '@/shared/ui/markdown/Markdown'

import {
  CHAT_TRANSLATION_JOB_COPY,
  isTranslationPageContentPending,
  type ChatTranslationJobPageRow,
} from '../models/chat-translation-job.model'
import type { TranslationJobPanelViewProps } from './translation-job-panel-view.model'

function renderExpandedContent(row: ChatTranslationJobPageRow): ReactElement {
  if (row.markdown !== null && row.markdown.length > 0) {
    return (
      <View className='chat-message__bubble chat-message__bubble--assistant chat-message__bubble--structured'>
        <Markdown text={row.markdown} />
      </View>
    )
  }
  if (isTranslationPageContentPending(row.status)) {
    return (
      <View className='chat-message__bubble chat-message__bubble--assistant chat-message__bubble--structured'>
        <Text>{CHAT_TRANSLATION_JOB_COPY.pageInProgress}</Text>
      </View>
    )
  }
  return (
    <View className='chat-message__bubble chat-message__bubble--assistant chat-message__bubble--structured'>
      <Text>{row.errorMessage ?? CHAT_TRANSLATION_JOB_COPY.emptyPages}</Text>
    </View>
  )
}

export default function TranslationJobPanelView({
  model,
  actions,
}: TranslationJobPanelViewProps): ReactElement {
  return (
    <View>
      <CellGroup
        inset
        title={CHAT_TRANSLATION_JOB_COPY.title}
      >
        <Cell
          title={model.filename}
          brief={`${model.statusLabel} · ${String(model.succeededCount)}/${String(model.pageCount)}`}
        >
          <Progress
            label={false}
            percent={model.progressPercent}
          />
          {model.stageSummary.length > 0 ? <Text>{model.stageSummary}</Text> : null}
        </Cell>
        <Cell>
          {actions.onDismiss !== undefined ? (
            <Button
              size='small'
              variant='text'
              onClick={actions.onDismiss}
            >
              {CHAT_TRANSLATION_JOB_COPY.dismiss}
            </Button>
          ) : null}
          {model.canCancel && actions.onCancel !== undefined ? (
            <Button
              disabled={model.isCancelling}
              size='small'
              variant='text'
              onClick={actions.onCancel}
            >
              {model.isCancelling
                ? CHAT_TRANSLATION_JOB_COPY.cancelling
                : CHAT_TRANSLATION_JOB_COPY.cancel}
            </Button>
          ) : null}
          {model.canDownload ? (
            <Button
              color='primary'
              disabled={model.isDownloading}
              loading={model.isDownloading}
              size='small'
              onClick={actions.onDownload}
            >
              {model.isDownloading
                ? CHAT_TRANSLATION_JOB_COPY.downloading
                : CHAT_TRANSLATION_JOB_COPY.download}
            </Button>
          ) : null}
        </Cell>
      </CellGroup>

      {model.pageRows.length > 0 ? (
        <CellGroup inset>
          {model.pageRows.map((row) => (
            <View key={row.pageNo}>
              <Cell
                clickable
                brief={[
                  row.statusLabel,
                  row.attempts > 0 ? CHAT_TRANSLATION_JOB_COPY.attemptsLabel(row.attempts) : null,
                  row.charCount !== null && row.charCount > 0
                    ? CHAT_TRANSLATION_JOB_COPY.charCountLabel(row.charCount)
                    : null,
                ]
                  .filter((part) => part !== null)
                  .join(' · ')}
                title={CHAT_TRANSLATION_JOB_COPY.pageLabel(row.pageNo)}
                onClick={() => {
                  actions.onTogglePage(row.pageNo)
                }}
              />
              {row.isExpanded ? renderExpandedContent(row) : null}
            </View>
          ))}
        </CellGroup>
      ) : (
        <Text className='chat-list-status'>{CHAT_TRANSLATION_JOB_COPY.panelLoading}</Text>
      )}

      {model.errorMessage !== null && model.errorMessage.length > 0 ? (
        <Text className='chat-detail-retry__copy'>{model.errorMessage}</Text>
      ) : null}
    </View>
  )
}
