import { Component, Signal, computed, input } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ReactiveFormsModule } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { startWith } from 'rxjs';
import { AuthType } from '../../dtos/auth.dto';
import { AuthForm } from '../../utils/auth-form';
import { ValidationMessageComponent } from '../validation-message/validation-message.component';

export const ALL_AUTH_TYPES: readonly AuthType[] = [
  AuthType.None,
  AuthType.Basic,
  AuthType.Bearer,
  AuthType.ApiKey,
  AuthType.OAuth2,
  AuthType.LoginRequest,
];

@Component({
  selector: 'app-auth-editor',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    InputTextModule,
    SelectModule,
    ValidationMessageComponent,
  ],
  templateUrl: './auth-editor.component.html',
})
export class AuthEditorComponent {
  // #region DI
  constructor(private readonly _translate: TranslateService) {
    this._language = toSignal(this._translate.onLangChange.pipe(startWith(null)));
    this.typeOptions = computed(() => {
      this._language();
      return this.types().map((value) => ({
        value,
        label: this._translate.instant(`auth.types.${value}`),
      }));
    });
  }
  // #endregion

  // #region State
  readonly auth = input.required<AuthForm>();
  readonly types = input<readonly AuthType[]>(ALL_AUTH_TYPES);

  readonly AuthType = AuthType;
  readonly locations = ['header', 'query'] as const;
  readonly grants = ['client_credentials', 'password'] as const;
  readonly clientAuthentications = ['body', 'basic_header'] as const;

  private readonly _language: Signal<unknown>;
  readonly typeOptions: Signal<{ value: AuthType; label: string }[]>;
  // #endregion

  // #region Helpers
  placeholderFor(control: string): string {
    return this.auth().isSecretSaved(control) ? this._translate.instant('auth.secretSaved') : '';
  }

  optionsOf(values: readonly string[], keyPrefix: string): { value: string; label: string }[] {
    return values.map((value) => ({
      value,
      label: this._translate.instant(`${keyPrefix}.${value}`),
    }));
  }
  // #endregion
}
