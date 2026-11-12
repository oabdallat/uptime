import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, signal } from '@angular/core';
import { FormBuilder, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { PasswordModule } from 'primeng/password';
import { LogoComponent } from '../../core/components/logo/logo.component';
import { ValidationMessageComponent } from '../../core/components/validation-message/validation-message.component';
import { SessionService } from '../../core/services/session.service';
import { validateOnSubmit } from '../../core/utils/form-validation.util';

const HTTP_UNAUTHORIZED = 401;

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    PasswordModule,
    InputTextModule,
    MessageModule,
    ValidationMessageComponent,
    LogoComponent,
  ],
  templateUrl: './login.component.html',
  styleUrl: './login.component.scss',
})
export class LoginComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _session: SessionService,
    private readonly _fb: FormBuilder,
    private readonly _router: Router,
  ) {
    this.form = this._fb.group({ username: ['', Validators.required], password: ['', Validators.required] });
  }
  // #endregion

  // #region State
  form: FormGroup;
  isBusy = signal(false);
  connectionError = signal(false);
  errorMessage = signal<string | null>(null);
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.connectionError.set(false);
    this._session.refresh().subscribe({
      next: (status) => {
        if (status.isAuthenticated) void this._router.navigate(['/']);
      },
      error: () => this.connectionError.set(true),
    });
  }
  // #endregion

  // #region Actions
  signIn(): void {
    if (!validateOnSubmit(this.form)) return;
    this.errorMessage.set(null);
    this.isBusy.set(true);
    this._session.login({ username: this.form.value.username!.trim(), password: this.form.value.password! }).subscribe({
      next: () => {
        this.isBusy.set(false);
        void this._router.navigate(['/']);
      },
      error: (error: HttpErrorResponse) => {
        this.isBusy.set(false);
        this.form.patchValue({ password: '' });
        if (error.status === HTTP_UNAUTHORIZED) this.errorMessage.set('login.incorrectCredentials');
      },
    });
  }
  // #endregion
}
