import { ChannelKind } from '../dtos/settings.dto';

export interface ChannelFieldDef {
  readonly name: string;
  readonly secret: boolean;
  readonly optional?: boolean;
  readonly placeholder?: string;
}

export interface ChannelDef {
  readonly kind: ChannelKind;
  readonly icon: string;
  readonly fields: readonly ChannelFieldDef[];
}

export const NOTIFICATION_CHANNELS: readonly ChannelDef[] = [
  {
    kind: 'telegram',
    icon: 'pi-telegram',
    fields: [
      { name: 'botToken', secret: true, placeholder: '123456789:AAH…' },
      { name: 'chatId', secret: false, placeholder: '-1001234567890' },
    ],
  },
  {
    kind: 'slack',
    icon: 'pi-slack',
    fields: [
      { name: 'webhookUrl', secret: true, placeholder: 'https://hooks.slack.com/services/…' },
    ],
  },
  {
    kind: 'discord',
    icon: 'pi-discord',
    fields: [
      { name: 'webhookUrl', secret: true, placeholder: 'https://discord.com/api/webhooks/…' },
    ],
  },
  {
    kind: 'matrix',
    icon: 'pi-comments',
    fields: [
      { name: 'homeserverUrl', secret: false, placeholder: 'https://matrix.example.org' },
      { name: 'accessToken', secret: true },
      { name: 'roomId', secret: false, placeholder: '!abcdef:example.org' },
    ],
  },
  {
    kind: 'ntfy',
    icon: 'pi-bell',
    fields: [
      { name: 'serverUrl', secret: false, placeholder: 'https://ntfy.sh' },
      { name: 'topic', secret: false, placeholder: 'my-uptime-alerts' },
      { name: 'accessToken', secret: true, optional: true },
    ],
  },
];
