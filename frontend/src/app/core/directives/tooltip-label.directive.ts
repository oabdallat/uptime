import {
  afterNextRender,
  computed,
  DestroyRef,
  Directive,
  ElementRef,
  inject,
  input,
  signal,
} from '@angular/core';

@Directive({
  selector: '[pTooltip]',
  host: {
    '[attr.aria-label]': 'label()',
    '[attr.role]': 'role()',
  },
})
export class TooltipLabelDirective {
  private readonly destroyRef = inject(DestroyRef);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;

  readonly pTooltip = input<string | null | undefined>();

  private readonly iconOnly = signal(false);

  protected readonly label = computed(() => (this.iconOnly() ? this.pTooltip() || null : null));
  protected readonly role = computed(() =>
    this.iconOnly() && this.host.tagName === 'I' ? 'img' : null,
  );

  constructor() {
    const update = (): void => this.iconOnly.set(!this.host.textContent?.trim());
    afterNextRender(() => {
      update();
      const observer = new MutationObserver(update);
      observer.observe(this.host, { childList: true, characterData: true, subtree: true });
      this.destroyRef.onDestroy(() => observer.disconnect());
    });
  }
}
