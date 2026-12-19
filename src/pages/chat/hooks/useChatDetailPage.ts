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
  parseChatPanelEntry,
  resolveEntryConversationId,
  type ChatPanelEntryContext,
} from '../models/chat-entry.model'
import { composeFormSubmitText, pickSkillParams } from '../models/chat-params.model'
import { chatService } from '../services/chat.service'
import { voiceService } from '../services/voice.service'
import {
  CHAT_DETAIL_PAGE_COPY,
  ChatMessageActionId,
  MEDIA_UPLOAD_DELAY_MS,
  composeOutgoingText,
  isChatRunBusy,
  resolveChatMessageActions,
  resolveChatActivityLabel,
  toChatMessages,
  toChatRunState,
  type ChatDetailPageController,
} from '../models/chat-detail-page.model'
import { createChatDetailPageStore } from '../store/chat-detail-page.store'
import { useChatController } from './useChatController'
import { useChatDetailModel } from './useChatDetailModel'

const RETRY_ACTION_ID: string = ChatMessageActionId.RETRY
const COPY_ACTION_ID: string = ChatMessageActionId.COPY
const SPEAK_ACTION_ID: string = ChatMessageActionId.SPEAK
const SHARE_ACTION_ID: string = ChatMessageActionId.SHARE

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
  const chatRecord = useStore(pageStore, (state) => state.chatRecord)
  const mediaAttachments = useStore(pageStore, (state) => state.mediaAttachments)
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
  const chatAttachments = [
    ...(chatRecord === null
      ? []
      : [{ id: chatRecord.id, label: chatRecord.name, kind: 'context' }]),
    ...mediaAttachments.map((item) => ({
      id: item.id,
      label: item.label,
      kind: item.kind,
      thumbUrl: item.kind === 'image' ? item.tempFilePath : undefined,
    })),
  ]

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
  }

  const simulateMediaUpload = async () => {
    await Taro.showLoading({ title: CHAT_DETAIL_PAGE_COPY.mediaUploading, mask: true })
    try {
      await new Promise((resolve) => {
        setTimeout(resolve, MEDIA_UPLOAD_DELAY_MS)
      })
    } finally {
      Taro.hideLoading()
    }
  }

  const submitChatText = async (text: string) => {
    const content = composeOutgoingText(text, chatRecord, mediaAttachments)
    if (content.length === 0) {
      return false
    }
    if (mediaAttachments.length > 0) {
      await simulateMediaUpload()
    }
    const isAccepted = await sendText(content)
    if (isAccepted) {
      pageStore.getState().setChatRecord(null)
      pageStore.getState().setMediaAttachments([])
    }
    return isAccepted
  }

  const sendSuggestedText = (text: string) => {
    void sendText(text)
  }

  const readTextFile = (filePath: string) =>
    new Promise<string>((resolve, reject) => {
      Taro.getFileSystemManager().readFile({
        filePath,
        encoding: 'utf-8',
        success: (result) => {
          resolve(typeof result.data === 'string' ? result.data : '')
        },
        fail: () => {
          reject(new Error('readFile failed'))
        },
      })
    })

  const pickChatRecord = () => {
    if (isChatRunBusy(detailModel.runPhase)) {
      void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.generating, icon: 'none' })
      return
    }
    void (async () => {
      try {
        const result = await Taro.chooseMessageFile({
          count: 1,
          type: 'file',
          extension: ['txt', 'md'],
        })
        const file = result.tempFiles[0]
        if (file === undefined) {
          return
        }
        const text = await readTextFile(file.path)
        if (text.trim().length === 0) {
          void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.chatRecordEmpty, icon: 'none' })
          return
        }
        pageStore.getState().setChatRecord({
          id: `chat-record-${String(Date.now())}`,
          name: file.name,
          text,
        })
      } catch {
        void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.chatRecordReadFailed, icon: 'none' })
      }
    })()
  }

  const pickAlbumFile = () => {
    if (isChatRunBusy(detailModel.runPhase)) {
      void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.generating, icon: 'none' })
      return
    }
    void (async () => {
      try {
        const result = await Taro.chooseMedia({
          count: 9,
          mediaType: ['image', 'video'],
          sourceType: ['album'],
        })
        const picked = result.tempFiles.map((file, index) => ({
          id: `media-${String(Date.now())}-${String(index)}`,
          label: file.fileType === 'video' ? '视频' : '图片',
          kind: file.fileType === 'video' ? ('video' as const) : ('image' as const),
          tempFilePath: file.tempFilePath,
        }))
        if (picked.length === 0) {
          return
        }
        pageStore.getState().setMediaAttachments((current) => [...current, ...picked])
      } catch {
        void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.albumPickFailed, icon: 'none' })
      }
    })()
  }

  const removeChatAttachment = (attachmentId: string) => {
    if (chatRecord !== null && chatRecord.id === attachmentId) {
      pageStore.getState().setChatRecord(null)
      return
    }
    pageStore
      .getState()
      .setMediaAttachments((current) => current.filter((item) => item.id !== attachmentId))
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
    }
  }

  const stopGeneration = () => {
    if (detailModel.conversationId !== null) {
      void chatController.stopGeneration(detailModel.conversationId)
    }
  }

  return {
    model: {
      ...detailModel,
      chatMessages: toChatMessages(
        detailModel.messages,
        resolveChatActivityLabel(detailModel.runPhase, detailModel.isRunToolActive),
      ),
      chatRunState: toChatRunState(detailModel.runPhase),
      sessionKey: entryContext.sessionKey,
      initialPrompt: entryContext.initialPrompt,
      composerPlaceholder: presetSkill?.placeholder,
      chatAttachments,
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
      sendSuggestedText,
      submitChatText,
      pickChatRecord,
      pickAlbumFile,
      removeChatAttachment,
      handleVoiceSubmit,
      handleFormSubmit,
      resolveMessageActions,
      handleMessageAction,
      stopGeneration,
    },
  }
}
