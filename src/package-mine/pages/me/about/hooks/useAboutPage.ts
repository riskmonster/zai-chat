import { useEffect, useState } from 'react'
import { Router } from 'tarojs-router-next'

import { toAppError } from '@/shared/lib/errors'
import { useRequireAuth } from '@/shared/auth/auth-hooks'

import {
  ABOUT_CHAT_ENTRY,
  ABOUT_PAGE_COPY,
  type AboutPageController,
  type AboutPageStatus,
} from '../models/about-page.model'
import { fetchAboutInfo, type AboutInfo } from '../services/about.service'

const EMPTY_ABOUT: AboutInfo = { name: '', version: '', description: '', content: '' }

interface AboutPageState {
  status: AboutPageStatus
  about: AboutInfo
  errorMessage: string
}

export function useAboutPage(): AboutPageController {
  useRequireAuth()
  const [state, setState] = useState<AboutPageState>({
    status: 'loading',
    about: EMPTY_ABOUT,
    errorMessage: '',
  })
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let isCancelled = false
    setState((current) => ({ ...current, status: 'loading', errorMessage: '' }))
    fetchAboutInfo()
      .then((about) => {
        if (!isCancelled) {
          setState({ status: 'ready', about, errorMessage: '' })
        }
      })
      .catch((error: unknown) => {
        if (!isCancelled) {
          setState({
            status: 'error',
            about: EMPTY_ABOUT,
            errorMessage: toAppError(error, 'REQUEST_FAILED').message || ABOUT_PAGE_COPY.loadFailed,
          })
        }
      })
    return () => {
      isCancelled = true
    }
  }, [reloadKey])

  return {
    model: {
      status: state.status,
      title: state.about.name,
      description: state.about.description,
      version: state.about.version.length > 0 ? `v${state.about.version}` : '',
      content: state.about.content,
      versionNote: ABOUT_PAGE_COPY.versionNote,
      errorMessage: state.errorMessage,
    },
    actions: {
      retry: () => {
        setReloadKey((key) => key + 1)
      },
      openAssistantChat: () => {
        void Router.navigate(
          { url: ABOUT_CHAT_ENTRY.url },
          { params: { ...ABOUT_CHAT_ENTRY.params } },
        )
      },
    },
  }
}
