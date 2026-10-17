export type NavSection = 'monitoring' | 'settings';

export interface NavItem {
  labelKey: string;
  icon: string;
  route: string;
}

export interface NavSectionConfig {
  titleKey: string;
  icon: string;
  items: NavItem[];
}

export const NAV_SECTIONS: Record<NavSection, NavSectionConfig> = {
  monitoring: {
    titleKey: 'nav.sectionMonitoring',
    icon: 'pi pi-shield',
    items: [
      { labelKey: 'nav.dashboard', icon: 'pi pi-th-large', route: '/monitoring/dashboard' },
      { labelKey: 'nav.projects', icon: 'pi pi-folder', route: '/monitoring/projects' },
      { labelKey: 'nav.endpoints', icon: 'pi pi-sitemap', route: '/monitoring/endpoints' },
      { labelKey: 'nav.cronJobs', icon: 'pi pi-clock', route: '/monitoring/cron-jobs' },
      { labelKey: 'nav.checkRuns', icon: 'pi pi-list-check', route: '/monitoring/check-runs' },
    ],
  },
  settings: {
    titleKey: 'nav.sectionSettings',
    icon: 'pi pi-cog',
    items: [
      { labelKey: 'nav.settingsGeneral', icon: 'pi pi-sliders-h', route: '/settings/general' },
      { labelKey: 'nav.settingsMonitoring', icon: 'pi pi-heart', route: '/settings/monitoring' },
      {
        labelKey: 'nav.settingsNotifications',
        icon: 'pi pi-bell',
        route: '/settings/notifications',
      },
      { labelKey: 'nav.settingsSecurity', icon: 'pi pi-lock', route: '/settings/security' },
      { labelKey: 'nav.settingsData', icon: 'pi pi-folder-open', route: '/settings/data' },
      { labelKey: 'nav.settingsAbout', icon: 'pi pi-info-circle', route: '/settings/about' },
    ],
  },
};
