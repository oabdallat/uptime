import Aura from '@primeuix/themes/aura';
import { definePreset } from '@primeuix/themes';

export const AppPreset = definePreset(Aura, {
  semantic: {
    content: { borderRadius: '8px' },
    colorScheme: {
      light: {
        primary: {
          color: '{primary.700}',
          contrastColor: '#ffffff',
          hoverColor: '{primary.800}',
          activeColor: '{primary.900}',
        },
        highlight: {
          background: '{primary.50}',
          focusBackground: '{primary.100}',
          color: '{primary.800}',
          focusColor: '{primary.900}',
        },
      },
      dark: {
        content: {
          background: '#101012',
          borderColor: '{surface.800}',
        },
      },
    },
  },
  components: {
    message: { colorScheme: { dark: { info: { color: '{blue.400}' } } } },
    tag: { colorScheme: { light: { warn: { color: '{orange.800}' } } } },
  },
});
