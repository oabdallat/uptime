import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CapabilitiesDto } from '../dtos/capabilities.dto';
import { ApiBridgeService } from './api-bridge.service';
import { RuntimeService } from './runtime.service';

const SERVER: CapabilitiesDto = {
  mode: 'server',
  setupRequired: false,
  database: 'sqlite',
  backups: true,
  loginRequired: true,
  windowsLock: false,
  osNotifications: false,
  autostart: false,
  nativeFileAccess: false,
};

const DESKTOP: CapabilitiesDto = {
  mode: 'desktop',
  setupRequired: false,
  database: 'sqlite',
  backups: true,
  loginRequired: false,
  windowsLock: true,
  osNotifications: true,
  autostart: true,
  nativeFileAccess: true,
};

function setup(isDesktopMode: boolean) {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: ApiBridgeService, useValue: { isDesktopMode, ready: () => Promise.resolve() } },
    ],
  });
  return {
    runtime: TestBed.inject(RuntimeService),
    http: TestBed.inject(HttpTestingController),
  };
}

describe('RuntimeService', () => {
  afterEach(() => document.documentElement.classList.remove('desktop'));

  it('takes what the backend says it is', async () => {
    const { runtime, http } = setup(false);

    const loading = runtime.load();
    await Promise.resolve();
    http.expectOne('/capabilities').flush(SERVER);
    await loading;

    expect(runtime.isDesktop()).toBe(false);
    expect(runtime.loginRequired()).toBe(true);
    expect(runtime.hasWindowsLock()).toBe(false);
    expect(runtime.hasNativeFileAccess()).toBe(false);
    expect(document.documentElement.classList.contains('desktop')).toBe(false);
  });

  it('marks the page as the desktop app so it can feel like one', async () => {
    const { runtime, http } = setup(true);

    const loading = runtime.load();
    await Promise.resolve();
    http.expectOne('/capabilities').flush(DESKTOP);
    await loading;

    expect(runtime.isDesktop()).toBe(true);
    expect(runtime.loginRequired()).toBe(false);
    expect(runtime.hasAutostart()).toBe(true);
    expect(document.documentElement.classList.contains('desktop')).toBe(true);
  });

  it('guesses from the window when the backend cannot be reached', async () => {
    const { runtime, http } = setup(true);

    const loading = runtime.load();
    await Promise.resolve();
    http.expectOne('/capabilities').flush(null, { status: 500, statusText: 'Server Error' });
    await loading;

    expect(runtime.isDesktop()).toBe(true);
    expect(runtime.hasNativeFileAccess()).toBe(true);
  });

  it('treats a plain browser as a server until told otherwise', () => {
    const { runtime } = setup(false);

    expect(runtime.isDesktop()).toBe(false);
    expect(runtime.loginRequired()).toBe(true);
  });
});
