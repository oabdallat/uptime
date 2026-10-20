import Aura from '@primeuix/themes/aura';
import { definePreset } from '@primeuix/themes';

export const AppPreset = definePreset(Aura, {
  primitive: {
    zinc: {
      50: '#f7f8fa',
      100: '#f0f2f5',
      200: '#e4e7ec',
      300: '#cfd4dc',
      400: '#9aa2b1',
      500: '#6b7384',
      600: '#4b5262',
      700: '#363c49',
      800: '#242831',
      900: '#16181f',
      950: '#0c0d11',
    },
  },
  semantic: {
    primary: {
      50: '{emerald.50}',
      100: '{emerald.100}',
      200: '{emerald.200}',
      300: '{emerald.300}',
      400: '{emerald.400}',
      500: '{emerald.500}',
      600: '{emerald.600}',
      700: '{emerald.700}',
      800: '{emerald.800}',
      900: '{emerald.900}',
      950: '{emerald.950}',
    },
    content: { borderRadius: '10px' },
    formField: { borderRadius: '10px', paddingX: '0.8rem', paddingY: '0.55rem' },
    colorScheme: {
      light: {
        primary: {
          color: '{emerald.700}',
          contrastColor: '#ffffff',
          hoverColor: '{emerald.800}',
          activeColor: '{emerald.900}',
        },
        highlight: {
          background: '{emerald.50}',
          focusBackground: '{emerald.100}',
          color: '{emerald.800}',
          focusColor: '{emerald.900}',
        },
        content: {
          background: '#ffffff',
          borderColor: '#e6e9ee',
          hoverBackground: '#f3f5f8',
        },
        text: { color: '#14171f', mutedColor: '#5d6577' },
      },
      dark: {
        primary: {
          color: '{emerald.400}',
          contrastColor: '#04140e',
          hoverColor: '{emerald.300}',
          activeColor: '{emerald.200}',
        },
        highlight: {
          background: 'color-mix(in srgb, {emerald.400}, transparent 86%)',
          focusBackground: 'color-mix(in srgb, {emerald.400}, transparent 78%)',
          color: '{emerald.300}',
          focusColor: '{emerald.200}',
        },
        content: {
          background: '#12141a',
          borderColor: '#23262f',
          hoverBackground: '#1a1d25',
        },
        text: { color: '#f1f3f7', mutedColor: '#9096a6' },
      },
    },
  },
  components: {
    button: {
      root: { borderRadius: '10px', paddingX: '1rem', paddingY: '0.5rem' },
    },
    message: { colorScheme: { dark: { info: { color: '{blue.400}' } } } },
    tag: {
      root: { borderRadius: '999px', fontSize: '0.75rem', fontWeight: '600' },
      colorScheme: { light: { warn: { color: '{orange.800}' } } },
    },
    datatable: {
      headerCell: { background: 'transparent', padding: '0.7rem 1.1rem' },
      bodyCell: { padding: '0.8rem 1.1rem' },
      row: { background: 'transparent', hoverBackground: '{content.hover.background}' },
    },
    dialog: { root: { borderRadius: '16px' } },
    tooltip: {
      root: {
        maxWidth: '18rem',
        gutter: '8px',
        shadow: '0 8px 24px rgb(0 0 0 / 0.25)',
        padding: '0.4rem 0.7rem',
        borderRadius: '8px',
      },
      colorScheme: {
        light: { root: { background: '{zinc.900}', color: '#f4f5f8' } },
        dark: { root: { background: '#262a33', color: '#f1f3f7' } },
      },
    },
  },
});
