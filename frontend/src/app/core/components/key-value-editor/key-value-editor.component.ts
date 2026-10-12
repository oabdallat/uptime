import { Component, forwardRef, Input, signal } from '@angular/core';
import { ControlValueAccessor, FormsModule, NG_VALUE_ACCESSOR } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';

interface Row {
  key: string;
  value: string;
}

@Component({
  selector: 'app-key-value-editor',
  standalone: true,
  imports: [FormsModule, TranslatePipe, ButtonModule, InputTextModule],
  templateUrl: './key-value-editor.component.html',
  styleUrl: './key-value-editor.component.scss',
  providers: [
    {
      provide: NG_VALUE_ACCESSOR,
      useExisting: forwardRef(() => KeyValueEditorComponent),
      multi: true,
    },
  ],
})
export class KeyValueEditorComponent implements ControlValueAccessor {
  // #region Inputs
  @Input() keyPlaceholder = 'Key';
  @Input() valuePlaceholder = 'Value';
  // #endregion

  // #region State
  rows = signal<Row[]>([{ key: '', value: '' }]);
  disabled = false;
  // #endregion

  // #region ControlValueAccessor
  private _onChange: (value: Record<string, string>) => void = () => {};
  private _onTouched: () => void = () => {};

  writeValue(value: Record<string, string> | null): void {
    const entries = Object.entries(value ?? {});
    this.rows.set(
      entries.length
        ? entries.map(([key, val]) => ({ key, value: val }))
        : [{ key: '', value: '' }],
    );
  }

  registerOnChange(fn: (value: Record<string, string>) => void): void {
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
  onRowChange(): void {
    this._onTouched();
    this._emit();
  }

  addRow(): void {
    this.rows.update((rows) => [...rows, { key: '', value: '' }]);
  }

  removeRow(index: number): void {
    this.rows.update((rows) => {
      const next = rows.filter((_, i) => i !== index);
      return next.length ? next : [{ key: '', value: '' }];
    });
    this._emit();
  }
  // #endregion

  // #region Private
  private _emit(): void {
    const value: Record<string, string> = {};
    for (const row of this.rows()) {
      if (row.key.trim()) value[row.key] = row.value;
    }
    this._onChange(value);
  }
  // #endregion
}
