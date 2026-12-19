import Taro, { useDidShow } from '@tarojs/taro'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { AppError } from '@/shared/lib/errors'
import { useRequireAuth } from '@/shared/auth/auth-hooks'
import { resolveChatSkillPreset } from '@/shared/config/chat-skills'
import { useSkillCatalogStore } from '@/shared/skills/skill-catalog.store'
import type { ChatVoiceMessage } from '@/shared/ui/chat/models/chat-composer.model'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'

import {
  composeDocumentMessage,
  DOCUMENT_PICK_EXTENSIONS,
  FILE_ATTACH_SKILL_IDS,
  imageFileNameFromPath,
  splitDocumentText,
} from '../models/chat-document.model'
import {
  buildTranslationJobPanelModel,
  isPdfJobTranslationSupported,
  isTranslationJobTerminal,
  resolveTranslationDocType,
  shouldFetchTranslationPageDetail,
  type ChatTranslationJobDetail,
  type ChatTranslationPageDetail,
} from '../models/chat-translation-job.model'
import {
  parseChatPanelEntry,
  resolveEntryConversationId,
  type ChatPanelEntryContext,
} from '../models/chat-entry.model'
import { composeFormSubmitText, pickSkillParams } from '../models/chat-params.model'
import { chatService } from '../services/chat.service'
import { fileService } from '../services/file.service'
import { translationService } from '../services/translation.service'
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

const FILE_NAME_PARAM_KEY = 'file_name'
const RUN_SETTLE_POLL_MS = 1500
const RUN_SETTLE_TIMEOUT_MS = 8 * 60_000
const RUN_TERMINAL_PHASES: ReadonlySet<string> = new Set(['completed', 'failed', 'cancelled'])

interface PickedAttachment {
  path: string
  name: string
}

/** 附件来源二选一：微信聊天文件（文档）或本地相册/拍摄（图片，后端视觉转录） */
async function pickAttachmentFile(): Promise<PickedAttachment | null> {
  let tapIndex: number
  try {
    const sheet = await Taro.showActionSheet({
      itemList: [CHAT_DETAIL_PAGE_COPY.attachFromWeChat, CHAT_DETAIL_PAGE_COPY.attachFromAlbum],
    })
    tapIndex = sheet.tapIndex
  } catch {
    return null
  }
  try {
    if (tapIndex === 0) {
      const chosen = await Taro.chooseMessageFile({
        count: 1,
        type: 'file',
        extension: DOCUMENT_PICK_EXTENSIONS,
      })
      const file = chosen.tempFiles[0]
      return file === undefined ? null : { path: file.path, name: file.name }
    }
    const media = await Taro.chooseMedia({
      count: 1,
      mediaType: ['image'],
      sourceType: ['album', 'camera'],
    })
    const file = media.tempFiles[0]
    return file === undefined
      ? null
      : { path: file.tempFilePath, name: imageFileNameFromPath(file.tempFilePath) }
  } catch {
    return null
  }
}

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
    params: Record<string, unknown>
  } | null>(null)
  const [translationJobId, setTranslationJobId] = useState<string | null>(null)
  const [translationJob, setTranslationJob] = useState<ChatTranslationJobDetail | null>(null)
  const [translationPageDetails, setTranslationPageDetails] = useState<
    Record<number, ChatTranslationPageDetail>
  >({})
  const [translationExpandedPages, setTranslationExpandedPages] = useState<Record<number, boolean>>(
    {},
  )
  const [isTranslationDownloading, setIsTranslationDownloading] = useState(false)
  const translationPageDetailsRef = useRef<Record<number, ChatTranslationPageDetail>>({})
  let effectiveSkill: { skillId: string | null; subSkillId: string | null }
  if (entry.kind === 'new') {
    effectiveSkill = { skillId: entry.skillId, subSkillId: entry.subSkillId }
  } else if (historySkill !== null && historySkill.conversationId === entry.conversationId) {
    effectiveSkill = { skillId: historySkill.skillId, subSkillId: historySkill.subSkillId }
  } else {
    effectiveSkill = { skillId: null, subSkillId: null }
  }
  const isSkillEntry = entry.kind === 'new' && entry.skillId !== null
  // 通用聊天（无技能绑定）与文档类技能允许附件；其余技能会话隐藏入口
  const canAttachFile =
    effectiveSkill.skillId === null || FILE_ATTACH_SKILL_IDS.includes(effectiveSkill.skillId)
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
            params: conversation.skillParams ?? {},
          })
        })
        .catch(() => {
          // 会话技能解析失败不阻断聊天；发送时后端仍按会话绑定兜底
        })
      return
    }
    chatController.startNewConversation()
  })

  const resetTranslationJobState = useCallback(() => {
    translationPageDetailsRef.current = {}
    setTranslationJobId(null)
    setTranslationJob(null)
    setTranslationPageDetails({})
    setTranslationExpandedPages({})
    setIsTranslationDownloading(false)
  }, [])

  useEffect(() => {
    if (translationJobId === null) {
      return
    }
    const pollState = { isCancelled: false }
    let timer: ReturnType<typeof setTimeout> | undefined
    const poll = async () => {
      try {
        const job = await translationService.getJob(translationJobId)
        const neededPageNos = job.pages
          .filter((page) =>
            shouldFetchTranslationPageDetail(
              page.status,
              translationPageDetailsRef.current[page.pageNo]?.status,
            ),
          )
          .map((page) => page.pageNo)
        const details =
          neededPageNos.length > 0
            ? await Promise.all(
                neededPageNos.map(async (pageNo) => {
                  try {
                    return await translationService.getPage(translationJobId, pageNo)
                  } catch {
                    return null
                  }
                }),
              )
            : []
        if (pollState.isCancelled) {
          return
        }
        setTranslationJob(job)
        if (details.length > 0) {
          const next = { ...translationPageDetailsRef.current }
          for (const detail of details) {
            if (detail !== null) {
              next[detail.pageNo] = detail
            }
          }
          translationPageDetailsRef.current = next
          setTranslationPageDetails(next)
        }
        if (!isTranslationJobTerminal(job.status)) {
          timer = setTimeout(() => {
            void poll()
          }, 2000)
        }
      } catch (error) {
        if (pollState.isCancelled) {
          return
        }
        if (error instanceof AppError && error.statusCode === 404) {
          resetTranslationJobState()
          return
        }
        timer = setTimeout(() => {
          void poll()
        }, 5000)
      }
    }
    void poll()
    return () => {
      pollState.isCancelled = true
      if (timer !== undefined) {
        clearTimeout(timer)
      }
    }
  }, [resetTranslationJobState, translationJobId])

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

  const startTranslationJob = async (picked: PickedAttachment, params: Record<string, unknown>) => {
    const docType =
      params.doc_type ??
      (effectiveSkill.subSkillId === 'translate-medical' ? '医学文献' : undefined)
    try {
      await Taro.showLoading({
        title: CHAT_DETAIL_PAGE_COPY.translationJobCreating,
        mask: true,
      })
      const job = await translationService.createJob(
        picked.path,
        picked.name,
        resolveTranslationDocType(docType),
      )
      Taro.hideLoading()
      resetTranslationJobState()
      setTranslationJobId(job.id)
      void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.translationJobCreated, icon: 'none' })
    } catch (error) {
      Taro.hideLoading()
      const message =
        error instanceof Error ? error.message : CHAT_DETAIL_PAGE_COPY.translationJobCreateFailed
      void Taro.showToast({ title: message, icon: 'none' })
    }
  }

  const handleAttachFile = () => {
    if (user === null || isChatRunBusy(detailModel.runPhase)) {
      return
    }
    void (async () => {
      const picked = await pickAttachmentFile()
      if (picked === null) {
        return
      }
      const persistedParams =
        entry.kind === 'history' && historySkill?.conversationId === entry.conversationId
          ? historySkill.params
          : {}
      const mergedSkillParams = {
        ...persistedParams,
        ...pageStore.getState().confirmedParams,
      }
      if (/\.pdf$/i.test(picked.name) && isPdfJobTranslationSupported(mergedSkillParams)) {
        await startTranslationJob(picked, mergedSkillParams)
        return
      }
      let parsed: Awaited<ReturnType<typeof fileService.parseDocument>>
      try {
        await Taro.showLoading({ title: CHAT_DETAIL_PAGE_COPY.docParsing, mask: true })
        parsed = await fileService.parseDocument(picked.path, picked.name)
      } catch (error) {
        Taro.hideLoading()
        const message =
          error instanceof Error ? error.message : CHAT_DETAIL_PAGE_COPY.docParseFailed
        void Taro.showToast({ title: message, icon: 'none' })
        return
      }
      Taro.hideLoading()
      if (parsed.extraction === 'ocr') {
        void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.docOcrNotice, icon: 'none' })
      }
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

  const toggleTranslationPage = (pageNo: number) => {
    setTranslationExpandedPages((current) => ({
      ...current,
      [pageNo]: current[pageNo] !== true,
    }))
  }

  const downloadTranslationArtifact = () => {
    if (translationJob === null) {
      return
    }
    void (async () => {
      setIsTranslationDownloading(true)
      try {
        const tempPath = await translationService.downloadArtifact(translationJob.id)
        await Taro.openDocument({ filePath: tempPath, fileType: 'docx', showMenu: true })
        void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.exportOpened, icon: 'none' })
      } catch {
        void Taro.showToast({
          title: CHAT_DETAIL_PAGE_COPY.translationJobDownloadFailed,
          icon: 'none',
        })
      } finally {
        setIsTranslationDownloading(false)
      }
    })()
  }

  const dismissTranslationJob = () => {
    resetTranslationJobState()
  }

  const activityLabel = resolveChatActivityLabel(detailModel.runPhase, detailModel.isRunToolActive)
  const chatMessages = appendPendingThinkingMessage(
    toChatMessages(detailModel.messages, activityLabel),
    isAwaitingReply || detailModel.runPhase === 'submitting' || detailModel.runPhase === 'queued',
    activityLabel,
  )
  const translationJobPanel = useMemo(
    () =>
      translationJob === null
        ? null
        : buildTranslationJobPanelModel({
            job: translationJob,
            pageDetails: translationPageDetails,
            expandedPages: new Set(
              Object.entries(translationExpandedPages)
                .filter(([, expanded]) => expanded)
                .map(([pageNo]) => Number(pageNo)),
            ),
            isDownloading: isTranslationDownloading,
          }),
    [isTranslationDownloading, translationExpandedPages, translationJob, translationPageDetails],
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
      translationJobPanel,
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
      toggleTranslationPage,
      downloadTranslationArtifact,
      dismissTranslationJob,
    },
  }
}
