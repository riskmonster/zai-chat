export default defineAppConfig({
  pages: ['pages/login/index', 'pages/chat/index', 'pages/skills/index', 'pages/me/index'],
  subPackages: [
    {
      root: 'package-chat',
      pages: ['pages/chat/detail'],
    },
    {
      root: 'package-mine',
      pages: ['pages/skills/detail', 'pages/me/about/index', 'pages/me/privacy/index'],
    },
  ],
  preloadRule: {
    'pages/chat/index': {
      network: 'all',
      packages: ['package-chat'],
    },
  },
  lazyCodeLoading: 'requiredComponents',
  permission: {
    'scope.record': {
      desc: '用于按住说话录制语音消息',
    },
  },
  window: {
    backgroundTextStyle: 'light',
    navigationBarBackgroundColor: '#f6f8f7',
    navigationBarTitleText: 'AI 聊天助手',
    navigationBarTextStyle: 'black',
    backgroundColor: '#f6f8f7',
  },
})
