import { CdkDragDrop, DragDropModule, moveItemInArray } from '@angular/cdk/drag-drop';
import { Component, forwardRef, Input, signal } from '@angular/core';
import { ControlValueAccessor, FormsModule, NG_VALUE_ACCESSOR } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { InputTextModule } from 'primeng/inputtext';
import { TooltipModule } from 'primeng/tooltip';
import { COMMON_HEADERS, COMMON_HEADER_VALUES } from '../../constants/http-headers.constants';

let nextEditorId = 0;

export interface KeyValueRow {
  key: string;
  value: string;
  enabled: boolean;
}

export interface KeyValueSplit {
  enabled: Record<string, string>;
  disabled: Record<string, string>;
}

export function rowsFromRecords(
  enabled: Record<string, string> | null | undefined,
  disabled: Record<string, string> | null | undefined,
): KeyValueRow[] {
  return [
    ...Object.entries(enabled ?? {}).map(([key, value]) => ({ key, value, enabled: true })),
    ...Object.entries(disabled ?? {}).map(([key, value]) => ({ key, value, enabled: false })),
  ];
}

export function recordsFromRows(rows: KeyValueRow[] | null | undefined): KeyValueSplit {
  const split: KeyValueSplit = { enabled: {}, disabled: {} };
  for (const row of rows ?? []) {
    if (row.key.trim()) (row.enabled ? split.enabled : split.disabled)[row.key] = row.value;
  }
  return split;
}

type EditorValue = Record<string, string> | KeyValueRow[];

@Component({
  selector: 'app-key-value-editor',
  standalone: true,
  imports: [
    FormsModule,
    TranslatePipe,
    ButtonModule,
    CheckboxModule,
    DragDropModule,
    InputTextModule,
    TooltipModule,
  ],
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
  @Input() withEnabled = false;
  @Input() headerSuggestions = false;
  // #endregion

  // #region Suggestions
  readonly listId = `kv-${nextEditorId++}`;
  readonly commonHeaders = COMMON_HEADERS;
  readonly valueSuggestions = Object.entries(COMMON_HEADER_VALUES);

  valueListFor(key: string): string | null {
    return this.headerSuggestions && key.trim().toLowerCase() in COMMON_HEADER_VALUES
      ? `${this.listId}-${key.trim().toLowerCase()}`
      : null;
  }
  // #endregion

  // #region State
  rows = signal<KeyValueRow[]>([_blankRow()]);
  disabled = false;
  // #endregion

  // #region ControlValueAccessor
  private _onChange: (value: EditorValue) => void = () => {};
  private _onTouched: () => void = () => {};

  writeValue(value: EditorValue | null): void {
    const rows = Array.isArray(value) ? value : rowsFromRecords(value, null);
    this.rows.set(rows.length ? rows.map((row) => ({ ...row })) : [_blankRow()]);
  }

  registerOnChange(fn: (value: EditorValue) => void): void {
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
    this.rows.update((rows) => [...rows, _blankRow()]);
  }

  moveRow(event: CdkDragDrop<KeyValueRow[]>): void {
    if (event.previousIndex === event.currentIndex) return;
    this.rows.update((rows) => {
      const next = [...rows];
      moveItemInArray(next, event.previousIndex, event.currentIndex);
      return next;
    });
    this._emit();
  }

  removeRow(index: number): void {
    this.rows.update((rows) => {
      const next = rows.filter((_, i) => i !== index);
      return next.length ? next : [_blankRow()];
    });
    this._emit();
  }
  // #endregion

  // #region Private
  private _emit(): void {
    const rows = this.rows().filter((row) => row.key.trim());
    this._onChange(
      this.withEnabled ? rows.map((row) => ({ ...row })) : recordsFromRows(rows).enabled,
    );
  }
  // #endregion
}

function _blankRow(): KeyValueRow {
  return { key: '', value: '', enabled: true };
}
