import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideTranslateService } from '@ngx-translate/core';
import { ApiBridgeService } from '../../core/services/api-bridge.service';
import { TitlebarComponent } from './titlebar.component';

function setup(isDesktopMode: boolean) {
  const bridge = {
    isDesktopMode,
    minimizeWindow: vi.fn(),
    closeWindow: vi.fn(),
    beginWindowResize: vi.fn(),
    beginWindowDrag: vi.fn(),
    toggleMaximizeWindow: vi.fn().mockResolvedValue(true),
    isWindowMaximized: vi.fn().mockResolvedValue(false),
  };
  TestBed.configureTestingModule({
    imports: [TitlebarComponent],
    providers: [
      provideTranslateService(),
      provideRouter([]),
      provideHttpClient(),
      { provide: ApiBridgeService, useValue: bridge },
    ],
  });
  const fixture = TestBed.createComponent(TitlebarComponent);
  fixture.detectChanges();
  return { fixture, bridge, el: fixture.nativeElement as HTMLElement };
}

describe('TitlebarComponent', () => {
  it('renders nothing outside the desktop app', () => {
    expect(setup(false).el.querySelector('.titlebar')).toBeNull();
  });

  it('has a drag area and the three window buttons in the desktop app', () => {
    const { el } = setup(true);
    expect(el.querySelector('.titlebar-drag')).toBeTruthy();
    expect(el.querySelectorAll('.window-controls .window-button').length).toBe(3);
    expect(el.querySelectorAll('.resize-edge').length).toBe(8);
  });

  it('keeps the buttons out of the drag region so they do not start a drag', () => {
    const { el } = setup(true);
    expect(el.querySelector('.titlebar-drag .window-button')).toBeNull();
  });

  it('forwards minimize, close and edge drags to the bridge', () => {
    const { el, bridge } = setup(true);
    const [minimize, , close] = Array.from(
      el.querySelectorAll<HTMLElement>('.window-controls .window-button'),
    );
    minimize.click();
    close.click();
    el.querySelector('.resize-left')!.dispatchEvent(
      new MouseEvent('mousedown', { button: 0, bubbles: true }),
    );
    expect(bridge.minimizeWindow).toHaveBeenCalled();
    expect(bridge.closeWindow).toHaveBeenCalled();
    expect(bridge.beginWindowResize).toHaveBeenCalledWith('left');
  });

  it('starts a native drag only after the pointer moves, not on a plain click', () => {
    const { el, bridge } = setup(true);
    const drag = el.querySelector('.titlebar-drag')!;
    drag.dispatchEvent(
      new MouseEvent('mousedown', { button: 0, screenX: 10, screenY: 10, bubbles: true }),
    );
    window.dispatchEvent(new MouseEvent('mouseup'));
    expect(bridge.beginWindowDrag).not.toHaveBeenCalled();

    drag.dispatchEvent(
      new MouseEvent('mousedown', { button: 0, screenX: 10, screenY: 10, bubbles: true }),
    );
    window.dispatchEvent(new MouseEvent('mousemove', { screenX: 30, screenY: 10 }));
    expect(bridge.beginWindowDrag).toHaveBeenCalledTimes(1);
  });

  it('hides the resize edges while maximized', async () => {
    const { fixture, el } = setup(true);
    (el.querySelectorAll('.window-controls .window-button')[1] as HTMLElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(el.querySelectorAll('.resize-edge').length).toBe(0);
  });
});
