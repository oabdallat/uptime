import { inject } from '@angular/core';
import { CanDeactivateFn } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';
import { ConfirmationService } from 'primeng/api';

export interface HasUnsavedChanges {
  hasUnsavedChanges(): boolean;
}

export const unsavedChangesGuard: CanDeactivateFn<HasUnsavedChanges> = (
  component,
  _route,
  _state,
  nextState,
) => {
  if (!component.hasUnsavedChanges()) return true;
  if (nextState?.url.startsWith('/unlock')) return true;

  const confirmation = inject(ConfirmationService);
  const translate = inject(TranslateService);

  return new Promise<boolean>((resolve) => {
    confirmation.confirm({
      header: translate.instant('common.unsavedTitle'),
      message: translate.instant('common.unsavedMessage'),
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: translate.instant('common.discardAndLeave'),
      rejectLabel: translate.instant('common.keepEditing'),
      acceptButtonProps: { severity: 'danger' },
      rejectButtonProps: { severity: 'secondary', outlined: true },
      defaultFocus: 'reject',
      accept: () => resolve(true),
      reject: () => resolve(false),
    });
  });
};
