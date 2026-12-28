import Taro, { useDidShow } from '@tarojs/taro'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/shared/auth/auth-hooks'
import { resolveChatSkillPreset } from '@/shared/config/chat-skills'
import { useSkillCatalog } from '@/shared/skills/hooks/useSkillCatalog'
import type { ChatVoiceMessage } from '@/shared/ui/chat/models/chat-composer.model'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'
import type { ChatCatalogDiscipline } from '@/shared/ui/chat/entry-guide/models/chat-entry-guide.model'

import {
  parseChatPanelEntry,
  resolveEntryConversationId,
  type ChatPanelEntryContext,
} from '../models/chat-entry.model'
import {
  composeFormSubmitText,
  expandCascadeFormValues,
  pickSkillParams,
} from '../models/chat-params.model'
import { corpusCatalogService } from '../services/corpus-catalog.service'
import { formOptionsService } from '../services/form-options.service'
import { chatService } from '../services/chat.service'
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
  const { skills: catalogSkills, refresh: refreshSkillCatalog } = useSkillCatalog()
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
  const presetSkill = resolveChatSkillPreset(
    catalogSkills,
    effectiveSkill.skillId,
    effectiveSkill.subSkillId,
  )
  // cascade 表单字段懒解析：经 ChatRenderContext 注入到消息内表单
  const resolveFormOptions = useCallback(
    (source: string, selections: Record<string, string>) =>
      formOptionsService.resolveOptions(source, selections),
    [],
  )
  // 首进引导 Tour：每个一级 skillId 仅展示一次（storage 标记）
  const [isSkillTourOpen, setIsSkillTourOpen] = useState(false)
  const skillTourSteps = presetSkill?.tourSteps
  const tourSkillId = effectiveSkill.skillId
  const skillParamsSchema =
    effectiveSkill.skillId === null
      ? undefined
      : catalogSkills.find((skill) => skill.id === effectiveSkill.skillId)?.paramsSchema
  // 技能入口引导：语料目录（懒加载一次）+ 步骤/目录点击的草稿注入序号
  const [corpusCatalog, setCorpusCatalog] = useState<readonly ChatCatalogDiscipline[] | undefined>(
    undefined,
  )
  // 草稿注入单轨：路由预填、引导步骤与目录条目点击统一走 draftSeed（seq 单调递增）
  const [draftSeed, setDraftSeed] = useState<{ text: string; seq: number } | undefined>(() => {
    const prompt = entryContext.initialPrompt.trim()
    return prompt.length > 0 ? { text: prompt, seq: 1 } : undefined
  })
  const draftSeedSeqRef = useRef(1)

  useDidShow(() => {
    if (user === null) {
      return
    }
    void refreshSkillCatalog()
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
          // 会话技能解析失败不阻断聊天；发送时由后端按会话绑定兜底
        })
      return
    }
    chatController.startNewConversation()
  })

  // 技能入口空态：拉取一次语料目录供引导块展示；失败静默（目录为增强信息）
  useEffect(() => {
    if (!isSkillEntry || corpusCatalog !== undefined) {
      return
    }
    let isCancelled = false
    void corpusCatalogService
      .getCatalog()
      .then((catalog) => {
        if (!isCancelled) {
          setCorpusCatalog(catalog)
        }
      })
      .catch(() => {
        if (!isCancelled) {
          setCorpusCatalog([])
        }
      })
    return () => {
      isCancelled = true
    }
  }, [isSkillEntry, corpusCatalog])

  // 首进 Tour：空态引导渲染完成后延迟打开，确保 target 元素已挂载；
  // 每个一级 skillId 只展示一次，关闭（含遮罩点击）即写 seen 标记。
  useEffect(() => {
    if (!isSkillEntry || tourSkillId === null || skillTourSteps === undefined) {
      return
    }
    if (skillTourSteps.length === 0 || detailModel.messages.length > 0) {
      return
    }
    if (detailModel.messagePhase === 'loading') {
      return
    }
    const seenKey = `chat-tour-seen:${tourSkillId}`
    if (Taro.getStorageSync(seenKey) === '1') {
      return
    }
    const timer = setTimeout(() => {
      setIsSkillTourOpen(true)
    }, 400)
    return () => {
      clearTimeout(timer)
    }
  }, [
    isSkillEntry,
    tourSkillId,
    skillTourSteps,
    detailModel.messages.length,
    detailModel.messagePhase,
  ])

  const closeSkillTour = useCallback(() => {
    setIsSkillTourOpen(false)
    if (tourSkillId !== null) {
      Taro.setStorageSync(`chat-tour-seen:${tourSkillId}`, '1')
    }
  }, [tourSkillId])

  const injectDraft = useCallback((text: string) => {
    const content = text.trim()
    if (content.length === 0) {
      return
    }
    draftSeedSeqRef.current += 1
    setDraftSeed({ text: content, seq: draftSeedSeqRef.current })
  }, [])

  const pressGuideStep = useCallback(
    (prompt: string) => {
      injectDraft(prompt)
    },
    [injectDraft],
  )

  // 目录条目点击：预置 lang/discipline/document 参数并注入草稿，
  // 发送时 SOP 级联自动跳过前三步直达深度选择。
  const pressCatalogItem = useCallback(
    (selection: { params: Record<string, unknown>; draft: string }) => {
      pageStore.getState().mergeConfirmedParams(selection.params)
      injectDraft(selection.draft)
    },
    [injectDraft, pageStore],
  )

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
        result.accepted &&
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

  const handleFormSubmit = (messageId: string, values: Record<string, string>) => {
    const formMessage = detailModel.messages.find((item) => item.id === messageId)
    const formFields =
      formMessage?.render.kind === 'form' ? formMessage.render.fields : ([] as const)
    // cascade 字段的 JSON 路径先按 levels 展开为 params 键，再统一过滤
    const expandedValues = expandCascadeFormValues(formFields, values)
    const pickedParams = pickSkillParams(skillParamsSchema, expandedValues)
    if (Object.keys(pickedParams).length > 0) {
      pageStore.getState().mergeConfirmedParams(pickedParams)
    }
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
      composerPlaceholder: presetSkill?.placeholder,
      isSkillEntry,
      entryGreeting: presetSkill?.greeting,
      skillTourSteps: presetSkill?.tourSteps ?? [],
      isSkillTourOpen,
      corpusCatalog,
      draftSeed,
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
      resolveFormOptions,
      closeSkillTour,
      handleVoiceSubmit,
      pressGuideStep,
      pressCatalogItem,
      handleFormSubmit,
      resolveMessageActions,
      handleMessageAction,
      stopGeneration,
    },
  }
}
