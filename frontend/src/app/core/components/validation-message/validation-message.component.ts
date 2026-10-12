import { Component, computed, effect, input, signal } from '@angular/core';
import { AbstractControl } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { isSubmitted, validationEpoch } from '../../utils/form-validation.util';

@Component({
  selector: 'app-validation-message',
  standalone: true,
  imports: [TranslatePipe],
  templateUrl: './validation-message.component.html',
})
export class ValidationMessageComponent {
  fcontrol = input<AbstractControl | null>(null);

  private readonly _tick = signal(0);

  protected readonly snapshot = computed(() => {
    this._tick();
    validationEpoch();
    const control = this.fcontrol();
    return {
      invalid: control?.invalid ?? false,
      // shown only after an explicit submit attempt — blur alone never reveals errors
      touched: isSubmitted(control),
      errors: control?.errors ?? null,
    };
  });

  constructor() {
    effect((onCleanup) => {
      const control = this.fcontrol();
      if (!control) return;
      const subscription = control.events.subscribe(() => this._tick.update((n) => n + 1));
      onCleanup(() => subscription.unsubscribe());
    });
  }
}
