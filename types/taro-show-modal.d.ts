export {}

declare module '@tarojs/taro' {
  namespace showModal {
    interface Option {
      editable?: boolean
      placeholderText?: string
    }

    interface SuccessCallbackResult {
      content?: string
    }
  }
}
