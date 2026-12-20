import Taro, { useDidShow } from '@tarojs/taro'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/shared/auth/auth-hooks'
import { resolveChatSkillPreset } from '@/shared/config/chat-skills'
import { useSkillCatalogStore } from '@/shared/skills/skill-catalog.store'
import type { ChatVoiceMessage } from '@/shared/ui/chat/models/chat-composer.model'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'

import {
  DOCUMENT_PICK_EXTENSIONS,
  FILE_ATTACH_SKILL_IDS,
  imageFileNameFromPath,
} from '../models/chat-document.model'
import {
  buildTranslationJobPanelModel,
  isTranslationJobTerminal,
  shouldFetchTranslationPageDetail,
  type ChatTranslationJobDetail,
  type ChatTranslationJobEvent,
  type ChatTranslationPageDetail,
} from '../models/chat-translation-job.model'
import {
  parseChatPanelEntry,
  resolveEntryConversationId,
  type ChatPanelEntryContext,
} from '../models/chat-entry.model'
import { composeFormSubmitText, pickSkillParams } from '../models/chat-params.model'
import { selectMessages } from '../models/chat-selectors'
import type { ChatTranslationJobRef, MessageAttachmentRef } from '../models/chat-types'
import { chatService } from '../services/chat.service'
import { fileService } from '../services/file.service'
import { translationService } from '../services/translation.service'
import { streamJobEvents, type StreamConnection } from '../services/translation-stream.service'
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
  type ChatMessageExtra,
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

const MAX_PENDING_ATTACHMENTS = 10

interface PickedAttachment {
  path: string
  name: string
}

/** 翻译任务在页面内的实时状态：SSE 事件 + getJob 回读合并 */
interface TranslationJobLiveState {
  fileName: string
  status: string
  artifactFileId: string | null
  errorMessage: string | null
  detail: ChatTranslationJobDetail | null
  pageDetails: Record<number, ChatTranslationPageDetail>
  expandedPages: Record<number, boolean>
  isCancelling: boolean
  isDownloading: boolean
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
  // 领域消息原文：附件/翻译任务卡片的 content 只在领域层可见
  const domainMessages = useChatStore((state) => selectMessages(state, conversationId))
  // history 入口的技能上下文由会话记录解析（会话维度持久化 skillId/subSkillId）；
  // 加载完成前按 null 处理，发送时由后端按会话绑定兜底。
  const [historySkill, setHistorySkill] = useState<{
    conversationId: string
    skillId: string | null
    subSkillId: string | null
    params: Record<string, unknown>
  } | null>(null)
  // 待发送附件：选择后先 upload 拿 fileId，发送时随消息 attachmentIds 提交
  const [pendingAttachments, setPendingAttachments] = useState<MessageAttachmentRef[]>([])
  const [isUploadingAttachment, setIsUploadingAttachment] = useState(false)
  // 翻译任务实时状态：jobId → 详情/页详情/展开态；SSE 驱动，历史消息回读时懒加载
  const [jobStates, setJobStates] = useState<Record<string, TranslationJobLiveState>>({})
  const jobStatesRef = useRef<Record<string, TranslationJobLiveState>>({})
  const jobConnectionsRef = useRef(new Map<string, StreamConnection>())
  const pageDetailFetchesRef = useRef(new Set<string>())
  const jobStatesVersionRef = useRef(0)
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

  const bumpJobStates = useCallback(() => {
    jobStatesVersionRef.current += 1
    setJobStates({ ...jobStatesRef.current })
  }, [])

  const patchJobState = useCallback(
    (jobId: string, patch: Partial<TranslationJobLiveState>) => {
      const current = jobStatesRef.current[jobId]
      if (current === undefined) {
        return
      }
      jobStatesRef.current[jobId] = { ...current, ...patch }
      bumpJobStates()
    },
    [bumpJobStates],
  )

  const finalizeTranslationJob = useCallback(
    async (jobId: string) => {
      jobConnectionsRef.current.get(jobId)?.abort()
      jobConnectionsRef.current.delete(jobId)
      try {
        const detail = await translationService.getJob(jobId)
        const current = jobStatesRef.current[jobId]
        if (current !== undefined) {
          jobStatesRef.current[jobId] = {
            ...current,
            detail,
            status: detail.status,
            errorMessage: detail.errorMessage,
          }
          bumpJobStates()
        }
      } catch {
        // 终态回读失败不阻断；消息内容里的状态由后端回写兜底
      }
      if (conversationId !== null) {
        void chatController.loadMessages(conversationId)
      }
    },
    [bumpJobStates, chatController, conversationId],
  )

  const handleJobEvent = useCallback(
    (jobId: string, event: ChatTranslationJobEvent) => {
      const state = jobStatesRef.current[jobId]
      if (state === undefined) {
        return
      }
      if (event.type === 'job') {
        const patch: Partial<TranslationJobLiveState> = { status: event.data.status }
        if (event.data.artifactFileId !== undefined && event.data.artifactFileId !== null) {
          patch.artifactFileId = event.data.artifactFileId
        }
        jobStatesRef.current[jobId] = { ...state, ...patch }
        bumpJobStates()
        if (isTranslationJobTerminal(event.data.status)) {
          void finalizeTranslationJob(jobId)
        }
        return
      }
      // page 事件：就地更新页状态，避免整任务回读
      const detail = state.detail
      if (detail === null) {
        return
      }
      const pageIndex = detail.pages.findIndex((page) => page.pageNo === event.data.pageNo)
      const currentPage = pageIndex >= 0 ? detail.pages[pageIndex] : undefined
      if (currentPage === undefined) {
        return
      }
      const pages = [...detail.pages]
      pages[pageIndex] = { ...currentPage, status: event.data.status }
      const nextState: TranslationJobLiveState = {
        ...state,
        detail: { ...detail, pages },
      }
      // 页原子内容快照：事件内联 translatedBlocks 时直接写入详情缓存，
      // 后续事件（verify/proofread 终稿）按到达顺序覆盖，天然 latest-wins。
      const blocks = event.data.translatedBlocks
      if (blocks !== null && blocks !== undefined && blocks.length > 0) {
        const existingDetail = state.pageDetails[event.data.pageNo]
        nextState.pageDetails = {
          ...state.pageDetails,
          [event.data.pageNo]: {
            pageNo: event.data.pageNo,
            status: event.data.status,
            attempts: existingDetail?.attempts ?? currentPage.attempts,
            translatedBlocks: blocks,
            errorCode: event.data.errorCode ?? null,
            errorMessage: existingDetail?.errorMessage ?? null,
          },
        }
      } else if (
        // 旧任务/事件缺内容时：终态页回退 getPage 拉取，按页去重
        (event.data.status === 'succeeded' ||
          event.data.status === 'needs_review' ||
          event.data.status === 'failed') &&
        state.pageDetails[event.data.pageNo]?.status !== event.data.status
      ) {
        const fetchKey = `${jobId}:${String(event.data.pageNo)}`
        if (!pageDetailFetchesRef.current.has(fetchKey)) {
          pageDetailFetchesRef.current.add(fetchKey)
          void translationService
            .getPage(jobId, event.data.pageNo)
            .then((pageDetail) => {
              const current = jobStatesRef.current[jobId]
              if (current === undefined) {
                return
              }
              current.pageDetails = {
                ...current.pageDetails,
                [event.data.pageNo]: pageDetail,
              }
              bumpJobStates()
            })
            .catch(() => {
              pageDetailFetchesRef.current.delete(fetchKey)
            })
        }
      }
      jobStatesRef.current[jobId] = nextState
      bumpJobStates()
    },
    [bumpJobStates, finalizeTranslationJob],
  )

  const openJobEventStream = useCallback(
    (jobId: string) => {
      if (jobConnectionsRef.current.has(jobId)) {
        return
      }
      const connection = streamJobEvents({
        jobId,
        onEvent: (event) => {
          handleJobEvent(jobId, event)
        },
        onError: () => {
          jobConnectionsRef.current.delete(jobId)
          void finalizeTranslationJob(jobId)
        },
        onComplete: () => {
          jobConnectionsRef.current.delete(jobId)
        },
      })
      jobConnectionsRef.current.set(jobId, connection)
    },
    [finalizeTranslationJob, handleJobEvent],
  )

  const ensureTranslationJob = useCallback(
    async (jobRef: ChatTranslationJobRef) => {
      if (jobStatesRef.current[jobRef.jobId] !== undefined) {
        return
      }
      jobStatesRef.current[jobRef.jobId] = {
        fileName: jobRef.fileName,
        status: jobRef.status,
        artifactFileId: jobRef.artifactFileId ?? null,
        errorMessage: null,
        detail: null,
        pageDetails: {},
        expandedPages: {},
        isCancelling: false,
        isDownloading: false,
      }
      bumpJobStates()
      try {
        const detail = await translationService.getJob(jobRef.jobId)
        const current = jobStatesRef.current[jobRef.jobId]
        if (current === undefined) {
          return
        }
        jobStatesRef.current[jobRef.jobId] = {
          ...current,
          detail,
          status: detail.status,
          errorMessage: detail.errorMessage,
        }
        bumpJobStates()
        if (!isTranslationJobTerminal(detail.status)) {
          openJobEventStream(jobRef.jobId)
        }
      } catch {
        patchJobState(jobRef.jobId, {
          errorMessage: CHAT_DETAIL_PAGE_COPY.translationJobCreateFailed,
        })
      }
    },
    [bumpJobStates, openJobEventStream, patchJobState],
  )

  // 消息里的 translation_jobs 卡片驱动任务加载：历史回读与新发送统一入口
  useEffect(() => {
    for (const message of domainMessages) {
      if (message.content.type !== 'translation_jobs') {
        continue
      }
      for (const job of message.content.result.jobs) {
        void ensureTranslationJob(job)
      }
    }
  }, [domainMessages, ensureTranslationJob])

  // 离开页面时关闭全部 job SSE 连接；重进由消息扫描重新建立
  useEffect(() => {
    const connections = jobConnectionsRef.current
    return () => {
      for (const connection of connections.values()) {
        connection.abort()
      }
      connections.clear()
    }
  }, [])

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
      const attachmentIds =
        pendingAttachments.length > 0
          ? pendingAttachments.map((attachment) => attachment.fileId)
          : undefined
      const result = await chatController.sendText(scopeId, text, effectiveSkill.skillId, {
        subSkillId: effectiveSkill.subSkillId,
        params: Object.keys(mergedParams).length > 0 ? mergedParams : undefined,
        attachmentIds,
      })
      if (result.accepted) {
        setPendingAttachments([])
      }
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
    if (user === null || isChatRunBusy(detailModel.runPhase) || isUploadingAttachment) {
      return
    }
    void (async () => {
      const picked = await pickAttachmentFile()
      if (picked === null) {
        return
      }
      if (pendingAttachments.length >= MAX_PENDING_ATTACHMENTS) {
        void Taro.showToast({
          title: CHAT_DETAIL_PAGE_COPY.attachLimitReached,
          icon: 'none',
        })
        return
      }
      setIsUploadingAttachment(true)
      try {
        await Taro.showLoading({
          title: CHAT_DETAIL_PAGE_COPY.attachUploading,
          mask: true,
        })
        const uploaded = await fileService.uploadAttachment(picked.path, picked.name)
        Taro.hideLoading()
        setPendingAttachments((current) => [
          ...current,
          { fileId: uploaded.id, fileName: uploaded.fileName, kind: uploaded.kind },
        ])
      } catch (error) {
        Taro.hideLoading()
        const message =
          error instanceof Error ? error.message : CHAT_DETAIL_PAGE_COPY.attachUploadFailed
        void Taro.showToast({ title: message, icon: 'none' })
      } finally {
        setIsUploadingAttachment(false)
      }
    })()
  }

  const removePendingAttachment = (index: number) => {
    setPendingAttachments((current) => current.filter((_, itemIndex) => itemIndex !== index))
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

  const toggleTranslationJobPage = (jobId: string, pageNo: number) => {
    const state = jobStatesRef.current[jobId]
    if (state === undefined) {
      return
    }
    const isExpanded = state.expandedPages[pageNo] !== true
    state.expandedPages = { ...state.expandedPages, [pageNo]: isExpanded }
    const page = state.detail?.pages.find((item) => item.pageNo === pageNo)
    if (
      isExpanded &&
      page !== undefined &&
      shouldFetchTranslationPageDetail(page.status, state.pageDetails[pageNo]?.status)
    ) {
      void translationService
        .getPage(jobId, pageNo)
        .then((detail) => {
          const current = jobStatesRef.current[jobId]
          if (current === undefined) {
            return
          }
          current.pageDetails = { ...current.pageDetails, [pageNo]: detail }
          bumpJobStates()
        })
        .catch(() => {
          // 页详情拉取失败保留状态行，展开区回退错误文案
        })
    }
    bumpJobStates()
  }

  const cancelTranslationJob = (jobId: string) => {
    const state = jobStatesRef.current[jobId]
    if (state === undefined || state.isCancelling) {
      return
    }
    void (async () => {
      state.isCancelling = true
      bumpJobStates()
      try {
        const job = await translationService.cancelJob(jobId)
        state.status = job.status
        if (state.detail !== null) {
          state.detail = { ...state.detail, cancelRequested: job.cancelRequested }
        }
      } catch {
        void Taro.showToast({
          title: CHAT_DETAIL_PAGE_COPY.translationJobCancelFailed,
          icon: 'none',
        })
      } finally {
        state.isCancelling = false
        bumpJobStates()
      }
    })()
  }

  const downloadTranslationJob = (jobId: string) => {
    const state = jobStatesRef.current[jobId]
    if (state === undefined || state.isDownloading) {
      return
    }
    void (async () => {
      state.isDownloading = true
      bumpJobStates()
      try {
        const tempPath =
          state.artifactFileId !== null
            ? await fileService.downloadFile(state.artifactFileId)
            : await translationService.downloadArtifact(jobId)
        await Taro.openDocument({ filePath: tempPath, fileType: 'docx', showMenu: true })
        void Taro.showToast({ title: CHAT_DETAIL_PAGE_COPY.exportOpened, icon: 'none' })
      } catch {
        void Taro.showToast({
          title: CHAT_DETAIL_PAGE_COPY.translationJobDownloadFailed,
          icon: 'none',
        })
      } finally {
        state.isDownloading = false
        bumpJobStates()
      }
    })()
  }

  const activityLabel = resolveChatActivityLabel(detailModel.runPhase, detailModel.isRunToolActive)
  const chatMessages = appendPendingThinkingMessage(
    toChatMessages(detailModel.messages, activityLabel),
    isAwaitingReply || detailModel.runPhase === 'submitting' || detailModel.runPhase === 'queued',
    activityLabel,
  )
  const messageExtras = useMemo(() => {
    const extras: Record<string, ChatMessageExtra> = {}
    for (const message of domainMessages) {
      if (message.content.type === 'text') {
        const attachments = message.content.attachments ?? []
        if (attachments.length > 0) {
          extras[message.id] = {
            kind: 'attachments',
            items: attachments.map((attachment) => ({ fileName: attachment.fileName })),
          }
        }
        continue
      }
      if (message.content.type !== 'translation_jobs') {
        continue
      }
      extras[message.id] = {
        kind: 'translationJobs',
        jobs: message.content.result.jobs.map((jobRef) => {
          const state = jobStates[jobRef.jobId]
          const baseDetail: ChatTranslationJobDetail = state?.detail ?? {
            id: jobRef.jobId,
            filename: state?.fileName ?? jobRef.fileName,
            pageCount: 0,
            status: state?.status ?? jobRef.status,
            docType: 'other',
            errorCode: null,
            errorMessage: state?.errorMessage ?? null,
            cancelRequested: state?.detail?.cancelRequested ?? false,
            pages: [],
          }
          const panelJob: ChatTranslationJobDetail = {
            ...baseDetail,
            status: state?.status ?? baseDetail.status,
            errorMessage: state?.errorMessage ?? baseDetail.errorMessage,
          }
          return {
            jobId: jobRef.jobId,
            panel: buildTranslationJobPanelModel({
              job: panelJob,
              pageDetails: state?.pageDetails ?? {},
              expandedPages: new Set(
                Object.entries(state?.expandedPages ?? {})
                  .filter(([, expanded]) => expanded)
                  .map(([pageNo]) => Number(pageNo)),
              ),
              isCancelling: state?.isCancelling ?? false,
              isDownloading: state?.isDownloading ?? false,
            }),
          }
        }),
      }
    }
    return extras
  }, [domainMessages, jobStates])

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
      pendingAttachments: pendingAttachments.map((attachment) => ({
        fileName: attachment.fileName,
      })),
      messageExtras,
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
      removePendingAttachment,
      toggleTranslationJobPage,
      cancelTranslationJob,
      downloadTranslationJob,
    },
  }
}
