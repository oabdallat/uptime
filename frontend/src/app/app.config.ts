import { provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  ApplicationConfig,
  inject,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
} from '@angular/core';
import { provideAnimationsAsync } from '@angular/platform-browser/animations/async';
import { provideRouter, withHashLocation } from '@angular/router';
import { provideTranslateService } from '@ngx-translate/core';
import { provideTranslateHttpLoader } from '@ngx-translate/http-loader';
import { ConfirmationService, MessageService } from 'primeng/api';
import { providePrimeNG } from 'primeng/config';

import { routes } from './app.routes';
import { ApiBridgeService } from './core/services/api-bridge.service';
import { LanguageService } from './core/services/language.service';
import { FontSizeService } from './core/services/font-size.service';
import { ThemeService } from './core/services/theme.service';
import { errorInterceptor } from './core/interceptors/error.interceptor';
import { launchTokenInterceptor } from './core/interceptors/launch-token.interceptor';
import { lockedInterceptor } from './core/interceptors/locked.interceptor';
import { AppPreset } from './core/theme/app-preset';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideRouter(routes, withHashLocation()),
    provideHttpClient(
      withInterceptors([launchTokenInterceptor, lockedInterceptor, errorInterceptor]),
    ),
    provideAnimationsAsync(),
    providePrimeNG({
      theme: { preset: AppPreset, options: { darkModeSelector: '.app-dark', cssLayer: false } },
    }),
    provideTranslateService({
      loader: provideTranslateHttpLoader({ prefix: './assets/i18n/', suffix: '.json' }),
      fallbackLang: 'en',
    }),
    MessageService,
    ConfirmationService,
    provideAppInitializer(() => {
      const bridge = inject(ApiBridgeService);
      const language = inject(LanguageService);
      inject(ThemeService);
      inject(FontSizeService);
      return Promise.all([bridge.ready(), language.initialize()]);
    }),
  ],
};
