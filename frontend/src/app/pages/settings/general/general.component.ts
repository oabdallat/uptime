import { Component, OnInit, Signal, computed, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { merge } from 'rxjs';
import { MessageService } from 'primeng/api';
import { CheckboxModule } from 'primeng/checkbox';
import { MessageModule } from 'primeng/message';
import { SelectModule } from 'primeng/select';
import { SelectButtonModule } from 'primeng/selectbutton';
import { AutostartDto } from '../../../core/dtos/autostart.dto';
import { AutostartService } from '../../../core/services/autostart.service';
import { FONT_SIZES, FontSize, FontSizeService } from '../../../core/services/font-size.service';
import { LANGUAGES, Language, LanguageService } from '../../../core/services/language.service';
import { ThemeService } from '../../../core/services/theme.service';

@Component({
  selector: 'app-settings-general',
  standalone: true,
  imports: [
    FormsModule,
    TranslatePipe,
    CheckboxModule,
    MessageModule,
    SelectModule,
    SelectButtonModule,
  ],
  templateUrl: './general.component.html',
})
export class GeneralComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _autostartService: AutostartService,
    private readonly _messageService: MessageService,
    private readonly _translate: TranslateService,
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
        this._messageService.add({
          severity: 'success',
          summary: this._translate.instant('common.save'),
        });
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
