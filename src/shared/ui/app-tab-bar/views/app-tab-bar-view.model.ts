import type { AppTabBarModel, AppTabKey } from '../models/app-tab-bar.model'

export interface AppTabBarViewProps extends AppTabBarModel {
  onSelect: (key: AppTabKey) => void
}
