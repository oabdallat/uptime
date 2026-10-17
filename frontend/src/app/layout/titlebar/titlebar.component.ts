import { Component, HostListener, OnInit, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { LogoComponent } from '../../core/components/logo/logo.component';
import { ApiBridgeService } from '../../core/services/api-bridge.service';

const DRAG_THRESHOLD_PX = 4;

export const RESIZE_EDGES = [
  'top',
  'bottom',
  'left',
  'right',
  'top-left',
  'top-right',
  'bottom-left',
  'bottom-right',
] as const;

@Component({
  selector: 'app-titlebar',
  standalone: true,
  imports: [TranslatePipe, LogoComponent],
  templateUrl: './titlebar.component.html',
  styleUrl: './titlebar.component.scss',
})
export class TitlebarComponent implements OnInit {
  // #region DI
  constructor(private readonly _bridge: ApiBridgeService) {}
  // #endregion

  // #region State
  get isDesktop(): boolean {
    return this._bridge.isDesktopMode;
  }

  readonly isMaximized = signal(false);
  readonly resizeEdges = RESIZE_EDGES;
  // #endregion

  // #region Lifecycle
  ngOnInit(): void {
    void this._refreshMaximized();
  }

  @HostListener('window:resize')
  onWindowResize(): void {
    void this._refreshMaximized();
  }
  // #endregion

  // #region Actions
  minimize(): void {
    this._bridge.minimizeWindow();
  }

  async toggleMaximize(): Promise<void> {
    this.isMaximized.set(await this._bridge.toggleMaximizeWindow());
  }

  close(): void {
    this._bridge.closeWindow();
  }

  onDragStart(event: MouseEvent): void {
    if (event.button !== 0 || event.detail > 1) return;
    const { screenX, screenY } = event;
    const stop = (): void => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', stop);
    };
    const onMove = (e: MouseEvent): void => {
      if (Math.hypot(e.screenX - screenX, e.screenY - screenY) < DRAG_THRESHOLD_PX) return;
      stop();
      this._bridge.beginWindowDrag();
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', stop);
  }

  beginResize(event: MouseEvent, edge: string): void {
    if (event.button !== 0) return;
    event.preventDefault();
    this._bridge.beginWindowResize(edge);
  }
  // #endregion

  // #region Private
  private async _refreshMaximized(): Promise<void> {
    if (!this.isDesktop) return;
    this.isMaximized.set(await this._bridge.isWindowMaximized());
  }
  // #endregion
}
