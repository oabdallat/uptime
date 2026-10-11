import { Component, forwardRef, Input, signal } from '@angular/core';
import { ControlValueAccessor, FormsModule, NG_VALUE_ACCESSOR } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { MessageService } from 'primeng/api';
import { InputTextModule } from 'primeng/inputtext';
import { TooltipModule } from 'primeng/tooltip';
import { ApiBridgeService } from '../../services/api-bridge.service';
import { toRepoRelativePath } from '../../utils/path.util';

@Component({
  selector: 'app-path-input',
  standalone: true,
  imports: [FormsModule, TranslatePipe, InputTextModule, TooltipModule],
  templateUrl: './path-input.component.html',
  styleUrl: './path-input.component.scss',
  providers: [
    {
      provide: NG_VALUE_ACCESSOR,
      useExisting: forwardRef(() => PathInputComponent),
      multi: true,
    },
  ],
})
export class PathInputComponent implements ControlValueAccessor {
  // #region DI
  readonly isDesktopMode: boolean;

  constructor(
    private readonly _bridge: ApiBridgeService,
    private readonly _messageService: MessageService,
    private readonly _translate: TranslateService,
  ) {
    this.isDesktopMode = this._bridge.isDesktopMode;
  }
  // #endregion

  // #region Inputs
  @Input() mode: 'directory' | 'file' | 'files' = 'file';
  @Input() fileTypes: string[] = [];
  @Input() placeholder = '';
  @Input() relativeTo: string | null = null;
  // #endregion

  // #region State
  value = signal('');
  disabled = false;
  // #endregion

  // #region ControlValueAccessor
  private _onChange: (value: string) => void = () => {};
  private _onTouched: () => void = () => {};

  writeValue(value: string | null): void {
    this.value.set(value ?? '');
  }

  registerOnChange(fn: (value: string) => void): void {
    this._onChange = fn;
  }

  registerOnTouched(fn: () => void): void {
    this._onTouched = fn;
  }

  setDisabledState(isDisabled: boolean): void {
    this.disabled = isDisabled;
  }
  // #endregion

  // #region Actions
  onInput(value: string): void {
    this.value.set(value);
    this._onChange(value);
  }

  clear(): void {
    this.onInput('');
    this._onTouched();
  }

  async browse(): Promise<void> {
    if (this.disabled) return;
    this._onTouched();

    try {
      if (this.mode === 'directory') {
        const picked = await this._bridge.pickDirectory(this.relativeTo);
        if (picked) this._apply(picked);
        return;
      }

      if (this.mode === 'file') {
        const picked = await this._bridge.pickFile(this.fileTypes, this.relativeTo);
        if (picked) this._apply(picked);
        return;
      }

      const picked = await this._bridge.pickFiles(this.fileTypes, this.relativeTo);
      if (picked?.length) {
        const joined = picked.map((p) => this._relativize(p)).join(', ');
        this.value.set(joined);
        this._onChange(joined);
      }
    } catch {
      // The desktop shell's native dialog call failed (e.g. a malformed
      // file-type filter) — without this, the button just looked like it did
      // nothing at all, with the only trace left in the Python-side log.
      this._messageService.add({
        severity: 'error',
        summary: this._translate.instant('common.pickerFailedTitle'),
        detail: this._translate.instant('common.pickerFailedMessage'),
      });
    }
  }
  // #endregion

  // #region Private
  private _apply(absolutePath: string): void {
    const relativized = this._relativize(absolutePath);
    this.value.set(relativized);
    this._onChange(relativized);
  }

  private _relativize(absolutePath: string): string {
    return this.relativeTo
      ? toRepoRelativePath(this.relativeTo, absolutePath)
      : absolutePath.replace(/\\/g, '/');
  }
  // #endregion
}
