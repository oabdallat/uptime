import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ApiBridgeService } from '../services/api-bridge.service';
import { apiInterceptor } from './api.interceptor';

function setup(bridge: { token: string; apiBaseUrl: string }) {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(withInterceptors([apiInterceptor])),
      provideHttpClientTesting(),
      { provide: ApiBridgeService, useValue: bridge },
    ],
  });
  return { http: TestBed.inject(HttpClient), controller: TestBed.inject(HttpTestingController) };
}

describe('apiInterceptor', () => {
  it('points relative URLs at the API and marks the call as coming from this app', () => {
    const { http, controller } = setup({ token: '', apiBaseUrl: '/api/v1' });

    http.get('/projects').subscribe();

    const request = controller.expectOne('/api/v1/projects');
    expect(request.request.headers.get('X-Requested-With')).toBe('Uptime');
    expect(request.request.headers.has('X-Launch-Token')).toBe(false);
  });

  it('adds the window launch token when the desktop app has one', () => {
    const { http, controller } = setup({ token: 'abc', apiBaseUrl: 'http://127.0.0.1:5000/api/v1' });

    http.get('/vault/status').subscribe();

    const request = controller.expectOne('http://127.0.0.1:5000/api/v1/vault/status');
    expect(request.request.headers.get('X-Launch-Token')).toBe('abc');
  });

  it('leaves absolute URLs alone', () => {
    const { http, controller } = setup({ token: 'abc', apiBaseUrl: '/api/v1' });

    http.get('https://example.com/data.json').subscribe();

    const request = controller.expectOne('https://example.com/data.json');
    expect(request.request.headers.has('X-Launch-Token')).toBe(false);
    expect(request.request.headers.has('X-Requested-With')).toBe(false);
  });
});
