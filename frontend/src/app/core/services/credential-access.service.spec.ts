import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CREDENTIAL_GRANT_HEADER, CredentialAccessService } from './credential-access.service';

function setup() {
  TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
  return {
    access: TestBed.inject(CredentialAccessService),
    http: TestBed.inject(HttpTestingController),
  };
}

const IN_FIVE_MINUTES = () => new Date(Date.now() + 5 * 60_000).toISOString();

describe('CredentialAccessService', () => {
  afterEach(() => vi.useRealTimers());

  it('starts without a grant and sends no header', () => {
    const { access } = setup();

    expect(access.isGranted()).toBe(false);
    expect(access.grantHeaders().has(CREDENTIAL_GRANT_HEADER)).toBe(false);
  });

  it('keeps the grant after verifying and sends it as a header', () => {
    const { access, http } = setup();

    access.verify('owner-password').subscribe();
    const request = http.expectOne('/credential-access');
    expect(request.request.body).toEqual({ password: 'owner-password' });
    request.flush({ token: 'grant-token', expiresAt: IN_FIVE_MINUTES() });

    expect(access.isGranted()).toBe(true);
    expect(access.grantHeaders().get(CREDENTIAL_GRANT_HEADER)).toBe('grant-token');
  });

  it('revoking ends the grant here and on the server', () => {
    const { access, http } = setup();
    access.verify(null).subscribe();
    http.expectOne('/credential-access').flush({ token: 'grant-token', expiresAt: IN_FIVE_MINUTES() });

    access.revoke();

    const request = http.expectOne((r) => r.method === 'DELETE' && r.url === '/credential-access');
    expect(request.request.headers.get(CREDENTIAL_GRANT_HEADER)).toBe('grant-token');
    request.flush(null);
    expect(access.isGranted()).toBe(false);
    expect(access.grantHeaders().has(CREDENTIAL_GRANT_HEADER)).toBe(false);
  });

  it('revoking without a grant does not call the server', () => {
    const { access, http } = setup();

    access.revoke();

    http.expectNone('/credential-access');
  });

  it('drops the grant when it runs out', () => {
    vi.useFakeTimers();
    const { access, http } = setup();
    access.verify(null).subscribe();
    http.expectOne('/credential-access').flush({ token: 'grant-token', expiresAt: IN_FIVE_MINUTES() });
    expect(access.isGranted()).toBe(true);

    vi.advanceTimersByTime(5 * 60_000 + 1);

    expect(access.isGranted()).toBe(false);
  });

  it('forgets the grant when the server says it is no longer good', () => {
    const { access, http } = setup();
    access.verify(null).subscribe();
    http.expectOne('/credential-access').flush({ token: 'grant-token', expiresAt: IN_FIVE_MINUTES() });

    access.markExpired();

    expect(access.isGranted()).toBe(false);
  });

  it('learns how the owner is asked to verify', () => {
    const { access, http } = setup();

    access.refresh().subscribe();
    http.expectOne('/credential-access').flush({ method: 'windows', isGranted: false, expiresAt: null });

    expect(access.method()).toBe('windows');
    expect(access.isGranted()).toBe(false);
  });
});
