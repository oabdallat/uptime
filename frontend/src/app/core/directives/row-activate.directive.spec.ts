import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { RowActivateDirective } from './row-activate.directive';

@Component({
  imports: [RowActivateDirective],
  template: `
    <table>
      <tbody>
        <tr id="row" (appRowActivate)="opened = opened + 1">
          <td><button id="inner">x</button></td>
        </tr>
      </tbody>
    </table>
  `,
})
class HostComponent {
  opened = 0;
}

describe('RowActivateDirective', () => {
  function setup() {
    const fixture = TestBed.createComponent(HostComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    return {
      fixture,
      row: el.querySelector('#row') as HTMLElement,
      inner: el.querySelector('#inner') as HTMLElement,
    };
  }

  const key = (target: HTMLElement, k: string) =>
    target.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true }));

  it('makes the row focusable', () => {
    expect(setup().row.getAttribute('tabindex')).toBe('0');
  });

  it('activates on click, Enter and Space', () => {
    const { fixture, row } = setup();
    row.click();
    key(row, 'Enter');
    key(row, ' ');
    expect(fixture.componentInstance.opened).toBe(3);
  });

  it('ignores keys pressed on controls inside the row', () => {
    const { fixture, inner } = setup();
    key(inner, 'Enter');
    expect(fixture.componentInstance.opened).toBe(0);
  });

  it('ignores clicks on controls inside the row', () => {
    const { fixture, inner } = setup();
    inner.click();
    expect(fixture.componentInstance.opened).toBe(0);
  });
});
