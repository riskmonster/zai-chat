import { translationsApi } from '@/shared/api/translations'
import type {
  TranslationJob as TranslationJobDto,
  TranslationJobDetail as TranslationJobDetailDto,
  TranslationPageDetail as TranslationPageDetailDto,
} from '@/shared/api/translations'

import type {
  ChatTranslationDocType,
  ChatTranslationJob,
  ChatTranslationJobDetail,
  ChatTranslationPageDetail,
} from '../models/chat-translation-job.model'

function toJob(dto: TranslationJobDto): ChatTranslationJob {
  return {
    id: dto.id,
    filename: dto.filename,
    pageCount: dto.pageCount,
    status: dto.status,
    docType: dto.docType,
    errorCode: dto.errorCode,
    errorMessage: dto.errorMessage,
    cancelRequested: dto.cancelRequested,
  }
}

function toJobDetail(dto: TranslationJobDetailDto): ChatTranslationJobDetail {
  return {
    ...toJob(dto),
    pages: dto.pages.map((page) => ({
      pageNo: page.pageNo,
      status: page.status,
      attempts: page.attempts,
    })),
  }
}

function toPageDetail(dto: TranslationPageDetailDto): ChatTranslationPageDetail {
  return {
    pageNo: dto.pageNo,
    status: dto.status,
    attempts: dto.attempts,
    translatedBlocks: dto.translatedBlocks,
    errorCode: dto.errorCode,
    errorMessage: dto.errorMessage,
  }
}

/** 翻译 job 薄路由：PDF 上传、状态轮询、页详情与 artifact 下载，不做领域加工 */
export const translationService = {
  async createJob(
    filePath: string,
    filename: string,
    docType: ChatTranslationDocType,
  ): Promise<ChatTranslationJob> {
    return toJob(await translationsApi.createJob(filePath, filename, docType))
  },

  async getJob(jobId: string): Promise<ChatTranslationJobDetail> {
    return toJobDetail(await translationsApi.getJob(jobId))
  },

  async cancelJob(jobId: string): Promise<ChatTranslationJob> {
    return toJob(await translationsApi.cancelJob(jobId))
  },

  async getPage(jobId: string, pageNo: number): Promise<ChatTranslationPageDetail> {
    return toPageDetail(await translationsApi.getPage(jobId, pageNo))
  },

  async downloadArtifact(jobId: string): Promise<string> {
    return translationsApi.downloadArtifact(jobId)
  },
}
