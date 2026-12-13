export default defineAppConfig({
  pages: ['pages/login/index', 'pages/chat/index', 'pages/skills/index', 'pages/me/index'],
  subPackages: [
    {
      root: 'package-chat',
      pages: ['pages/chat/detail'],
    },
    {
      root: 'package-mine',
      pages: ['pages/skills/detail', 'pages/me/about/index', 'pages/me/about/model-settings/index'],
    },
  ],
  preloadRule: {
    'pages/chat/index': {
      network: 'all',
      packages: ['package-chat'],
    },
  },
  lazyCodeLoading: 'requiredComponents',
  window: {
    backgroundTextStyle: 'light',
    navigationBarBackgroundColor: '#f6f8f7',
    navigationBarTitleText: 'AI 聊天助手',
    navigationBarTextStyle: 'black',
    backgroundColor: '#f6f8f7',
  },
  tabBar: {
    custom: true,
    color: '#6f7d78',
    selectedColor: '#087f68',
    backgroundColor: '#ffffff',
    list: [
      {
        pagePath: 'pages/chat/index',
        iconPath: 'assets/tabbar/chat.png',
        selectedIconPath: 'assets/tabbar/chat-active.png',
        text: '对话',
      },
      {
        pagePath: 'pages/skills/index',
        iconPath: 'assets/tabbar/skills.png',
        selectedIconPath: 'assets/tabbar/skills-active.png',
        text: '技能',
      },
      {
        pagePath: 'pages/me/index',
        iconPath: 'assets/tabbar/me.png',
        selectedIconPath: 'assets/tabbar/me-active.png',
        text: '我的',
      },
    ],
  },
})
