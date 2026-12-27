import Taro, { useDidShow } from '@tarojs/taro'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/shared/auth/auth-hooks'
import { resolveChatSkillPreset } from '@/shared/config/chat-skills'
import { useSkillCatalog } from '@/shared/skills/hooks/useSkillCatalog'
import type { ChatVoiceMessage } from '@/shared/ui/chat/models/chat-composer.model'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'
import type { ChatCatalogDiscipline } from '@/shared/ui/chat/entry-guide/models/chat-entry-guide.model'

import { imageFileNameFromPath, TRANSLATION_PICK_EXTENSIONS } from '../models/chat-document.model'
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
import { corpusCatalogService } from '../services/corpus-catalog.service'
import { selectMessages } from '../models/chat-selectors'
import type { ChatTranslationJobRef } from '../models/chat-types'
import { chatService } from '../services/chat.service'
import { translationService } from '../services/translation.service'
import { streamJobEvents, type StreamConnection } from '../services/translation-stream.service'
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

interface PickedTranslationFile {
  path: string
  name: string
}

/** 翻译任务在页面内的实时状态：SSE 事件 + getJob 回读合并 */
interface TranslationJobLiveState {
  fileName: string
  status: string
  errorMessage: string | null
  detail: ChatTranslationJobDetail | null
  pageDetails: Record<number, ChatTranslationPageDetail>
  expandedPages: Record<number, boolean>
  isCancelling: boolean
  isDownloading: boolean
}

/** 翻译文档来源二选一：微信聊天文件（PDF）或本地相册/拍摄（图片，后端转 PDF 复用管线） */
async function pickTranslationFile(): Promise<PickedTranslationFile | null> {
  let tapIndex: number
  try {
    const sheet = await Taro.showActionSheet({
      itemList: [
        CHAT_DETAIL_PAGE_COPY.translateFromWeChat,
        CHAT_DETAIL_PAGE_COPY.translateFromAlbum,
      ],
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
        extension: [...TRANSLATION_PICK_EXTENSIONS],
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
  const { skills: catalogSkills, refresh: refreshSkillCatalog } = useSkillCatalog()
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
  // 直传翻译任务：独立于消息的页面级任务列表；历史消息卡片仍走 messageExtras
  const [standaloneJobIds, setStandaloneJobIds] = useState<string[]>([])
  const [isUploadingDocument, setIsUploadingDocument] = useState(false)
  // 技能入口引导：语料目录（懒加载一次）+ 步骤点击的草稿注入序号
  const [corpusCatalog, setCorpusCatalog] = useState<readonly ChatCatalogDiscipline[] | undefined>(
    undefined,
  )
  // 草稿注入单轨：路由预填与引导步骤点击统一走 draftSeed（seq 单调递增）
  const [draftSeed, setDraftSeed] = useState<{ text: string; seq: number } | undefined>(() => {
    const prompt = entryContext.initialPrompt.trim()
    return prompt.length > 0 ? { text: prompt, seq: 1 } : undefined
  })
  const draftSeedSeqRef = useRef(1)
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

  const pressGuideStep = useCallback((prompt: string) => {
    const content = prompt.trim()
    if (content.length === 0) {
      return
    }
    draftSeedSeqRef.current += 1
    setDraftSeed({ text: content, seq: draftSeedSeqRef.current })
  }, [])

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

  const bootstrapTranslationJob = useCallback(
    async (jobId: string, fileName: string, status: string) => {
      if (jobStatesRef.current[jobId] !== undefined) {
        return
      }
      jobStatesRef.current[jobId] = {
        fileName,
        status,
        errorMessage: null,
        detail: null,
        pageDetails: {},
        expandedPages: {},
        isCancelling: false,
        isDownloading: false,
      }
      bumpJobStates()
      try {
        const detail = await translationService.getJob(jobId)
        // 经别名读取：避免 TS 将上方赋值的元素访问窄化为永不 undefined
        const states = jobStatesRef.current
        const current = states[jobId]
        if (current === undefined) {
          return
        }
        jobStatesRef.current[jobId] = {
          ...current,
          detail,
          status: detail.status,
          errorMessage: detail.errorMessage,
        }
        bumpJobStates()
        if (!isTranslationJobTerminal(detail.status)) {
          openJobEventStream(jobId)
        }
      } catch {
        patchJobState(jobId, {
          errorMessage: CHAT_DETAIL_PAGE_COPY.translationJobCreateFailed,
        })
      }
    },
    [bumpJobStates, openJobEventStream, patchJobState],
  )

  const ensureTranslationJob = useCallback(
    (jobRef: ChatTranslationJobRef) => {
      void bootstrapTranslationJob(jobRef.jobId, jobRef.fileName, jobRef.status)
    },
    [bootstrapTranslationJob],
  )

  // 消息里的 translation_jobs 卡片驱动任务加载：历史会话回读入口
  useEffect(() => {
    for (const message of domainMessages) {
      if (message.content.type !== 'translation_jobs') {
        continue
      }
      for (const job of message.content.result.jobs) {
        ensureTranslationJob(job)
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

  // 翻译文档直传：不发送聊天消息，上传后注册独立翻译任务，
  // 任务卡片渲染在消息区底部（translationJobPanels），SSE 驱动进度。
  const handleTranslateDocument = () => {
    if (user === null || isChatRunBusy(detailModel.runPhase) || isUploadingDocument) {
      return
    }
    void (async () => {
      const picked = await pickTranslationFile()
      if (picked === null) {
        return
      }
      setIsUploadingDocument(true)
      try {
        await Taro.showLoading({
          title: CHAT_DETAIL_PAGE_COPY.translationJobCreating,
          mask: true,
        })
        const job = await translationService.uploadDocument({
          filePath: picked.path,
          filename: picked.name,
        })
        Taro.hideLoading()
        setStandaloneJobIds((current) => [...current, job.id])
        void bootstrapTranslationJob(job.id, job.filename, job.status)
      } catch (error) {
        Taro.hideLoading()
        const message =
          error instanceof Error ? error.message : CHAT_DETAIL_PAGE_COPY.translationJobCreateFailed
        void Taro.showToast({ title: message, icon: 'none' })
      } finally {
        setIsUploadingDocument(false)
      }
    })()
  }

  const dismissTranslationJob = (jobId: string) => {
    setStandaloneJobIds((current) => current.filter((id) => id !== jobId))
    const state = jobStatesRef.current[jobId]
    if (state !== undefined && !isTranslationJobTerminal(state.status)) {
      void translationService.cancelJob(jobId).catch(() => {
        // 关闭卡片时静默取消非终态任务，失败不阻塞 UI
      })
    }
    const { [jobId]: _dismissed, ...remaining } = jobStatesRef.current
    jobStatesRef.current = remaining
    bumpJobStates()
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
        const tempPath = await translationService.downloadArtifact(jobId)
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
  const buildJobPanel = useCallback(
    (jobId: string, fallbackFileName: string, fallbackStatus: string) => {
      const state = jobStates[jobId]
      const baseDetail: ChatTranslationJobDetail = state?.detail ?? {
        id: jobId,
        filename: state?.fileName ?? fallbackFileName,
        pageCount: 0,
        status: state?.status ?? fallbackStatus,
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
        jobId,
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
    },
    [jobStates],
  )

  const messageExtras = useMemo(() => {
    const extras: Record<string, ChatMessageExtra> = {}
    for (const message of domainMessages) {
      if (message.content.type !== 'translation_jobs') {
        continue
      }
      extras[message.id] = {
        kind: 'translationJobs',
        jobs: message.content.result.jobs.map((jobRef) =>
          buildJobPanel(jobRef.jobId, jobRef.fileName, jobRef.status),
        ),
      }
    }
    return extras
  }, [domainMessages, buildJobPanel])

  const translationJobPanels = useMemo(
    () =>
      standaloneJobIds.map((jobId) => {
        const state = jobStates[jobId]
        return buildJobPanel(jobId, state?.fileName ?? '', state?.status ?? 'queued')
      }),
    [standaloneJobIds, jobStates, buildJobPanel],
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
      corpusCatalog,
      draftSeed,
      isDocumentTranslating: isUploadingDocument,
      translationJobPanels,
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
      pressGuideStep,
      handleTranslateDocument,
      handleFormSubmit,
      resolveMessageActions,
      handleMessageAction,
      stopGeneration,
      dismissTranslationJob,
      toggleTranslationJobPage,
      cancelTranslationJob,
      downloadTranslationJob,
    },
  }
}
