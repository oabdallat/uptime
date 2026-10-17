import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { TooltipLabelDirective } from './tooltip-label.directive';

@Component({
  imports: [TooltipLabelDirective],
  template: `
    <button id="icon" pTooltip="Delete"><i class="pi pi-trash"></i></button>
    <button id="text" pTooltip="Hint">Save</button>
    <i id="glyph" class="pi pi-lock" pTooltip="Locked"></i>
  `,
})
class HostComponent {}

describe('TooltipLabelDirective', () => {
  async function render(): Promise<HTMLElement> {
    const fixture = TestBed.createComponent(HostComponent);
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('names an icon-only button from its tooltip', async () => {
    const el = await render();
    expect(el.querySelector('#icon')?.getAttribute('aria-label')).toBe('Delete');
  });

  it('leaves a button that already has visible text alone', async () => {
    const el = await render();
    expect(el.querySelector('#text')?.hasAttribute('aria-label')).toBe(false);
  });

  it('exposes a bare icon as a labelled image', async () => {
    const el = await render();
    const glyph = el.querySelector('#glyph');
    expect(glyph?.getAttribute('role')).toBe('img');
    expect(glyph?.getAttribute('aria-label')).toBe('Locked');
  });
});
