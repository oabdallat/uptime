import { Injectable, signal } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

const STORAGE_KEY = 'uptime.language';
export const LANGUAGES = ['en', 'ar'] as const;
export type Language = (typeof LANGUAGES)[number];
const RTL_LANGUAGES: readonly Language[] = ['ar'];

@Injectable({ providedIn: 'root' })
export class LanguageService {
  // #region DI
  constructor(private readonly _translate: TranslateService) {
    this._translate.addLangs([...LANGUAGES]);
    this._translate.setFallbackLang('en');
  }
  // #endregion

  // #region State
  readonly current = signal<Language>(this._resolveInitialLanguage());
  // #endregion

  // #region Commands
  async initialize(): Promise<void> {
    await this._apply(this.current());
  }

  async set(language: Language): Promise<void> {
    this.current.set(language);
    localStorage.setItem(STORAGE_KEY, language);
    await this._apply(language);
  }
  // #endregion

  // #region Private
  private async _apply(language: Language): Promise<void> {
    await this._translate.use(language).toPromise();
    document.documentElement.lang = language;
    document.documentElement.dir = RTL_LANGUAGES.includes(language) ? 'rtl' : 'ltr';
  }

  private _resolveInitialLanguage(): Language {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored && (LANGUAGES as readonly string[]).includes(stored)) return stored as Language;
    return 'en';
  }
  // #endregion
}
