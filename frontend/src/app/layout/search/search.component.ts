import { Component, ElementRef, HostListener, computed, signal, viewChild } from '@angular/core';
import { Router } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { firstValueFrom } from 'rxjs';
import { EndpointService } from '../../core/services/endpoint.service';
import { ProjectService } from '../../core/services/project.service';

const MAX_RESULTS = 8;
const MAX_IDLE_RESULTS = 6; // shown before typing: a quick jump list
const FETCH_SIZE = 100; // ponytail: first page only, add server-side search if anyone has >100 projects/endpoints

interface SearchHit {
  readonly kind: 'project' | 'endpoint';
  readonly label: string;
  readonly hint: string;
  readonly route: string;
  readonly queryParams?: Record<string, string>;
}

@Component({
  selector: 'app-search',
  standalone: true,
  imports: [TranslatePipe],
  templateUrl: './search.component.html',
  styleUrl: './search.component.scss',
})
export class SearchComponent {
  // #region DI
  constructor(
    private readonly _projects: ProjectService,
    private readonly _endpoints: EndpointService,
    private readonly _router: Router,
    private readonly _host: ElementRef<HTMLElement>,
  ) {}
  // #endregion

  // #region State
  private readonly _all = signal<SearchHit[]>([]);
  readonly query = signal('');
  readonly open = signal(false);
  readonly active = signal(0);

  private readonly _input = viewChild<ElementRef<HTMLInputElement>>('box');
  readonly isMac = /Mac|iPhone|iPad/.test(navigator.platform);

  readonly hits = computed(() => {
    const q = this.query().trim().toLowerCase();
    if (!q) return this._all().slice(0, MAX_IDLE_RESULTS);
    return this._all()
      .filter((h) => h.label.toLowerCase().includes(q) || h.hint.toLowerCase().includes(q))
      .slice(0, MAX_RESULTS);
  });

  readonly rows = computed(() =>
    this.hits().map((hit, i, all) => ({ hit, first: i === 0 || all[i - 1].kind !== hit.kind })),
  );
  // #endregion

  // #region Actions
  async onFocus(): Promise<void> {
    this.open.set(true);
    try {
      const [projects, endpoints] = await Promise.all([
        firstValueFrom(this._projects.getAll(1, FETCH_SIZE)),
        firstValueFrom(this._endpoints.getAll(1, FETCH_SIZE)),
      ]);
      this._all.set([
        ...projects.data.map((p): SearchHit => ({
          kind: 'project',
          label: p.name,
          hint: p.description ?? '',
          route: `/monitoring/projects/${p.id}`,
        })),
        ...endpoints.data.map((e): SearchHit => ({
          kind: 'endpoint',
          label: e.name,
          hint: `${e.method} ${e.path}`,
          route: '/monitoring/endpoints',
          queryParams: { projectId: e.projectId },
        })),
      ]);
    } catch {}
  }

  onInput(value: string): void {
    this.query.set(value);
    this.active.set(0);
    this.open.set(true);
  }

  @HostListener('document:keydown', ['$event'])
  onShortcut(event: KeyboardEvent): void {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      this._input()?.nativeElement.focus();
    }
  }

  onKeydown(event: KeyboardEvent): void {
    const n = this.hits().length;
    if (event.key === 'ArrowDown' && n) {
      event.preventDefault();
      this.active.set((this.active() + 1) % n);
    } else if (event.key === 'ArrowUp' && n) {
      event.preventDefault();
      this.active.set((this.active() - 1 + n) % n);
    } else if (event.key === 'Enter' && n) {
      this.go(this.hits()[this.active()]);
    } else if (event.key === 'Escape') {
      this.open.set(false);
      this._input()?.nativeElement.blur();
    }
  }

  go(hit: SearchHit): void {
    this.open.set(false);
    this.query.set('');
    void this._router.navigate([hit.route], { queryParams: hit.queryParams });
  }

  @HostListener('document:mousedown', ['$event'])
  onOutside(event: MouseEvent): void {
    if (!this._host.nativeElement.contains(event.target as Node)) this.open.set(false);
  }
  // #endregion
}
