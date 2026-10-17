import { Directive, output } from '@angular/core';

@Directive({
  selector: 'tr[appRowActivate]',
  host: {
    tabindex: '0',
    '(click)': 'onClick($event)',
    '(keydown.enter)': 'onKey($event)',
    '(keydown.space)': 'onKey($event)',
  },
})
export class RowActivateDirective {
  readonly appRowActivate = output<void>();

  protected onClick(event: Event): void {
    if ((event.target as Element | null)?.closest('button, a, input, select, textarea')) return;
    this.appRowActivate.emit();
  }

  protected onKey(event: Event): void {
    if (event.target !== event.currentTarget) return;
    event.preventDefault();
    this.appRowActivate.emit();
  }
}
