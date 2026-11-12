import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { PasswordModule } from 'primeng/password';
import { SelectButtonModule } from 'primeng/selectbutton';
import { LogoComponent } from '../../core/components/logo/logo.component';
import { DatabaseChoiceDto } from '../../core/dtos/server-setup.dto';
import { RuntimeService } from '../../core/services/runtime.service';
import { ServerSetupService } from '../../core/services/server-setup.service';
import { validateOnSubmit } from '../../core/utils/form-validation.util';

const HTTP_FORBIDDEN = 403;
const POSTGRES_DEFAULT_PORT = 5432;

/** First run of a hosted server: choose the database and create the admin account. */
@Component({
  selector: 'app-setup',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    CheckboxModule,
    InputNumberModule,
    InputTextModule,
    MessageModule,
    PasswordModule,
    SelectButtonModule,
    LogoComponent,
  ],
  templateUrl: './setup.component.html',
  styleUrl: './setup.component.scss',
})
export class SetupComponent {
  // #region DI
  private readonly _fb = inject(FormBuilder);
  private readonly _setup = inject(ServerSetupService);
  private readonly _runtime = inject(RuntimeService);
  private readonly _router = inject(Router);
  // #endregion

  // #region State
  readonly kinds = [
    { label: 'SQLite', value: 'sqlite' },
    { label: 'PostgreSQL', value: 'postgresql' },
  ];
  readonly form = this._fb.nonNullable.group({
    setupCode: ['', Validators.required],
    kind: ['sqlite' as DatabaseChoiceDto['kind']],
    host: [''],
    port: [POSTGRES_DEFAULT_PORT],
    database: [''],
    dbUsername: [''],
    dbPassword: [''],
    ssl: [false],
    username: ['', [Validators.required, Validators.minLength(3), Validators.pattern(/^\S+$/)]],
    password: ['', [Validators.required, Validators.minLength(8)]],
  });
  isBusy = signal(false);
  testResult = signal<{ ok: boolean; message: string | null } | null>(null);
  errorMessage = signal<string | null>(null);
  // #endregion

  // #region Actions
  get isPostgres(): boolean {
    return this.form.controls.kind.value === 'postgresql';
  }

  testDatabase(): void {
    this.testResult.set(null);
    this.isBusy.set(true);
    this._setup.testDatabase(this.form.controls.setupCode.value, this._database()).subscribe({
      next: (result) => {
        this.isBusy.set(false);
        this.testResult.set(result);
      },
      error: (error: HttpErrorResponse) => this._fail(error),
    });
  }

  submit(): void {
    if (!validateOnSubmit(this.form)) return;
    this.errorMessage.set(null);
    this.isBusy.set(true);
    const value = this.form.getRawValue();
    this._setup
      .complete({
        setupCode: value.setupCode,
        database: this._database(),
        username: value.username.trim(),
        password: value.password,
      })
      .subscribe({
        next: async () => {
          await this._runtime.load(); // the server is set up now, and this browser is signed in
          this.isBusy.set(false);
          void this._router.navigate(['/']);
        },
        error: (error: HttpErrorResponse) => this._fail(error),
      });
  }
  // #endregion

  // #region Private
  private _database(): DatabaseChoiceDto {
    const value = this.form.getRawValue();
    return {
      kind: value.kind,
      host: value.host.trim(),
      port: value.port,
      database: value.database.trim(),
      username: value.dbUsername.trim(),
      password: value.dbPassword,
      ssl: value.ssl,
    };
  }

  private _fail(error: HttpErrorResponse): void {
    this.isBusy.set(false);
    this.errorMessage.set(error.status === HTTP_FORBIDDEN ? 'serverSetup.invalidCode' : 'serverSetup.failed');
  }
  // #endregion
}
