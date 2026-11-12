export interface DatabaseChoiceDto {
  kind: 'sqlite' | 'postgresql';
  host: string;
  port: number;
  database: string;
  username: string;
  password: string;
  ssl: boolean;
}

export interface DatabaseTestResultDto {
  ok: boolean;
  message: string | null;
}

export interface CompleteServerSetupDto {
  setupCode: string;
  database: DatabaseChoiceDto;
  username: string;
  password: string;
}
