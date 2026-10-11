import { Component, input } from '@angular/core';

@Component({
  selector: 'app-logo',
  standalone: true,
  template: `
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 256 256"
      fill="currentColor"
      aria-hidden="true"
      [style.width]="size()"
      [style.height]="size()"
    >
      <path
        d="M224,128 A96,96 0 1 1 128,32 A18,18 0 0 1 128,68 A60,60 0 1 0 188,128 A18,18 0 0 1 224,128 Z"
      />
      <circle cx="183.15" cy="72.85" r="24" />
    </svg>
  `,
  styles: `
    :host {
      display: inline-flex;
      color: var(--p-primary-color);
    }
  `,
})
export class LogoComponent {
  size = input('1.5rem');
}
