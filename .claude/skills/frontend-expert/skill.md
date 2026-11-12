---
name: frontend-expert
description: Uptime Angular 21 frontend reference — project map, naming conventions, PrimeNG 21 component patterns, services, i18n, dark mode, RTL, the PyWebView bridge.
---

## Use this skill when

- Creating or modifying any Angular component, service, guard, or interceptor
- Adding new pages or DTOs
- Working with PrimeNG components, i18n, dark mode, or RTL layout

Apply all patterns below exactly — they're drawn directly from the existing codebase.

---

# Project Map

```
frontend/src/
├── index.html            ← <base href="./"> — required for the packaged (file-served) build
├── public/assets/i18n/   ← en.json, ar.json (nested, lowerCamelCase keys)
└── app/
    ├── app.config.ts       ← providers: router (hash location), HttpClient + interceptors,
    │                          PrimeNG (Aura theme), ngx-translate, app initializer
    ├── app.routes.ts
    ├── app.ts / app.html   ← root: <router-outlet/> + <p-toast/> + <p-confirmdialog/>
    ├── core/
    │   ├── dtos/           ← <entity>.dto.ts — one file per entity, ALL its shapes
    │   ├── services/       ← one service per entity/concern, providedIn: 'root'
    │   ├── guards/          ← unlocked.guard.ts
    │   ├── interceptors/    ← api (base URL + launch token / CSRF), session, locked, error
    │   ├── components/      ← shared building blocks used across pages, e.g.
    │   │                      validation-message/ — see its section below
    │   └── constants/       ← app.constants.ts (ng serve fallbacks), nav.constants.ts (NAV_SECTIONS,
    │                          keyed by section — see Routing)
    ├── layout/
    │   ├── shell/            ← sidebar shell; resolves which section's nav to show from the
    │   │                        active route's `data.section` (see Routing) — NOT one fixed sidebar
    │   └── topbar/            ← theme/language/lock/settings controls, hosted by the shell
    └── pages/                ← one folder per route: <page>.component.{ts,html,scss}, lazy-loaded.
                                  `monitoring/` and `settings/` each sit under their own
                                  section-scoped shell route; `unlock/` sits outside the guard.
```

---

# Naming Conventions

| Case         | Use for                                                 |
| ------------ | ------------------------------------------------------- |
| `camelCase`  | Variables, methods, public fields, DTO fields           |
| `PascalCase` | Classes, interfaces, enums, type aliases                |
| `UPPER_CASE` | Exported constants (`LANGUAGES`, `API_BASE_URL`)    |
| `_camelCase` | Private constructor-injected fields and private methods |

Files are kebab-case: `project.dto.ts`, `project.service.ts`, `unlocked.guard.ts`,
`api.interceptor.ts`, `projects.component.ts` (page folder name is the route, usually
plural).

```typescript
private readonly _http: HttpClient;              // private → _camelCase
getAll(pageNo = 1): Observable<PagedResponse<T>>  // public method → camelCase
readonly navItems: NavItem[] = [...];              // public readonly field → camelCase
protected readonly theme: ThemeService;            // injected, read from template → protected readonly
export const LANGUAGES = ['en', 'ar'] as const;     // exported constant → UPPER_CASE
```

---

# Code Folding — `#region` / `#endregion`

Use in TS files once they exceed ~60 lines. Do not nest regions.

**Component regions (in order, only include what the component needs):** `DI` · `State` · `Form` ·
`Lifecycle` · `Data loading` · `Modal` · `<Feature> modal` (e.g. `Credentials modal`) ·
`Navigation` · `Delete` · `Helpers`

**Service regions:** `DI` · `State` · `Queries` · `Commands` · `Private`

```typescript
// #region Private
private _applyClass(isDark: boolean): void { ... }
// #endregion
```

---

# Signals vs Plain Variables

With Angular's default change detection + signals, a template re-renders when a signal it reads
changes, an `@Input()` changes, an `async` pipe emits, or a DOM event fires in its own view.

| Updated where                       | Read in template? | Use                                                     |
| ----------------------------------- | ----------------- | ------------------------------------------------------- |
| Inside `.subscribe()` callbacks     | Yes               | `signal()` — subscribe runs outside the DOM event cycle |
| Only by DOM event handlers (clicks) | Yes               | Plain variable — the click already triggers a re-check  |
| Never read in the template          | —                 | Plain variable                                          |

```typescript
// ✅ Signal — set inside subscribe() callbacks, read in template
items = signal<ProjectListItemDto[]>([]);
totalCount = signal(0);
isLoading = signal(false);
isSaving = signal(false);
showModal = signal(false);
editTarget = signal<ProjectDetailsDto | null>(null);

// ✅ Plain variable — internal bookkeeping for the next load() call, not template-bound
pageSize = 20;
currentPage = 1;
```

**Reactive Forms state (`AbstractControl.invalid`/`.touched`/`.errors`) is a trap here** — it's a
plain mutable object, not a signal, so reading it directly in a template or `computed()` will not
re-render when `form.markAllAsTouched()` runs, even though the DOM event that triggered `save()`
does cause a re-check of _that_ view. The control's own state changed outside Angular's signal
graph, so nothing tells a `computed()` reading `control.invalid` to recompute. Don't reach for
`control.invalid` directly in a `computed()`; subscribe to `control.events` (emits
`TouchedChangeEvent`/`StatusChangeEvent`/etc.) and bump a local `signal(0)` "tick" to force
recomputation — see `ValidationMessageComponent` for the reference implementation:

```typescript
private readonly _tick = signal(0);
protected readonly snapshot = computed(() => {
  this._tick();
  const control = this.fcontrol();
  return { invalid: control?.invalid ?? false, touched: control?.touched ?? false, errors: control?.errors ?? null };
});
constructor() {
  effect((onCleanup) => {
    const control = this.fcontrol();
    if (!control) return;
    const subscription = control.events.subscribe(() => this._tick.update((n) => n + 1));
    onCleanup(() => subscription.unsubscribe());
  });
}
```

---

# Component Pattern

Standalone, constructor-based DI (not `inject()`), signals for state, `#region` sections.

**Constructor-injected `FormBuilder` (and other deps) must be used inside the constructor BODY,
never as a class field initializer** — native field initializers run before constructor-parameter
property assignment under this project's TS target, so `form = this._fb.group(...)` as a field
throws "used before initialization". Declare `form: FormGroup;` as a bare field, assign it inside
the constructor body.

```typescript
import { Component, OnInit, signal } from "@angular/core";
import {
  FormBuilder,
  FormGroup,
  ReactiveFormsModule,
  Validators,
} from "@angular/forms";
import { TranslatePipe, TranslateService } from "@ngx-translate/core";
import { ConfirmationService, MessageService } from "primeng/api";
import { ButtonModule } from "primeng/button";
import { DialogModule } from "primeng/dialog";
import { TableLazyLoadEvent, TableModule } from "primeng/table";
import { ValidationMessageComponent } from "../../core/components/validation-message/validation-message.component";
import {
  ProjectDetailsDto,
  ProjectListItemDto,
} from "../../core/dtos/project.dto";
import { ProjectService } from "../../core/services/project.service";

@Component({
  selector: "app-projects",
  standalone: true,
  imports: [
    ReactiveFormsModule,
    TranslatePipe,
    ButtonModule,
    TableModule,
    DialogModule,
    ValidationMessageComponent,
  ],
  templateUrl: "./projects.component.html",
  styleUrl: "./projects.component.scss",
})
export class ProjectsComponent implements OnInit {
  // #region DI
  constructor(
    private readonly _projectService: ProjectService,
    private readonly _fb: FormBuilder,
    private readonly _messageService: MessageService,
    private readonly _confirmationService: ConfirmationService,
    private readonly _translate: TranslateService,
  ) {
    this.form = this._fb.group({
      name: ["", Validators.required],
      description: [""],
    });
  }
  // #endregion

  // #region State
  items = signal<ProjectListItemDto[]>([]);
  totalCount = signal(0);
  isLoading = signal(false);
  isSaving = signal(false);
  showModal = signal(false);
  editTarget = signal<ProjectDetailsDto | null>(null);

  pageSize = 20;
  currentPage = 1;
  // #endregion

  // #region Form
  form: FormGroup;
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    this.load();
  }
  // #endregion

  // #region Data loading
  load(): void {
    this.isLoading.set(true);
    this._projectService.getAll(this.currentPage, this.pageSize).subscribe({
      next: (r) => {
        this.items.set(r.data);
        this.totalCount.set(r.totalCount);
        this.isLoading.set(false);
      },
      error: () => this.isLoading.set(false),
    });
  }

  onPageChange(event: TableLazyLoadEvent): void {
    this.currentPage = Math.floor((event.first ?? 0) / this.pageSize) + 1;
    this.load();
  }
  // #endregion

  // #region Modal
  openCreate(): void {
    this.editTarget.set(null);
    this.form.reset({ name: "", description: "" });
    this.showModal.set(true);
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.isSaving.set(true);
    const raw = this.form.value;
    const editing = this.editTarget();
    const obs = editing
      ? this._projectService.update(editing.id, {
          name: raw.name!,
          description: raw.description || null,
        })
      : this._projectService.create({
          name: raw.name!,
          description: raw.description || null,
        });
    obs.subscribe({
      next: () => {
        this._messageService.add({
          severity: "success",
          summary: this._translate.instant("common.save"),
        });
        this.isSaving.set(false);
        this.showModal.set(false);
        this.load();
      },
      error: () => this.isSaving.set(false),
    });
  }
  // #endregion

  // #region Delete
  confirmDelete(item: ProjectListItemDto): void {
    this._confirmationService.confirm({
      header: this._translate.instant("common.confirmDeleteTitle"),
      message: this._translate.instant("common.confirmDeleteMessage"),
      accept: () =>
        this._projectService.delete(item.id).subscribe(() => this.load()),
    });
  }
  // #endregion
}
```

## Template Pattern

**Stay on PrimeNG 21 (MIT).** PrimeNG 22+ requires a PrimeUI license key (community key expires
yearly and shows a notice in shipped builds), and 21 pins Angular to 21. Don't bump either without
re-deciding the licensing. 22-only components don't exist here: for a tag/chip input use
`p-autocomplete` with `[multiple]="true" [typeahead]="false"` (see the notifications recipients
field), not `p-inputtags`.

`pButton` has **no `label`/`icon` inputs** — use content projection. Same for `p-message` (no
`text` input). Table pagination uses `TableLazyLoadEvent` (`.first`/`.last`, not `.page`) via
`(onLazyLoad)`, not a plain `[rows]`/`(onPageChange)` pair.

**Accessibility conventions** (audited against WCAG AA in both themes):

- Icon-only buttons/links get a `[pTooltip]` and import `TooltipLabelDirective`
  (`core/directives/`); it turns the tooltip text into the `aria-label`. PrimeNG's tooltip alone is
  visual only.
- A table row that opens something on click uses `(appRowActivate)` (`RowActivateDirective`)
  instead of `(click)`, so it is focusable and works with Enter/Space.
- Status text uses `--app-success` / `--app-danger` / `--app-warn` (AA in light and dark), never
  `--p-green-500`/`--p-red-500` directly. The light primary comes from `core/theme/app-preset.ts`.
- Dates, URLs, paths and `n ms` values inside RTL (Arabic) pages go in `<bdi dir="ltr">`, otherwise
  `/login` renders as `login/` and `10/12/26, 11:59 PM` is scrambled.

**Visual language** (flat, quiet, desktop-like):

- Panels are `--p-content-background` with a 1px `--p-content-border-color`; no shadows, no coloured
  top bars. Colour means state only: use `.dot` (`dot-ok`/`dot-warn`/`dot-bad`) and the
  `--app-success/danger/warn` tokens, and leave healthy values neutral.
- Section and card titles are sentence case, not tracked uppercase.
- Settings rows use a switch on the right (`.switch-row` + `p-toggleswitch`) rather than checkboxes;
  options that only apply while it is on go in a `.channel-detail` block under the row.
- The shell has no top bar: brand, nav and the footer buttons (settings, lock) live in the sidebar.
  Theme and language are preferences, under Settings > General. Page content is capped at 78rem inside `.content-inner`.
- Desktop feel lives in `styles.scss` ("Desktop feel"): arrow cursor on controls, UI text not
  selectable (inputs, cells and `pre`/`code` still are), thin scrollbars.
- The window is frameless: `app-titlebar` (`layout/titlebar/`) draws the title bar, the minimize/maximize/close
  buttons and the 8 resize edges, and only renders in the desktop app. Dragging is our own
  (`beginWindowDrag`, started on the first real mouse move so double-click still maximizes, and a
  maximized window restores under the cursor); the buttons are siblings of the drag area, never children.
  Window actions go through `ApiBridgeService` (`minimizeWindow`, `toggleMaximizeWindow`, ...).
- External links (GitHub etc.) go through `ApiBridgeService.openExternal(url)`, which hands them to the
  default browser from the desktop window; never rely on a bare `target="_blank"` there. The About page
  shows the version from `package.json` (kept in sync by `sync_version.py`).
- A setting that depends on another being configured (the email switch needs an SMTP server) is
  disabled and forced off until it is; explain why in its hint instead of hiding it.
- A panel filled with the hover surface that holds inputs must be added to the `.auth-section` /
  `.password-block` scope in `styles.scss`, or its fields vanish into it.

**Field errors always go through `<app-validation-message>`** (`core/components/validation-message/`),
never a hand-rolled `@if (form.get('x')?.invalid && ...)` block:

```html
<div class="form-field">
  <label>{{ 'common.name' | translate }}</label>
  <input pInputText formControlName="name" />
  <app-validation-message [fcontrol]="form.get('name')" />
</div>
```

It reads `invalid`/`touched`/`errors` off the given `AbstractControl` and picks the message itself
(`validations.required`/`.email`/`.min`/`.max`/`.minlength`/`.maxlength`/`.pattern` keys) — don't
duplicate that logic per field, and don't toast/summarize "form is invalid" instead of it. Add the
component to the host component's `imports` array. See the Signals section below for why this
component subscribes to `control.events` instead of just reading `control.invalid` — the same trap
applies to any component you build that reads `AbstractControl` state.

**PrimeNG overlay components need `appendTo="body"` inside a `p-dialog`** (or any `overflow:auto`
container): `p-select`, `p-multiselect`, `p-datepicker`, and `p-autocomplete` render their dropdown
panel inline by default, which gets clipped by the dialog's own scroll container. Always set
`appendTo="body"` on these when they live inside a modal.

```html
<p-select
  formControlName="method"
  [options]="methodOptions"
  optionLabel="label"
  optionValue="value"
  appendTo="body"
/>
```

**`p-table` row selection: only pair `dataKey` with object-valued rows.** `Table.isSelected()`
resolves `dataKey` against the row object passed as `[value]` on `p-table-checkbox`; if that value
is a primitive (e.g. a plain string key) rather than an object, `dataKey` resolves to `undefined`
for every row and one click selects all of them. Either give the row a real object identity, or
drop `dataKey` entirely when `[(selection)]` is bound to a list of primitives:

```html
<p-table
  [value]="items()"
  [(selection)]="selectedKeys"
  selectionMode="multiple"
>
  <!-- no dataKey — selection values here are plain string keys, not objects -->
</p-table>
```

```html
<div class="flex justify-content-between align-items-center mb-3">
  <h2>{{ 'nav.projects' | translate }}</h2>
  <button pButton (click)="openCreate()">
    <i class="pi pi-plus"></i>{{ 'common.create' | translate }}
  </button>
</div>

<p-table
  [value]="items()"
  [lazy]="true"
  [paginator]="true"
  [rows]="pageSize"
  [totalRecords]="totalCount()"
  [loading]="isLoading()"
  (onLazyLoad)="onPageChange($event)"
>
  <ng-template #header>
    <tr>
      <th>{{ 'common.name' | translate }}</th>
      <th class="actions-cell">{{ 'common.actions' | translate }}</th>
    </tr>
  </ng-template>
  <ng-template #body let-item>
    <tr>
      <td>{{ item.name }}</td>
      <td class="actions-cell">
        <button pButton [text]="true" (click)="openCreate()">
          <i class="pi pi-pencil"></i>
        </button>
        <button
          pButton
          [text]="true"
          severity="danger"
          (click)="confirmDelete(item)"
        >
          <i class="pi pi-trash"></i>
        </button>
      </td>
    </tr>
  </ng-template>
</p-table>

<p-dialog
  [(visible)]="showModalVisible"
  [modal]="true"
  [header]="'common.create' | translate"
>
  <form [formGroup]="form" (ngSubmit)="save()">
    <input pInputText formControlName="name" />
    <app-validation-message [fcontrol]="form.get('name')" />
    <button pButton type="submit" [disabled]="isSaving()">
      {{ 'common.save' | translate }}
    </button>
  </form>
</p-dialog>
```

Root app template (`app.html`) hosts the app-wide singletons once: `<router-outlet/>`,
`<p-toast/>`, `<p-confirmdialog/>` (lowercase selector).

---

# Service Pattern

```typescript
// core/services/project.service.ts
import { HttpClient, HttpParams } from "@angular/common/http";
import { Injectable } from "@angular/core";
import { Observable } from "rxjs";
import { PagedResponse } from "../dtos/paged-response.dto";
import {
  CreateProjectDto,
  ProjectDetailsDto,
  ProjectListItemDto,
  UpdateProjectDto,
} from "../dtos/project.dto";

@Injectable({ providedIn: "root" })
export class ProjectService {
  // #region DI
  constructor(private readonly _http: HttpClient) {}
  // #endregion

  // #region Queries
  getAll(
    pageNo = 1,
    pageSize = 20,
  ): Observable<PagedResponse<ProjectListItemDto>> {
    const params = new HttpParams()
      .set("pageNo", pageNo)
      .set("pageSize", pageSize);
    return this._http.get<PagedResponse<ProjectListItemDto>>("/projects", {
      params,
    });
  }

  getById(id: string): Observable<ProjectDetailsDto> {
    return this._http.get<ProjectDetailsDto>(`/projects/${id}`);
  }
  // #endregion

  // #region Commands
  create(dto: CreateProjectDto): Observable<ProjectDetailsDto> {
    return this._http.post<ProjectDetailsDto>("/projects", dto);
  }

  update(id: string, dto: UpdateProjectDto): Observable<ProjectDetailsDto> {
    return this._http.put<ProjectDetailsDto>(`/projects/${id}`, dto);
  }

  delete(id: string): Observable<void> {
    return this._http.delete<void>(`/projects/${id}`);
  }
  // #endregion
}
```

URLs are **bare paths starting with `/`** (e.g. `/projects`, never `/api/v1/projects` and never a
full origin) — `apiInterceptor` rewrites any request whose URL starts with `/` to
`${bridge.apiBaseUrl}${url}` and attaches the CSRF header (and the `X-Launch-Token` header when the desktop bridge has a token). Anything not starting with
`/` (relative asset paths like `./assets/i18n/en.json`) passes through untouched — that's how the
i18n loader and the API client stay mutually exclusive by construction. Never call `HttpClient`
with a full origin by hand.

---

# DTO Pattern

One file per entity (`core/dtos/<entity>.dto.ts`). Field names are camelCase, mirroring the
backend's `to_camel`-aliased Pydantic DTOs exactly — no mapping layer.

```typescript
export enum ProjectAuthType {
  None = "none",
  BearerToken = "bearer_token", // enum VALUES mirror the backend's snake_case enum values
}

export type ProjectCapability = "monitoring";

export interface ProjectListItemDto {
  readonly id: string;
  readonly name: string;
  readonly hasMonitoring: boolean; // capability flags — a capability's OWN fields (e.g. authType)
  // live on its own profile interface, not flattened in here
  readonly createdAt: string;
}

export interface ProjectDetailsDto extends ProjectListItemDto {
  readonly updatedAt: string;
  // full field set — NOT a re-declaration of ProjectListItemDto's fields
}

export interface CreateProjectDto {
  name: string; // request DTOs are NOT readonly — the form builds these
  description?: string | null;
}

export interface UpdateProjectDto {
  name: string;
  isActive: boolean;
}
```

`ProjectAuthType` above still mirrors the backend enum exactly — it's now a field on
`ProjectMonitoringProfileDto`, not on `Project` itself. When an entity has optional
capability/profile data (see the backend skill's "Capability Profiles" section), model it the same
way on the frontend: flags on the list-item shape, the profile's own fields on a separate
`<Entity><Capability>ProfileDto` interface, never flattened onto the base entity.

`PagedResponse<T>` (`core/dtos/paged-response.dto.ts`) → `{ data: T[]; totalCount: number; pageNo:
number; pageSize: number; }`.

---

# i18n

All user-facing text via `ngx-translate`'s `TranslatePipe` (NOT `TranslateModule` — that doesn't
exist in this version) or `TranslateService.instant()` for programmatic strings (toasts, confirm
dialogs). Keys are **lowerCamelCase, nested by section**, not `UPPER_CASE`:

```json
// public/assets/i18n/en.json
{
  "common": { "save": "Save", "confirmDeleteTitle": "Confirm delete" },
  "nav": { "dashboard": "Dashboard", "cronJobs": "Cron Jobs" },
  "projects": { "authNone": "None", "authBearerToken": "Bearer token" }
}
```

Add every new key to both `en.json` and `ar.json`. RTL and `lang` attribute switching is handled
centrally by `LanguageService` (`document.documentElement.dir`/`.lang`) — don't touch those
attributes from a component.

---

# Dark Mode

`ThemeService` toggles the `app-dark` class on `<html>` (matches `app.config.ts`'s
`darkModeSelector: '.app-dark'` passed to `providePrimeNG`'s Aura theme). PrimeNG components
respond automatically — don't hand-write `dark:` variants; there is no Tailwind in this project.
Custom SCSS (component `.scss` files) should stay minimal — small overrides only, e.g.:

```scss
.mono {
  font-family: ui-monospace, Consolas, monospace;
}
.actions-cell {
  display: flex;
  justify-content: flex-end;
  gap: 0.1rem;
}
```

---

# The PyWebView Bridge

`ApiBridgeService` resolves the launch token + API base URL from `window.pywebview.api` (falling
back to the relative `API_BASE_URL` and `DEV_LAUNCH_TOKEN` from `core/constants/app.constants.ts` under `ng
serve` (which proxies `/api`, see `proxy.conf.json`), or in a browser on a hosted server, where no bridge exists). It waits for pywebview's own `pywebviewready` event before
reading `window.pywebview.api` — checking it synchronously races pywebview's injection and
silently produces a broken bridge. Don't "simplify" that wait away.

`provideAppInitializer` in `app.config.ts` blocks bootstrap on `bridge.ready()` +
`language.initialize()` — every HTTP call and every template depends on both being resolved first.

Routing uses `withHashLocation()` (hash-based, `#/monitoring/dashboard`) everywhere, dev and
packaged alike — the packaged build has no server-side deep-link rewriting.

---

# Routing

There is no landing page: `/` redirects to `/monitoring`, the app's home. Settings is reached from
the topbar's cog, and its sidebar brand links back to `/monitoring`. `/unlock` is the only route
outside the `unlockedGuard` entirely. Every other top-level route (`/monitoring`,
`/settings`) is its own `ShellComponent` parent route, each carrying `data: { section:
'monitoring' | 'settings' }` and its own `children` array of lazy `loadComponent` pages —
there is **one shell component, reused across every section**, not one shell component per section.
`ShellComponent`
reads `route.snapshot.data['section']` and looks it up in `NAV_SECTIONS`
(`core/constants/nav.constants.ts`) to render that section's sidebar items only; it never shows
another section's pages. `TopbarComponent` (theme/language/lock/settings) is hosted by the shell.

Adding a page to an existing section: add its route under that section's `children` in
`app.routes.ts`, add an entry to that section's `items` in `NAV_SECTIONS`, add the `nav.<page>` key
to both locale files. Adding a whole new section: add the route block (its own `ShellComponent` +
`data.section`), add a new key to `NavSection`/`NAV_SECTIONS`, and a way to reach it (e.g. a topbar
button, as Settings has).

# Desktop vs server in the UI

The same build runs in the desktop app and on a hosted server. `RuntimeService` (loaded in the app
initializer from `GET /capabilities`) exposes `isDesktop()`, `loginRequired()`, `hasWindowsLock()`,
`hasOsNotifications()`, `hasAutostart()` and `hasNativeFileAccess()` as signals. Gate UI with
`@if (runtime.hasX())` and never call an endpoint that only exists in one mode (a 404 raises an error
toast). It also puts `desktop` on `<html>` so desktop-only styling can be scoped to `:root.desktop`; use
`var(--app-clickable-cursor, pointer)` for cursors shared by both. Sign-in is `/login` (server only);
guards in `core/guards/session.guard.ts` are no-ops on desktop.
