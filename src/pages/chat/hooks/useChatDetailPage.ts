import Taro, { useDidShow } from '@tarojs/taro'
import { useEffect, useState } from 'react'
import { Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/shared/auth/auth-hooks'
import { resolveChatSkillPreset } from '@/shared/config/chat-skills'
import { useSkillCatalogStore } from '@/shared/skills/skill-catalog.store'
import type { ChatVoiceMessage } from '@/shared/ui/chat/models/chat-composer.model'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'

import {
  composeDocumentMessage,
  FILE_ATTACH_SKILL_IDS,
  splitDocumentText,
} from '../models/chat-document.model'
import {
  parseChatPanelEntry,
  resolveEntryConversationId,
  type ChatPanelEntryContext,
} from '../models/chat-entry.model'
import { composeFormSubmitText, pickSkillParams } from '../models/chat-params.model'
import { chatService } from '../services/chat.service'
import { fileService } from '../services/file.service'
import type { DocumentExportFormat } from '../services/file.service'
import { voiceService } from '../services/voice.service'
import {
  appendPendingThinkingMessage,
  CHAT_DETAIL_PAGE_COPY,
  ChatMessageActionId,
  isChatRunBusy,
  resolveChatMessageActions,
  resolveChatActivityLabel,
  toChatMessages,
  toChatRunState,
  type ChatDetailPageController,
} from '../models/chat-detail-page.model'
import { createChatDetailPageStore } from '../store/chat-detail-page.store'
import { useChatStore } from '../store/chat.store'
import { useChatController } from './useChatController'
import { useChatDetailModel } from './useChatDetailModel'

const RETRY_ACTION_ID: string = ChatMessageActionId.RETRY
const COPY_ACTION_ID: string = ChatMessageActionId.COPY
const SPEAK_ACTION_ID: string = ChatMessageActionId.SPEAK
const SHARE_ACTION_ID: string = ChatMessageActionId.SHARE
const EXPORT_ACTION_ID: string = ChatMessageActionId.EXPORT

const DOCUMENT_PICK_EXTENSIONS = ['txt', 'md', 'markdown', 'docx', 'pdf']
const FILE_NAME_PARAM_KEY = 'file_name'
const RUN_SETTLE_POLL_MS = 1500
const RUN_SETTLE_TIMEOUT_MS = 8 * 60_000
const RUN_TERMINAL_PHASES: ReadonlySet<string> = new Set(['completed', 'failed', 'cancelled'])

/** 轮询会话 run 状态直到终态；超时返回 'timeout'，终态返回该 phase */
function waitConversationRunSettled(conversationId: string): Promise<string> {
  return new Promise((resolve) => {
    const startedAt = Date.now()
    const poll = () => {
      const phase = useChatStore.getState().runsByConversation[conversationId]?.phase
      if (phase !== undefined && RUN_TERMINAL_PHASES.has(phase)) {
        resolve(phase)
        return
      }
      if (Date.now() - startedAt >= RUN_SETTLE_TIMEOUT_MS) {
        resolve('timeout')
        return
      }
      setTimeout(poll, RUN_SETTLE_POLL_MS)
    }
    poll()
  })
}

export function useChatDetailPage(): ChatDetailPageController {
  const user = useRequireAuth()
  const chatController = useChatController()
  const [entryContext] = useState<ChatPanelEntryContext>(() =>
    parseChatPanelEntry(Router.getParams()),
  )
  const { entry } = entryContext
  const catalogSkills = useStore(useSkillCatalogStore, (state) => state.skills)
  useEffect(() => {
    void useSkillCatalogStore.getState().load()
  }, [])
  const baseConversationId = resolveEntryConversationId(entry)
  const [pageStore] = useState(() => createChatDetailPageStore())
  const sessionConversationId = useStore(pageStore, (state) => state.sessionConversationId)
  const isAwaitingReply = useStore(pageStore, (state) => state.isAwaitingReply)
  const conversationId = entry.kind === 'new' ? sessionConversationId : baseConversationId
  const detailModel = useChatDetailModel(conversationId)
  // history 入口的技能上下文由会话记录解析（会话维度持久化 skillId/subSkillId）；
  // 加载完成前按 null 处理，发送时由后端按会话绑定兜底。
  const [historySkill, setHistorySkill] = useState<{
    conversationId: string
    skillId: string | null
    subSkillId: string | null
  } | null>(null)
  let effectiveSkill: { skillId: string | null; subSkillId: string | null }
  if (entry.kind === 'new') {
    effectiveSkill = { skillId: entry.skillId, subSkillId: entry.subSkillId }
  } else if (historySkill !== null && historySkill.conversationId === entry.conversationId) {
    effectiveSkill = { skillId: historySkill.skillId, subSkillId: historySkill.subSkillId }
  } else {
    effectiveSkill = { skillId: null, subSkillId: null }
  }
  const isSkillEntry = entry.kind === 'new' && entry.skillId !== null
  const canAttachFile =
    effectiveSkill.skillId !== null && FILE_ATTACH_SKILL_IDS.includes(effectiveSkill.skillId)
  const presetSkill = resolveChatSkillPreset(
    catalogSkills,
    effectiveSkill.skillId,
    effectiveSkill.subSkillId,
  )
  const skillParamsSchema =
    effectiveSkill.skillId === null
      ? undefined
      : catalogSkills.find((skill) => skill.id === effectiveSkill.skillId)?.paramsSchema

  useDidShow(() => {
    if (user === null) {
      return
    }
    void Taro.setNavigationBarTitle({ title: CHAT_DETAIL_PAGE_COPY.navigationTitle })
    if (entry.kind === 'history' && entry.conversationId !== null) {
      void chatController.openConversation(entry.conversationId)
      void chatService
        .getConversation(entry.conversationId)
        .then((conversation) => {
          setHistorySkill({
            conversationId: entry.conversationId ?? '',
            skillId: conversation.skillId ?? null,
            subSkillId: conversation.subSkillId ?? null,
          })
        })
        .catch(() => {
          // 会话技能解析失败不阻断聊天；发送时后端仍按会话绑定兜底
        })
      return
    }
    chatController.startNewConversation()
  })

  const latestAssistant = [...detailModel.messages]
    .reverse()
    .find((message) => message.role === 'assistant')

  const reloadMessages = () => {
    if (detailModel.conversationId !== null) {
      void chatController.loadMessages(detailModel.conversationId)
    }
  }

  const retryGeneration = () => {
    if (detailModel.conversationId !== null) {
      void chatController.retryGeneration(detailModel.conversationId)
    }
  }

  const sendText = async (
    text: string,
    extraParams?: Record<string, unknown>,
  ): Promise<boolean> => {
    if (user === null) {
      return false
    }
    const scopeId =
      entry.kind === 'new' ? pageStore.getState().sessionConversationId : conversationId
    const mergedParams = pickSkillParams(skillParamsSchema, {
      ...pageStore.getState().confirmedParams,
      ...(extraParams ?? {}),
    })
    pageStore.getState().setAwaitingReply(true)
    try {
      const result = await chatController.sendText(scopeId, text, effectiveSkill.skillId, {
        subSkillId: effectiveSkill.subSkillId,
        params: Object.keys(mergedParams).length > 0 ? mergedParams : undefined,
      })
      if (
        entry.kind === 'new' &&
        result.conversationId !== null &&
        pageStore.getState().sessionConversationId === null
      ) {
        pageStore.getState().setSessionConversationId(result.conversationId)
      }
      return result.accepted
    } finally {
      pageStore.getState().setAwaitingReply(false)
    }
  }

  const submitChatText = async (text: string) => {
    const content = text.trim()
    if (content.length === 0) {
      return false
    }
    return sendText(content)
  }

  const handleVoiceSubmit = (voice: ChatVoiceMessage) => {
    if (isChatRunBusy(detailModel.runPhase) || user === null) {
      return
    }
    void (async () => {
      await Taro.showLoading({ title: CHAT_DETAIL_PAGE_COPY.voiceTranscribing, mask: true })
      try {
        const transcript = await voiceService.transcribe(voice.tempFilePath)
        Taro.hideLoading()
        if (transcript.trim().length === 0) {
          void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.voiceEmpty, icon: 'none' })
          return
        }
        await sendText(transcript)
      } catch (error) {
        Taro.hideLoading()
        const message =
          error instanceof Error ? error.message : CHAT_DETAIL_PAGE_COPY.sendErrorFallback
        void Taro.showToast({ title: message, icon: 'none' })
      }
    })()
  }

  const handleAttachFile = () => {
    if (user === null || isChatRunBusy(detailModel.runPhase)) {
      return
    }
    void (async () => {
      let parsed: Awaited<ReturnType<typeof fileService.parseDocument>>
      try {
        const chosen = await Taro.chooseMessageFile({
          count: 1,
          type: 'file',
          extension: DOCUMENT_PICK_EXTENSIONS,
        })
        const file = chosen.tempFiles[0]
        if (file === undefined) {
          return
        }
        await Taro.showLoading({ title: CHAT_DETAIL_PAGE_COPY.docParsing, mask: true })
        parsed = await fileService.parseDocument(file.path, file.name)
      } catch (error) {
        Taro.hideLoading()
        const message =
          error instanceof Error ? error.message : CHAT_DETAIL_PAGE_COPY.docParseFailed
        void Taro.showToast({ title: message, icon: 'none' })
        return
      }
      Taro.hideLoading()
      const chunks = splitDocumentText(parsed.text)
      if (chunks.length === 0) {
        void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.docEmpty, icon: 'none' })
        return
      }
      for (let index = 0; index < chunks.length; index += 1) {
        const isAccepted = await sendText(
          composeDocumentMessage(parsed.fileName, chunks[index] ?? '', index + 1, chunks.length),
          { [FILE_NAME_PARAM_KEY]: parsed.fileName },
        )
        if (!isAccepted) {
          void Taro.showToast({
            title: CHAT_DETAIL_PAGE_COPY.sendErrorFallback,
            icon: 'none',
          })
          return
        }
        const targetConversationId =
          entry.kind === 'new' ? pageStore.getState().sessionConversationId : conversationId
        if (targetConversationId === null) {
          return
        }
        const settledPhase = await waitConversationRunSettled(targetConversationId)
        if (settledPhase !== 'completed') {
          void Taro.showToast({
            title:
              settledPhase === 'timeout'
                ? CHAT_DETAIL_PAGE_COPY.sendErrorFallback
                : CHAT_DETAIL_PAGE_COPY.retryFallback,
            icon: 'none',
          })
          return
        }
      }
    })()
  }

  const exportTranslations = () => {
    const texts = detailModel.messages
      .filter((message) => message.role === 'assistant' && message.text.trim().length > 0)
      .map((message) => message.text)
    if (texts.length === 0) {
      return
    }
    void (async () => {
      let format: DocumentExportFormat
      try {
        const sheet = await Taro.showActionSheet({
          itemList: [
            CHAT_DETAIL_PAGE_COPY.exportDocxLabel,
            CHAT_DETAIL_PAGE_COPY.exportMarkdownLabel,
          ],
        })
        format = sheet.tapIndex === 0 ? 'docx' : 'markdown'
      } catch {
        return
      }
      try {
        await Taro.showLoading({ title: CHAT_DETAIL_PAGE_COPY.exportChooseTitle, mask: true })
        const tempPath = await fileService.exportDocument({
          title: `translation-${new Date().toISOString().slice(0, 10)}`,
          format,
          content: texts.join('\n\n'),
        })
        Taro.hideLoading()
        if (format === 'docx') {
          await Taro.openDocument({ filePath: tempPath, fileType: 'docx', showMenu: true })
          void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.exportOpened, icon: 'none' })
        } else {
          await Taro.saveFile({ tempFilePath: tempPath })
          void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.exportSaved, icon: 'none' })
        }
      } catch {
        Taro.hideLoading()
        void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.exportFailed, icon: 'none' })
      }
    })()
  }

  const handleFormSubmit = (messageId: string, values: Record<string, string>) => {
    const pickedParams = pickSkillParams(skillParamsSchema, values)
    if (Object.keys(pickedParams).length > 0) {
      pageStore.getState().mergeConfirmedParams(pickedParams)
    }
    const formMessage = detailModel.messages.find((item) => item.id === messageId)
    const content = composeFormSubmitText(formMessage?.render, values)
    if (content.length === 0) {
      return
    }
    void sendText(content)
  }

  const resolveMessageActions = (message: ChatMessage) =>
    resolveChatMessageActions(message, {
      latestAssistantId: latestAssistant?.id ?? null,
      canRetry: detailModel.canRetry,
      canExport: canAttachFile,
    })

  const copyMessageText = (text: string) => {
    void (async () => {
      try {
        await Taro.setClipboardData({ data: text })
        await Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.copied, icon: 'none' })
      } catch {
        await Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.copyFailed, icon: 'none' })
      }
    })()
  }

  const handleMessageAction = (messageId: string, actionId: string) => {
    if (actionId === RETRY_ACTION_ID) {
      retryGeneration()
      return
    }
    const message = detailModel.messages.find((item) => item.id === messageId)
    if (message === undefined) {
      return
    }
    if (actionId === COPY_ACTION_ID) {
      copyMessageText(message.text)
      return
    }
    if (actionId === SPEAK_ACTION_ID) {
      void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.speakUnavailable, icon: 'none' })
      return
    }
    if (actionId === SHARE_ACTION_ID) {
      void (async () => {
        try {
          await Taro.showShareMenu({ withShareTicket: true })
        } catch {
          // 分享面板不可用时静默降级
        }
        await Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.shareHint, icon: 'none' })
      })()
      return
    }
    if (actionId === EXPORT_ACTION_ID) {
      exportTranslations()
    }
  }

  const stopGeneration = () => {
    if (detailModel.conversationId !== null) {
      void chatController.stopGeneration(detailModel.conversationId)
    }
  }

  const activityLabel = resolveChatActivityLabel(detailModel.runPhase, detailModel.isRunToolActive)
  const chatMessages = appendPendingThinkingMessage(
    toChatMessages(detailModel.messages, activityLabel),
    isAwaitingReply || detailModel.runPhase === 'submitting' || detailModel.runPhase === 'queued',
    activityLabel,
  )

  return {
    model: {
      ...detailModel,
      chatMessages,
      chatRunState: toChatRunState(detailModel.runPhase),
      sessionKey: entryContext.sessionKey,
      initialPrompt: entryContext.initialPrompt,
      composerPlaceholder: presetSkill?.placeholder,
      isSkillEntry,
      canAttachFile,
      composerNotice:
        detailModel.messages.length === 0 &&
        detailModel.runPhase !== 'failed' &&
        detailModel.runError !== null &&
        detailModel.runError.length > 0
          ? detailModel.runError
          : undefined,
    },
    actions: {
      reloadMessages,
      retryGeneration,
      sendText,
      submitChatText,
      handleVoiceSubmit,
      handleAttachFile,
      handleFormSubmit,
      resolveMessageActions,
      handleMessageAction,
      stopGeneration,
    },
  }
}
