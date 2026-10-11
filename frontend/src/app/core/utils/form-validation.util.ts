import { AbstractControl, FormGroup, FormResetEvent } from '@angular/forms';
import { signal } from '@angular/core';

const submitted = new WeakSet<AbstractControl>();
const watched = new WeakSet<AbstractControl>();

export const validationEpoch = signal(0);

export function isSubmitted(control: AbstractControl | null): boolean {
  return !!control && submitted.has(control);
}

export function showValidation(form: AbstractControl): void {
  _mark(form);
  form.markAllAsTouched();
  _watchReset(form);
  validationEpoch.update((n) => n + 1);
  setTimeout(_focusFirstError, 30);
}

export function validateOnSubmit(form: AbstractControl): boolean {
  if (form.valid) return true;
  showValidation(form);
  return false;
}

function _mark(control: AbstractControl): void {
  submitted.add(control);
  if (control instanceof FormGroup) {
    Object.values(control.controls).forEach(_mark);
  } else if ('controls' in control) {
    (control as unknown as { controls: AbstractControl[] }).controls.forEach(_mark);
  }
}

function _unmark(control: AbstractControl): void {
  submitted.delete(control);
  if (control instanceof FormGroup) {
    Object.values(control.controls).forEach(_unmark);
  } else if ('controls' in control) {
    (control as unknown as { controls: AbstractControl[] }).controls.forEach(_unmark);
  }
}

function _watchReset(form: AbstractControl): void {
  if (watched.has(form)) return;
  watched.add(form);
  form.events.subscribe((e) => {
    if (e instanceof FormResetEvent) {
      _unmark(form);
      validationEpoch.update((n) => n + 1);
    }
  });
}

function _focusFirstError(): void {
  const scope = _topDialog() ?? document;
  const errors = Array.from(scope.querySelectorAll<HTMLElement>('.field-error'));
  const error = errors.find((el) => el.offsetParent !== null);
  const field = error?.closest<HTMLElement>('.form-field, .category-row, .password-block') ?? error;
  if (!field) return;
  const target = field.querySelector<HTMLElement>(
    'input:not([type="hidden"]):not([disabled]), textarea:not([disabled]), select:not([disabled]), button.path-picker-main, [tabindex]:not([tabindex="-1"])',
  );
  field.scrollIntoView({ block: 'center', behavior: 'smooth' });
  target?.focus({ preventScroll: true });
}

function _topDialog(): HTMLElement | null {
  const dialogs = document.querySelectorAll<HTMLElement>('.p-dialog');
  return dialogs.length ? dialogs[dialogs.length - 1] : null;
}
