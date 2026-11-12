import { Component, OnInit, Signal, computed, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { merge } from 'rxjs';
import { MessageModule } from 'primeng/message';
import { SelectModule } from 'primeng/select';
import { SelectButtonModule } from 'primeng/selectbutton';
import { ToggleSwitchModule } from 'primeng/toggleswitch';
import { AutostartDto } from '../../../core/dtos/autostart.dto';
import { AutostartService } from '../../../core/services/autostart.service';
import { FONT_SIZES, FontSize, FontSizeService } from '../../../core/services/font-size.service';
import { LANGUAGES, Language, LanguageService } from '../../../core/services/language.service';
import { RuntimeService } from '../../../core/services/runtime.service';
import { ThemeService } from '../../../core/services/theme.service';

@Component({
  selector: 'app-settings-general',
  standalone: true,
  imports: [
    FormsModule,
    TranslatePipe,
    ToggleSwitchModule,
    MessageModule,
    SelectModule,
    SelectButtonModule,
  ],
  templateUrl: './general.component.html',
  styleUrl: './general.component.scss',
})
export class GeneralComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _autostartService: AutostartService,
    private readonly _translate: TranslateService,
    protected readonly runtime: RuntimeService,
    protected readonly theme: ThemeService,
    protected readonly language: LanguageService,
    protected readonly fontSize: FontSizeService,
  ) {
    const translationsVersion = signal(0);
    merge(this._translate.onLangChange, this._translate.onTranslationChange)
      .pipe(takeUntilDestroyed())
      .subscribe(() => translationsVersion.update((v) => v + 1));
    this.themeOptions = computed(() => {
      translationsVersion();
      return [
        { value: 'light', label: this._translate.instant('settings.themeLight') },
        { value: 'dark', label: this._translate.instant('settings.themeDark') },
      ];
    });
    this.fontSizeOptions = computed(() => {
      translationsVersion();
      return FONT_SIZES.map((value) => ({
        value,
        label: this._translate.instant(`settings.fontSize.${value}`),
      }));
    });
  }
  // #endregion

  // #region State
  readonly sizePx: Record<FontSize, number> = { small: 13, medium: 15.5, large: 18 };
  readonly currentTheme = computed(() => (this.theme.isDark() ? 'dark' : 'light'));
  autostart = signal<AutostartDto | null>(null);
  isSaving = signal(false);

  readonly themeOptions: Signal<{ value: string; label: string }[]>;
  readonly fontSizeOptions: Signal<{ value: FontSize; label: string }[]>;
  readonly languageOptions: { value: Language; label: string }[] = LANGUAGES.map((value) => ({
    value,
    label: value === 'ar' ? 'العربية' : 'English',
  }));
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    if (!this.runtime.hasAutostart()) return;
    this._autostartService.get().subscribe((autostart) => this.autostart.set(autostart));
  }
  // #endregion

  // #region Actions
  setTheme(value: string): void {
    this.theme.set(value === 'dark');
  }

  setFontSize(value: FontSize | null): void {
    if (value) this.fontSize.set(value);
  }

  setLanguage(value: Language): void {
    void this.language.set(value);
  }

  setAutostart(enabled: boolean): void {
    this.isSaving.set(true);
    this._autostartService.set({ enabled }).subscribe({
      next: (autostart) => {
        this.autostart.set(autostart);
        this.isSaving.set(false);
      },
      error: () => {
        this.autostart.update((current) => (current ? { ...current } : current));
        this.isSaving.set(false);
      },
    });
  }
  // #endregion
}
